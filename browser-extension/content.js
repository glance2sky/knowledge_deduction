(function () {
  const ROOT_ID = "kd-selection-assistant-root";
  const BUTTON_CLASS = "kd-selection-button";
  const PANEL_CLASS = "kd-assist-panel";
  const DEFAULT_FORM_ID = "contract-management";
  const DEFAULT_FORM_NAME = "当前网页表单";
  const DEFAULT_WORKFLOW_NODE = "当前页面";
  const GENERIC_FORM_ID = "generic-webpage";
  const DEFAULT_API_BASE_URL = "http://127.0.0.1:8000";
  const DEFAULT_FRONTEND_BASE_URL = "http://127.0.0.1:5173";
  const JIANDAOYUN_HOST_SUFFIXES = ["jiandaoyun.com", "jiandaoyun.com.cn", "jdy-jiandaoyun.hl.cn"];
  const SOP_FORM_ID_BY_SOURCE = {
    "contract-management-sop.md": "contract-management",
    "expense-reimbursement-sop.md": "expense-reimbursement",
    "jiandaoyun-sales-quotation-sop.md": "6419d471ac5fd100089e0324",
    "jiandaoyun-sales-order-sop.md": "6419d478b9b91b00091e4d73",
    "jiandaoyun-sales-outbound-sop.md": "641a9e888e9ebe00082c3b0d",
    "jiandaoyun-sales-return-sop.md": "641a9cb96dcaf10008694bc0",
    "jiandaoyun-sales-exchange-sop.md": "64338089a08d7e00089bfcb8"
  };

  if (!isJiandaoyunHost(window.location.hostname)) {
    return;
  }

  let root = null;
  let selectionRange = null;
  let currentRequest = null;
  let requestSeq = 0;
  let suppressUntil = 0;
  let selectionTimer = 0;
  let selectionChangeTimer = 0;
  let mouseIsDown = false;
  let streamPreviewQueue = [];
  let streamPreviewText = { fillLogic: "", warnings: "" };
  let streamPreviewTimer = 0;

  document.addEventListener("mousedown", handleMouseDown, true);
  document.addEventListener("mouseup", handleMouseUp, true);
  document.addEventListener("selectionchange", handleSelectionChange, true);
  document.addEventListener("keydown", handleKeyDown, true);
  document.addEventListener("copy", suppressBriefly, true);
  document.addEventListener("cut", suppressBriefly, true);
  document.addEventListener("paste", suppressBriefly, true);
  window.addEventListener("scroll", repositionFromSelection, true);
  window.addEventListener("resize", repositionFromSelection, true);

  function isJiandaoyunHost(hostname) {
    const host = String(hostname || "").toLowerCase();
    return JIANDAOYUN_HOST_SUFFIXES.some((suffix) => host === suffix || host.endsWith(`.${suffix}`));
  }

  function handleMouseDown(event) {
    const target = event.target instanceof Element ? event.target : null;
    if (target?.closest(`.${BUTTON_CLASS}, .${PANEL_CLASS}`)) {
      return;
    }
    mouseIsDown = true;
    hideUi({ keepSelection: true });
  }

  function handleMouseUp(event) {
    mouseIsDown = false;
    const target = event.target instanceof Element ? event.target : null;
    if (target?.closest(`.${BUTTON_CLASS}, .${PANEL_CLASS}`)) {
      return;
    }

    scheduleSelectionInspection(80);
  }

  function handleSelectionChange() {
    clearTimeout(selectionChangeTimer);
    selectionChangeTimer = window.setTimeout(() => {
      if (mouseIsDown || Date.now() < suppressUntil) return;
      const selection = window.getSelection();
      if (isSelectionInsideAssistant(selection)) return;
      const selectedText = selection?.toString().trim() || readActiveControlSelectionText();
      if (!selectionHasUsableText(selectedText)) {
        hideUi({ keepSelection: true });
        return;
      }
      if (!root?.querySelector(`.${PANEL_CLASS}`)) {
        scheduleSelectionInspection(80);
      }
    }, 120);
  }

  function scheduleSelectionInspection(delay) {
    clearTimeout(selectionTimer);
    selectionTimer = window.setTimeout(() => inspectSelection(), delay);
  }

  function handleKeyDown(event) {
    const key = event.key.toLowerCase();
    if (event.key === "Escape") {
      hideUi();
      return;
    }
    if ((event.ctrlKey || event.metaKey) && ["c", "x", "v"].includes(key)) {
      suppressBriefly();
    }
  }

  function suppressBriefly() {
    suppressUntil = Date.now() + 800;
    hideUi();
  }

  function inspectSelection() {
    if (Date.now() < suppressUntil) return;

    const selection = window.getSelection();
    if (isSelectionInsideAssistant(selection)) return;
    const activeControlSelection = readActiveControlSelection();
    const selectedText = selection?.toString().trim() || activeControlSelection.text;
    if (!selectionHasUsableText(selectedText)) {
      hideUi({ keepSelection: true });
      return;
    }

    let range = null;
    let rect = null;
    if (selection && selection.toString().trim() && selection.rangeCount > 0) {
      range = selection.getRangeAt(0);
      rect = getSelectionAnchorRect(range);
    } else if (activeControlSelection.element) {
      rect = activeControlSelection.element.getBoundingClientRect();
    }
    if (!rect || (rect.width === 0 && rect.height === 0)) {
      hideUi({ keepSelection: true });
      return;
    }

    selectionRange = range ? range.cloneRange() : null;
    currentRequest = buildAssistRequest(selection, selectedText, activeControlSelection.element);
    showButton(rect);
  }

  function buildAssistRequest(selection, selectedText, fallbackElement) {
    const contextElement = getContextElement(selection, fallbackElement);
    const contextProfile = inferContextProfile(contextElement, selectedText);
    const formData = contextProfile.contextKind === "form-field" ? collectNearbyFormData(contextElement) : {};

    return {
      selectedText,
      formId: contextProfile.formId,
      fieldName: contextProfile.fieldName,
      formName: contextProfile.formName,
      workflowNode: contextProfile.workflowNode,
      formData,
      contextKind: contextProfile.contextKind,
      contextConfidence: contextProfile.contextConfidence
    };
  }

  function showButton(rect) {
    ensureRoot();
    root.innerHTML = "";
    const button = document.createElement("button");
    button.className = BUTTON_CLASS;
    button.type = "button";
    button.title = "解释划选内容";
    button.textContent = "AI";
    const pos = clampFloatingPosition(rect, 42, 34, 8);
    button.style.left = `${pos.left}px`;
    button.style.top = `${pos.top}px`;
    button.addEventListener("mousedown", (event) => {
      event.preventDefault();
      event.stopPropagation();
    });
    button.addEventListener("click", (event) => {
      event.preventDefault();
      event.stopPropagation();
      if (currentRequest) {
        showPanelLoading(rect, currentRequest);
        requestAssist(currentRequest);
      }
    });
    root.appendChild(button);
  }

  function showPanelLoading(rect, request) {
    ensureRoot();
    resetStreamPreview();
    root.innerHTML = "";
    const panel = createPanelShell(rect, request);
    panel.querySelector("[data-kd-body]").innerHTML = `
      <div class="kd-loading" data-kd-loading>
        <span class="kd-spinner"></span>
        <div>
          <span data-kd-stream-status>正在连接流式服务...</span>
          <pre class="kd-stream-preview" data-kd-stream-preview hidden></pre>
        </div>
      </div>
    `;
    root.appendChild(panel);
  }

  async function requestAssist(request) {
    const seq = ++requestSeq;
    try {
      const response = await sendAssistStream(request, (event) => {
        if (seq === requestSeq) updatePanelStreaming(event);
      });
      if (seq !== requestSeq) return;
      await waitForStreamPreview(seq);
      if (seq !== requestSeq) return;
      showPanelSuccess(request, response);
    } catch (error) {
      if (seq !== requestSeq) return;
      try {
        const response = await sendAssistMessage(request);
        if (seq !== requestSeq) return;
        if (!response?.ok) throw new Error(response?.error || "请求失败");
        showPanelSuccess(request, response.data);
      } catch (fallbackError) {
        if (seq !== requestSeq) return;
        showPanelError(request, fallbackError instanceof Error ? fallbackError.message : error instanceof Error ? error.message : "请求失败");
      }
    }
  }

  function waitForStreamPreview(seq) {
    return new Promise((resolve) => {
      const check = () => {
        if (seq !== requestSeq || (!streamPreviewQueue.length && !streamPreviewTimer)) {
          resolve();
          return;
        }
        window.setTimeout(check, 24);
      };
      check();
    });
  }

  async function sendAssistStream(request, onEvent) {
    const apiBaseUrl = await readApiBaseUrl();
    const endpoint = `${apiBaseUrl.replace(/\/$/, "")}/api/assist/stream`;
    const response = await fetch(endpoint, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "Accept": "text/event-stream"
      },
      body: JSON.stringify(request)
    });
    if (!response.ok || !response.body) {
      throw new Error(`流式接口返回 ${response.status || "空响应"}`);
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    let finalResponse = null;
    const consumeBuffer = (flush = false) => {
      const frames = buffer.split(/\r?\n\r?\n/);
      buffer = flush ? "" : frames.pop() || "";
      for (const frame of frames) {
        const dataLine = frame.split(/\r?\n/).find((line) => line.startsWith("data:"));
        if (!dataLine) continue;
        const rawData = dataLine.slice(5).trim();
        if (!rawData) continue;
        let event;
        try {
          event = JSON.parse(rawData);
        } catch {
          throw new Error("流式接口返回了无法解析的事件");
        }
        onEvent(event);
        if (event.type === "error") throw new Error(event.message || "流式生成失败");
        if (event.type === "done" && event.response) finalResponse = event.response;
      }
    };
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      consumeBuffer();
    }
    buffer += decoder.decode();
    consumeBuffer(true);
    if (!finalResponse) throw new Error("流式接口未返回完整结果");
    return finalResponse;
  }

  function readApiBaseUrl() {
    return new Promise((resolve) => {
      if (!globalThis.chrome?.storage?.local) {
        resolve(DEFAULT_API_BASE_URL);
        return;
      }
      chrome.storage.local.get({ apiBaseUrl: DEFAULT_API_BASE_URL }, (items) => {
        resolve(String(items.apiBaseUrl || DEFAULT_API_BASE_URL).trim() || DEFAULT_API_BASE_URL);
      });
    });
  }

  function updatePanelStreaming(event) {
    const panel = root?.querySelector(`.${PANEL_CLASS}`);
    if (!panel) return;
    const status = panel.querySelector("[data-kd-stream-status]");
    const preview = panel.querySelector("[data-kd-stream-preview]");
    if (event.type === "status" || event.type === "context") {
      if (status) status.textContent = event.message || "正在生成解释...";
    } else if (event.type === "preview") {
      if (status) status.textContent = "正在生成解释...";
      if (preview) {
        enqueueStreamPreview(event.section || "fillLogic", event.text || "");
      }
    }
  }

  function resetStreamPreview() {
    streamPreviewQueue = [];
    streamPreviewText = { fillLogic: "", warnings: "" };
    if (streamPreviewTimer) {
      window.clearTimeout(streamPreviewTimer);
      streamPreviewTimer = 0;
    }
  }

  function enqueueStreamPreview(section, text) {
    if (!text) return;
    streamPreviewQueue.push({ section, text });
    if (streamPreviewTimer) return;
    const drain = () => {
      const item = streamPreviewQueue[0];
      const preview = root?.querySelector("[data-kd-stream-preview]");
      if (!item || !preview) {
        streamPreviewTimer = 0;
        return;
      }
      streamPreviewText[item.section] += item.text.charAt(0);
      item.text = item.text.slice(1);
      if (!item.text) streamPreviewQueue.shift();
      const lines = [];
      if (streamPreviewText.fillLogic) lines.push(`填写建议\n${streamPreviewText.fillLogic}`);
      if (streamPreviewText.warnings) lines.push(`注意事项\n${streamPreviewText.warnings}`);
      preview.textContent = lines.join("\n\n").slice(-1800);
      preview.hidden = false;
      streamPreviewTimer = window.setTimeout(drain, 18);
    };
    streamPreviewTimer = window.setTimeout(drain, 18);
  }

  async function sendAssistMessage(request) {
    if (globalThis.chrome?.runtime?.sendMessage) {
      return chrome.runtime.sendMessage({
        type: "KD_ASSIST",
        payload: request
      });
    }
    const endpoint = `${DEFAULT_API_BASE_URL}/api/assist`;
    let response;
    try {
      response = await fetch(endpoint, {
        method: "POST",
        headers: {
          "Content-Type": "application/json"
        },
        body: JSON.stringify(request)
      });
    } catch (error) {
      return {
        ok: false,
        error: `无法连接后端 ${endpoint}：${error instanceof Error ? error.message : "网络请求失败"}`
      };
    }
    const text = await response.text();
    if (!response.ok) {
      return {
        ok: false,
        error: `后端接口 ${endpoint} 返回 ${response.status}：${text.slice(0, 300)}`
      };
    }
    try {
      return { ok: true, data: JSON.parse(text) };
    } catch {
      return {
        ok: false,
        error: `后端接口 ${endpoint} 返回了非 JSON 内容：${text.slice(0, 300)}`
      };
    }
  }

  function showPanelSuccess(request, data) {
    const rect = getCurrentAnchorRect();
    ensureRoot();
    root.innerHTML = "";
    const panel = createPanelShell(rect, request);
    const body = panel.querySelector("[data-kd-body]");
    body.appendChild(createSection("填写逻辑", toLines(data.fillLogic), "暂无明确填写逻辑。"));
    body.appendChild(createListSection("注意事项", toLines(data.warnings), "暂无明确注意事项。"));

    const crossRules = Array.isArray(data.crossFormRules) ? data.crossFormRules : [];
    const relatedRecords = Array.isArray(data.relatedFormRecords) ? data.relatedFormRecords : [];
    const historicalRecords = Array.isArray(data.historicalFormRecords) ? data.historicalFormRecords : [];
    if (crossRules.length || relatedRecords.length) {
      body.appendChild(createRelationSection(crossRules, relatedRecords));
    }
    if (historicalRecords.length) {
      body.appendChild(createHistorySection(historicalRecords));
    }

    body.appendChild(createSourceSection(Array.isArray(data.sourceChunks) ? data.sourceChunks : [], data.generationProvider, request.formId));
    body.appendChild(createMetaRow("置信度", formatConfidence(data.confidence)));
    if (request.contextKind) body.appendChild(createMetaRow("上下文类型", formatContextKind(request.contextKind, request.contextConfidence)));
    if (data.retrievalProvider) body.appendChild(createMetaRow("检索来源", data.retrievalProvider));
    if (data.generationProvider) body.appendChild(createMetaRow("生成方式", formatGenerationProvider(data.generationProvider)));
    root.appendChild(panel);
  }

  function showPanelError(request, message) {
    const rect = getCurrentAnchorRect();
    ensureRoot();
    root.innerHTML = "";
    const panel = createPanelShell(rect, request);
    panel.querySelector("[data-kd-body]").innerHTML = `
      <div class="kd-error">
        <strong>暂时无法获取解释</strong>
        <p>${escapeHtml(message)}</p>
        <p>请检查：1. 后端是否启动在 127.0.0.1:8000；2. 扩展是否已在扩展管理页重新加载；3. 后端控制台是否出现 500 错误。</p>
      </div>
    `;
    root.appendChild(panel);
  }

  function createPanelShell(rect, request) {
    const panel = document.createElement("aside");
    panel.className = PANEL_CLASS;
    const pos = clampFloatingPosition(rect, 360, 520, 12);
    panel.style.left = `${pos.left}px`;
    panel.style.top = `${pos.top}px`;
    panel.addEventListener("mousedown", (event) => event.stopPropagation());
    panel.addEventListener("mouseup", (event) => event.stopPropagation());
    panel.innerHTML = `
      <div class="kd-panel-head">
        <div>
          <p>AI 划词解释</p>
          <h2>${escapeHtml(request.fieldName || request.selectedText)}</h2>
        </div>
        <button class="kd-close" type="button" title="关闭">×</button>
      </div>
      <div class="kd-selection-chip">划选：${escapeHtml(request.selectedText)}</div>
      <div class="kd-panel-body" data-kd-body></div>
    `;
    panel.querySelector(".kd-close").addEventListener("click", hideUi);
    return panel;
  }

  function createSection(title, lines, emptyText) {
    const section = document.createElement("section");
    section.className = "kd-section";
    section.innerHTML = `<h3>${escapeHtml(title)}</h3>`;
    if (!lines.length) {
      section.appendChild(textParagraph(emptyText));
      return section;
    }
    for (const line of lines) {
      section.appendChild(textParagraph(line));
    }
    return section;
  }

  function createListSection(title, lines, emptyText) {
    const section = document.createElement("section");
    section.className = "kd-section";
    section.innerHTML = `<h3>${escapeHtml(title)}</h3>`;
    if (!lines.length) {
      section.appendChild(textParagraph(emptyText));
      return section;
    }
    const list = document.createElement("ul");
    for (const line of lines) {
      const item = document.createElement("li");
      item.textContent = line;
      list.appendChild(item);
    }
    section.appendChild(list);
    return section;
  }

  function createSourceSection(sources, generationProvider, currentFormId) {
    const section = document.createElement("section");
    section.className = "kd-section";
    section.innerHTML = "<h3>来源出处</h3>";
    if (!sources.length) {
      if (generationProvider === "llm_direct") {
        section.appendChild(textParagraph("未检索到可引用的 SOP 来源，本次由 LLM 基于划词内容和页面上下文生成通用解释。"));
      } else if (generationProvider === "llm_direct_failed") {
        section.appendChild(textParagraph("未检索到可引用的 SOP 来源，且 LLM 直接解释调用失败；请检查后端 LLM 配置、网络或模型服务状态。"));
      } else {
        section.appendChild(textParagraph("未检索到可引用的 SOP 来源，且后端 LLM 未启用或调用失败，本次只能返回兜底话术。"));
      }
      return section;
    }

    const list = document.createElement("div");
    list.className = "kd-source-list";
    for (const source of sources.slice(0, 3)) {
      const item = document.createElement("a");
      item.className = "kd-source-item";
      item.href = buildSopUrl(currentFormId, source);
      item.target = "_blank";
      item.rel = "noopener noreferrer";
      item.title = "打开 SOP 原文";
      const title = [source.source, source.title || source.section].filter(Boolean).join(" / ") || "SOP 文档";
      item.innerHTML = `
        <strong>${escapeHtml(title)}</strong>
        <p>${escapeHtml(source.content || source.text || "")}</p>
      `;
      list.appendChild(item);
    }
    section.appendChild(list);
    return section;
  }

  function buildSopUrl(currentFormId, source) {
    const formId = source?.formId || inferSourceFormId(source) || currentFormId || DEFAULT_FORM_ID;
    const chunkId = source?.id || source?.chunkId || "";
    const params = new URLSearchParams();
    params.set("formId", formId);
    if (chunkId) params.set("chunk", chunkId);
    return `${DEFAULT_FRONTEND_BASE_URL}/#/sop?${params.toString()}`;
  }

  function inferSourceFormId(source) {
    const sourceText = String(source?.source || source?.document || source?.docName || "");
    for (const [fileName, formId] of Object.entries(SOP_FORM_ID_BY_SOURCE)) {
      if (sourceText.includes(fileName)) return formId;
    }
    const chunkId = String(source?.id || source?.chunkId || "");
    for (const [fileName, formId] of Object.entries(SOP_FORM_ID_BY_SOURCE)) {
      if (chunkId.includes(fileName)) return formId;
    }
    return "";
  }

  function createRelationSection(rules, records) {
    const section = document.createElement("section");
    section.className = "kd-section";
    section.innerHTML = "<h3>表单联动</h3>";
    const groupedRules = groupCrossFormRules(rules);
    for (const rule of groupedRules.slice(0, 3)) {
      const item = document.createElement("article");
      item.className = "kd-relation-item";
      const mappings = Array.isArray(rule.fieldMappings) ? rule.fieldMappings : [];
      const mappingHtml = mappings.length
        ? `<div class="kd-relation-mappings">${mappings.slice(0, 6).map((mapping) => `
            <div class="kd-relation-mapping">
              <span>${escapeHtml(mapping.currentField || "当前字段")}</span>
              <b>→</b>
              <span>${escapeHtml(mapping.targetField || "关联字段")}</span>
            </div>
          `).join("")}</div>`
        : `<p class="kd-relation-fields">当前字段：${escapeHtml((rule.currentFields || []).join("、") || "当前划词字段")}<br>关联字段：${escapeHtml((rule.targetFields || []).join("、") || "目标表单相关字段")}</p>`;
      const explanationHtml = mappings
        .filter((mapping) => mapping.explanation)
        .slice(0, 6)
        .map((mapping) => `<p class="kd-relation-explanation"><b>${escapeHtml(mapping.currentField || "当前字段")} → ${escapeHtml(mapping.targetField || "关联字段")}：</b>${escapeHtml(mapping.explanation)}</p>`)
        .join("");
      item.innerHTML = `
        <strong>${escapeHtml(rule.targetFormName || "关联表单")} · ${escapeHtml(formatRelationType(rule.relationType))}</strong>
        ${mappingHtml}
        <div class="kd-relation-rule-list">${toLines(rule.rule).map((line) => `<p>${escapeHtml(line)}</p>`).join("")}</div>
        <span>字段关系依据：${rule.fieldMappings?.some((mapping) => String(mapping.relation || "").includes("业务语义")) ? "按业务语义匹配，请人工核对" : "SOP 联动规则"}</span>
        ${explanationHtml}
        ${shouldShowRelationReason(rule) ? `<span>关系说明：${escapeHtml(rule.relationReason)}</span>` : ""}
      `;
      section.appendChild(item);
    }
    for (const record of records.slice(0, 1)) {
      const item = document.createElement("article");
      item.className = "kd-relation-item muted";
      item.innerHTML = `
        <strong>${escapeHtml(record.formName || "历史记录")} / ${escapeHtml(record.displayName || "")}</strong>
        <p>${escapeHtml(formatRecordData(record.data))}</p>
      `;
      section.appendChild(item);
    }
    return section;
  }

  function formatRelationType(value) {
    if (value === "upstream_reference") return "上游引用";
    if (value === "downstream_reference") return "下游联动";
    return value || "业务联动";
  }

  function shouldShowRelationReason(rule) {
    const reason = String(rule.relationReason || "").trim();
    if (!reason) return false;
    return !String(rule.rule || "").includes(reason);
  }

  function groupCrossFormRules(rules) {
    const groups = new Map();
    for (const rule of rules) {
      const key = `${rule.relationId || ""}-${rule.targetFormId || rule.targetFormName || ""}`;
      const existing = groups.get(key);
      if (!existing) {
        groups.set(key, {
          ...rule,
          currentFields: [...(rule.currentFields || [])],
          targetFields: [...(rule.targetFields || [])],
          fieldMappings: [...(rule.fieldMappings || [])]
        });
        continue;
      }
      const ruleLines = new Set(toLines(existing.rule));
      for (const line of toLines(rule.rule)) {
        if (!ruleLines.has(line)) {
          existing.rule = `${existing.rule || ""}\n${line}`;
        }
      }
      existing.currentFields = [...new Set([...(existing.currentFields || []), ...(rule.currentFields || [])])];
      existing.targetFields = [...new Set([...(existing.targetFields || []), ...(rule.targetFields || [])])];
      const mappings = existing.fieldMappings || [];
      for (const mapping of rule.fieldMappings || []) {
        if (!mappings.some((item) => item.currentField === mapping.currentField && item.targetField === mapping.targetField)) {
          mappings.push(mapping);
        }
      }
      existing.fieldMappings = mappings;
      if (!existing.matchedRecordName && rule.matchedRecordName) {
        existing.matchedRecordName = rule.matchedRecordName;
      }
    }
    return Array.from(groups.values());
  }

  function createHistorySection(records) {
    const section = document.createElement("section");
    section.className = "kd-section";
    section.innerHTML = `
      <h3>历史填写案例</h3>
      <p class="kd-section-note">以下内容来自当前表单历史提交，仅作为填写参考，不代表强制规则。</p>
    `;
    for (const record of records.slice(0, 2)) {
      const item = document.createElement("article");
      item.className = "kd-history-item";
      item.innerHTML = `
        <strong>${escapeHtml(record.displayName || record.recordId || "历史记录")}</strong>
        <span>${escapeHtml(record.submittedAt || "")}</span>
        <p>${escapeHtml(formatRecordData(record.data))}</p>
      `;
      section.appendChild(item);
    }
    return section;
  }

  function createMetaRow(label, value) {
    const row = document.createElement("div");
    row.className = "kd-meta-row";
    row.innerHTML = `<span>${escapeHtml(label)}</span><strong>${escapeHtml(value)}</strong>`;
    return row;
  }

  function textParagraph(text) {
    const p = document.createElement("p");
    p.textContent = text;
    return p;
  }

  function getContextElement(selection, fallbackElement) {
    const anchor = getElementFromNode(selection?.anchorNode) || fallbackElement;
    const focus = getElementFromNode(selection?.focusNode) || fallbackElement;
    const contextSelector = [
      ".fx-field",
      ".field-name",
      ".field-label",
      ".field-component",
      ".fx-subform",
      ".subform-title",
      ".subform-cell",
      ".fx-form-data-dialog",
      ".form-data-container",
      "label",
      "[data-field-label]",
      ".field-row",
      ".form-item",
      ".ant-form-item",
      ".jdy-form-item",
      "td",
      "th",
      "section",
      "article",
      "form"
    ].join(", ");
    return anchor?.closest(contextSelector) ||
      focus?.closest(contextSelector) ||
      anchor ||
      focus ||
      document.body;
  }

  function inferContextProfile(contextElement, selectedText) {
    const routeContext = parseJiandaoyunRoute();
    const labelText = inferFieldName(contextElement, selectedText);
    const formName = inferFormName(contextElement, routeContext);
    const workflowNode = inferWorkflowNode(contextElement);
    const hasJiandaoyunField = Boolean(contextElement?.closest(".fx-field, .field-name, .field-label, .field-component, .subform-title, .subform-cell"));
    const hasJiandaoyunForm = Boolean(document.querySelector(".fx-form-data-dialog, .form-data-container, .fx-form, .jdy-page-app-view"));
    const hasFormControl = Boolean(contextElement?.closest("label, form, .form-item, .ant-form-item, .jdy-form-item, .field-row, .fx-field, .field-component"));
    const hasFieldSignal = Boolean(labelText && labelText !== selectedText);
    const hasKnownFormSignal = hasJiandaoyunForm || Boolean(routeContext.formId) || /合同|报销|费用|发票|出纳|审批|流程|表单|报价|销售|采购|库存|客户/.test(`${formName} ${document.title}`);
    const looksLikeGenericText = isGenericSelectionText(selectedText);

    if (!hasJiandaoyunField && !hasFormControl && !hasFieldSignal && looksLikeGenericText) {
      return {
        contextKind: "web-text",
        contextConfidence: 0.25,
        formId: GENERIC_FORM_ID,
        fieldName: "网页划选内容",
        formName: cleanText(document.title) || "当前网页",
        workflowNode: DEFAULT_WORKFLOW_NODE
      };
    }

    const contextConfidence = Math.min(
      0.95,
      0.35 + (hasJiandaoyunField ? 0.3 : 0) + (hasFormControl ? 0.2 : 0) + (hasFieldSignal ? 0.2 : 0) + (hasKnownFormSignal ? 0.15 : 0)
    );
    const isFormField = contextConfidence >= 0.6;
    return {
      contextKind: isFormField ? "form-field" : "web-text",
      contextConfidence,
      formId: isFormField ? inferFormId(formName, routeContext) : GENERIC_FORM_ID,
      fieldName: isFormField ? labelText : "网页划选内容",
      formName,
      workflowNode
    };
  }

  function inferFieldName(contextElement, selectedText) {
    const datasetLabel = contextElement?.getAttribute("data-field-label");
    if (datasetLabel) return datasetLabel.trim();

    const subformTitle = contextElement?.closest(".subform-title") || contextElement?.querySelector?.(".subform-title");
    const subformTitleText = cleanFieldName(subformTitle?.getAttribute("title") || subformTitle?.textContent || "");
    if (subformTitleText) return subformTitleText;

    const subformCell = contextElement?.closest(".subform-cell");
    const subformCellTitle = subformCell?.querySelector(".subform-title");
    const subformCellText = cleanFieldName(subformCellTitle?.getAttribute("title") || subformCellTitle?.textContent || subformCell?.textContent || "");
    if (subformCellText) return subformCellText;

    const fxField = contextElement?.closest(".fx-field");
    const fxFieldName = cleanFieldName(fxField?.querySelector(".field-name")?.textContent || "");
    if (fxFieldName) return fxFieldName;

    const labelText = findNearbyLabelText(contextElement);
    if (labelText) return labelText;

    return selectedText;
  }

  function cleanFieldName(text) {
    return cleanText(text)
      .replace(/^[*•·\-\s]+/, "")
      .replace(/\s+/g, " ")
      .replace(/\s*[（(][^)）]*[)）]\s*$/, "")
      .trim();
  }

  function inferFormName(contextElement, routeContext = parseJiandaoyunRoute()) {
    const dialogTitle = cleanText(document.querySelector(".fx-form-data-dialog .header-title")?.textContent || "");
    if (dialogTitle) return dialogTitle;

    if (routeContext.formId) {
      const link = document.querySelector(`a[href*="/form/${cssEscape(routeContext.formId)}"]`);
      const linkText = cleanText(link?.textContent || "");
      if (linkText) return linkText;
    }

    const titleFormName = cleanText(document.title).split("-")[0]?.trim();
    if (titleFormName) return titleFormName;

    const form = contextElement?.closest("form, section, article, main, .fx-form-data-dialog, .form-data-container") || document.body;
    const heading = form.querySelector("h1, h2, h3, [data-form-name], .form-title, .jdy-form-title, .header-title");
    const text = cleanText(heading?.getAttribute("data-form-name") || heading?.textContent || "");
    return text || cleanText(document.title) || DEFAULT_FORM_NAME;
  }

  function inferFormId(formName, routeContext = parseJiandaoyunRoute()) {
    if (routeContext.formId) return routeContext.formId;

    const text = `${formName} ${document.title}`;
    if (/报销|费用|发票|出纳/.test(text)) return "expense-reimbursement";
    return DEFAULT_FORM_ID;
  }

  function isGenericSelectionText(text) {
    const selectedText = cleanText(text);
    if (selectedText.length > 24) return true;
    if (/[，。；：、,.!?！？]/.test(selectedText)) return true;
    if (/^(保存|提交|取消|返回|编辑|删除|搜索|筛选|导出|导入|刷新|登录|注册)$/.test(selectedText)) return true;
    return false;
  }

  function inferWorkflowNode(contextElement) {
    const text = cleanText(document.body.innerText || "");
    const knownNodes = ["合同发起", "法务审核", "财务审核", "领导审批", "已生效", "报销提交", "部门审核", "财务复核", "出纳付款", "已付款"];
    for (const node of knownNodes) {
      if (text.includes(node)) return node;
    }
    const step = contextElement?.closest("[data-workflow-node], .step-item, .workflow-node, .jdy-flow-node");
    return cleanText(step?.getAttribute("data-workflow-node") || step?.textContent || "") || DEFAULT_WORKFLOW_NODE;
  }

  function collectNearbyFormData(contextElement) {
    const container = document.querySelector(".fx-form-data-dialog .form-data-container, .fx-form-data-dialog, .form-data-container") ||
      contextElement?.closest("form, main, section, article") ||
      document.body;
    const fieldEntries = collectJiandaoyunFieldData(container);
    const controls = Array.from(container.querySelectorAll("input, textarea, select"));
    const entries = [];
    for (const control of controls.slice(0, 80)) {
      const label = findControlLabel(control);
      const value = readControlValue(control);
      if (label && value) {
        entries.push([label, value]);
      }
    }
    return Object.fromEntries([...fieldEntries, ...entries].slice(0, 40));
  }

  function findNearbyLabelText(element) {
    if (!element) return "";
    const fxField = element.closest?.(".fx-field");
    const fxFieldText = cleanFieldName(fxField?.querySelector(".field-name")?.textContent || "");
    if (fxFieldText) return fxFieldText;

    const subformTitle = element.closest?.(".subform-title") || element.querySelector?.(".subform-title");
    const subformText = cleanFieldName(subformTitle?.getAttribute("title") || subformTitle?.textContent || "");
    if (subformText) return subformText;

    const label = element.closest("label");
    if (label) {
      const cloned = label.cloneNode(true);
      cloned.querySelectorAll("input, textarea, select, button, svg").forEach((node) => node.remove());
      const text = cleanText(cloned.textContent || "");
      if (text) return text.slice(0, 40);
    }
    const explicitLabel = element.querySelector?.("label, .label, .field-label, .ant-form-item-label, .jdy-form-label");
    const explicitText = cleanText(explicitLabel?.textContent || "");
    if (explicitText) return explicitText.slice(0, 40);
    return "";
  }

  function findControlLabel(control) {
    if (control.id) {
      const label = document.querySelector(`label[for="${cssEscape(control.id)}"]`);
      const text = cleanText(label?.textContent || "");
      if (text) return text.slice(0, 40);
    }
    return findNearbyLabelText(control.closest("label, .form-item, .ant-form-item, .jdy-form-item, .field-row") || control);
  }

  function parseJiandaoyunRoute() {
    const href = String(window.location.href);
    const match = href.match(/\/dashboard#\/app\/([^/]+)\/(?:form|dash)\/([^/?#]+)/);
    if (match) return { appId: match[1], formId: match[2] };
    const fallback = href.match(/[?&#]formId=([^&#]+)/);
    if (fallback) return { appId: "", formId: fallback[1] };
    return { appId: "", formId: "" };
  }

  function collectJiandaoyunFieldData(container) {
    const entries = [];
    const fields = Array.from(container.querySelectorAll(".fx-field"));
    for (const field of fields.slice(0, 80)) {
      const name = cleanFieldName(field.querySelector(".field-name")?.textContent || "");
      if (!name) continue;
      const component = field.querySelector(".field-component") || field;
      const value = readJiandaoyunFieldValue(component, name);
      if (value) entries.push([name, value]);
    }
    return entries;
  }

  function readJiandaoyunFieldValue(component, fieldName) {
    if (!component) return "";
    const input = component.querySelector("input, textarea, select");
    if (input) return readControlValue(input);

    const empty = component.querySelector(".fx-form-content-empty");
    if (empty) return "";

    const titleValues = Array.from(component.querySelectorAll(".subform-title"))
      .map((item) => cleanFieldName(item.getAttribute("title") || item.textContent || ""))
      .filter(Boolean);
    if (titleValues.length) return titleValues.slice(0, 12).join("、");

    const cloned = component.cloneNode(true);
    cloned.querySelectorAll("button, svg, i, .field-name, .field-label, .field-required").forEach((node) => node.remove());
    const text = cleanText(cloned.textContent || "");
    if (!text || text === fieldName || text === "暂无内容") return "";
    return text.slice(0, 120);
  }

  function readControlValue(control) {
    if (control instanceof HTMLSelectElement) {
      return cleanText(control.selectedOptions[0]?.textContent || control.value || "");
    }
    if (control instanceof HTMLInputElement) {
      if (["password", "hidden", "file"].includes(control.type)) return "";
      if (["checkbox", "radio"].includes(control.type)) return control.checked ? cleanText(control.value || "已选择") : "";
    }
    return cleanText(control.value || "").slice(0, 120);
  }

  function getElementFromNode(node) {
    if (!node) return null;
    return node.nodeType === Node.ELEMENT_NODE ? node : node.parentElement;
  }

  function repositionFromSelection() {
    const panel = root?.querySelector(`.${PANEL_CLASS}`);
    const button = root?.querySelector(`.${BUTTON_CLASS}`);
    if (!panel && !button) return;
    const rect = getCurrentAnchorRect();
    if (rect.width === 0 && rect.height === 0) {
      hideUi();
      return;
    }
    if (panel) {
      const pos = clampFloatingPosition(rect, 360, 520, 12);
      panel.style.left = `${pos.left}px`;
      panel.style.top = `${pos.top}px`;
    }
    if (button) {
      const pos = clampFloatingPosition(rect, 42, 34, 8);
      button.style.left = `${pos.left}px`;
      button.style.top = `${pos.top}px`;
    }
  }

  function getCurrentAnchorRect() {
    const selection = window.getSelection();
    if (selection && selection.toString().trim() && selection.rangeCount > 0 && !isSelectionInsideAssistant(selection)) {
      selectionRange = selection.getRangeAt(0).cloneRange();
      return getSelectionAnchorRect(selectionRange, selection);
    }
    if (selectionRange) {
      return getSelectionAnchorRect(selectionRange);
    }
    const activeControl = getActiveTextControl();
    if (activeControl && readActiveControlSelectionText()) {
      return activeControl.getBoundingClientRect();
    }
    return new DOMRect(80, 80, 0, 0);
  }

  function getSelectionAnchorRect(range, selection = null) {
    const clientRects = Array.from(range.getClientRects())
      .filter((rect) => rect.width > 0 && rect.height > 0)
      .filter((rect) => rect.bottom >= 0 && rect.top <= window.innerHeight);

    if (!clientRects.length) {
      return range.getBoundingClientRect();
    }

    const isBackward = selection ? isBackwardSelection(selection, range) : false;
    const anchorRect = isBackward ? clientRects[0] : clientRects[clientRects.length - 1];

    return new DOMRect(
      anchorRect.left,
      anchorRect.top,
      anchorRect.width,
      anchorRect.height
    );
  }

  function isBackwardSelection(selection, range) {
    if (!selection?.anchorNode || !selection?.focusNode) return false;

    try {
      const anchorRange = document.createRange();
      anchorRange.setStart(selection.anchorNode, selection.anchorOffset);
      anchorRange.collapse(true);
      const focusRange = document.createRange();
      focusRange.setStart(selection.focusNode, selection.focusOffset);
      focusRange.collapse(true);
      return anchorRange.compareBoundaryPoints(Range.START_TO_START, focusRange) > 0;
    } catch {
      return false;
    }
  }

  function isSelectionInsideAssistant(selection) {
    if (!selection || selection.rangeCount === 0 || !root) return false;
    const anchorElement = getElementFromNode(selection.anchorNode);
    const focusElement = getElementFromNode(selection.focusNode);
    return Boolean(
      (anchorElement && root.contains(anchorElement)) ||
      (focusElement && root.contains(focusElement))
    );
  }

  function clampFloatingPosition(rect, width, height, gap) {
    const margin = 12;
    const belowTop = rect.bottom + gap;
    const aboveTop = rect.top - height - gap;
    const hasRoomBelow = belowTop + height + margin < window.innerHeight;
    const top = hasRoomBelow ? belowTop : Math.max(margin, aboveTop);
    const preferredLeft = rect.right + gap;
    const fallbackLeft = rect.left - width - gap;
    const leftCandidate =
      preferredLeft + width + margin <= window.innerWidth
        ? preferredLeft
        : fallbackLeft;
    const preferredLeftWithinViewport = Math.min(
      Math.max(leftCandidate, margin),
      window.innerWidth - width - margin
    );
    return { left: preferredLeftWithinViewport, top: Math.max(margin, top) };
  }

  function ensureRoot() {
    root = document.getElementById(ROOT_ID);
    if (!root) {
      root = document.createElement("div");
      root.id = ROOT_ID;
      document.documentElement.appendChild(root);
    }
  }

  function hideUi(options = {}) {
    requestSeq += 1;
    currentRequest = null;
    selectionRange = null;
    clearTimeout(selectionTimer);
    clearTimeout(selectionChangeTimer);
    if (root) root.innerHTML = "";
    if (!options.keepSelection) {
      mouseIsDown = false;
    }
  }

  function selectionHasUsableText(text) {
    const selectedText = String(text || "").trim();
    return selectedText.length > 0 && selectedText.length <= 120;
  }

  function readActiveControlSelection() {
    const element = getActiveTextControl();
    if (!element) return { text: "", element: null };
    const start = element.selectionStart;
    const end = element.selectionEnd;
    if (typeof start !== "number" || typeof end !== "number" || end <= start) {
      return { text: "", element };
    }
    return { text: element.value.slice(start, end).trim(), element };
  }

  function readActiveControlSelectionText() {
    return readActiveControlSelection().text;
  }

  function getActiveTextControl() {
    const element = document.activeElement;
    if (element instanceof HTMLTextAreaElement) return element;
    if (element instanceof HTMLInputElement && !["password", "hidden", "file", "checkbox", "radio"].includes(element.type)) {
      return element;
    }
    return null;
  }

  function toLines(value) {
    if (!value) return [];
    if (Array.isArray(value)) return value.map((item) => String(item).trim()).filter(Boolean);
    return [String(value).trim()].filter(Boolean);
  }

  function formatConfidence(value) {
    if (value === undefined || value === null || value === "") return "未返回";
    const number = Number(value);
    if (!Number.isNaN(number)) return number <= 1 ? `${Math.round(number * 100)}%` : `${Math.round(number)}%`;
    return String(value);
  }

  function formatGenerationProvider(provider) {
    if (provider === "llm") return "LLM 生成";
    if (provider === "llm_text") return "LLM 文本生成";
    if (provider === "llm_direct") return "LLM 直接生成";
    if (provider === "llm_direct_text") return "LLM 直接文本生成";
    if (provider === "llm_direct_failed") return "LLM 直接生成失败";
    if (provider === "rule") return "规则抽取";
    return String(provider);
  }

  function formatContextKind(kind, confidence) {
    const label = kind === "form-field" ? "表单字段" : "网页文本";
    const number = Number(confidence);
    if (Number.isNaN(number)) return label;
    return `${label} ${Math.round(number * 100)}%`;
  }

  function formatRecordData(data) {
    if (!data || typeof data !== "object") return "";
    return Object.entries(data)
      .slice(0, 6)
      .map(([key, value]) => `${key}：${value}`)
      .join("；");
  }

  function cleanText(text) {
    return String(text || "").replace(/\s+/g, " ").trim();
  }

  function escapeHtml(text) {
    return String(text || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#039;");
  }

  function cssEscape(value) {
    if (window.CSS?.escape) return window.CSS.escape(value);
    return String(value).replace(/"/g, "\\\"");
  }
})();
