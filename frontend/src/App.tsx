import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  AlertCircle,
  ArrowLeft,
  BadgeCheck,
  Building2,
  CalendarDays,
  CheckCircle2,
  ChevronDown,
  ClipboardList,
  CreditCard,
  FileBadge2,
  FileText,
  Info,
  Loader2,
  ReceiptText,
  RefreshCcw,
  SearchCheck,
  Sparkles,
  Tags,
  WalletCards,
  X
} from "lucide-react";

type WorkflowNode = string;

type SourceChunk = {
  id?: string;
  chunkId?: string;
  formId?: string;
  title?: string;
  section?: string;
  source?: string;
  document?: string;
  docName?: string;
  content?: string;
  text?: string;
};

type AssistResponse = {
  fillLogic?: string | string[];
  warnings?: string | string[];
  sourceChunks?: SourceChunk[];
  crossFormRules?: CrossFormRule[];
  relatedFormRecords?: RelatedFormRecord[];
  historicalFormRecords?: HistoricalFormRecord[];
  confidence?: number | string;
  retrievalProvider?: string;
  generationProvider?: string;
  query?: string;
};

type CrossFormRule = {
  relationId: string;
  targetFormId: string;
  targetFormName: string;
  ruleId: string;
  rule: string;
  relationReason?: string;
  relationType?: string;
  currentFields?: string[];
  targetFields?: string[];
  fieldMappings?: FormFieldMapping[];
  matchedRecordId?: string;
  matchedRecordName?: string;
};

type FormFieldMapping = {
  currentField: string;
  targetField: string;
  relation?: string;
  explanation?: string;
};

type RelatedFormRecord = {
  relationId: string;
  formId: string;
  formName: string;
  recordId: string;
  displayName: string;
  submittedAt: string;
  data: Record<string, string>;
};

type HistoricalFormRecord = {
  formId: string;
  formName: string;
  recordId: string;
  displayName: string;
  submittedAt: string;
  data: Record<string, string>;
};

type SopDocumentChunk = {
  id: string;
  title: string;
  source: string;
  level: number;
  content: string;
};

type SopDocumentResponse = {
  formId: string;
  formName: string;
  source: string;
  chunks: SopDocumentChunk[];
};

type HelpState =
  | { status: "idle" }
  | {
      status: "loading";
      request: AssistRequest;
      progress?: string;
      preview?: { fillLogic: string; warnings: string };
      context?: AssistStreamEvent;
    }
  | { status: "success"; request: AssistRequest; data: AssistResponse }
  | { status: "error"; request: AssistRequest; message: string };

type AssistRequest = {
  selectedText: string;
  formId: string;
  fieldName: string;
  formName: string;
  workflowNode: WorkflowNode;
  formData: Record<string, string>;
};

type AssistStreamEvent = {
  type: "status" | "context" | "preview" | "done" | "error";
  stage?: string;
  message?: string;
  text?: string;
  section?: "fillLogic" | "warnings";
  response?: AssistResponse;
  sourceChunks?: SourceChunk[];
  crossFormRules?: CrossFormRule[];
  relatedFormRecords?: RelatedFormRecord[];
  historicalFormRecords?: HistoricalFormRecord[];
};

type PopupPosition = {
  top: number;
  left: number;
};

type AppRoute = { page: "form" } | { page: "sop"; chunkId: string; formId: string };

type FieldConfig = {
  name: string;
  label: string;
  value?: string;
  placeholder?: string;
  type?: "text" | "number" | "date" | "select" | "textarea";
  options?: string[];
  helper?: string;
  span?: "wide";
  icon: JSX.Element;
};

type FormConfig = {
  id: string;
  name: string;
  shortName: string;
  breadcrumb: string;
  workflowNodes: WorkflowNode[];
  sections: Array<{ title: string; description: string; fields: FieldConfig[] }>;
};

const formConfigs: FormConfig[] = [
  {
    id: "contract-management",
    name: "合同管理流程表",
    shortName: "合同管理",
    breadcrumb: "流程中心 / 合同审批 / 新建申请",
    workflowNodes: ["合同发起", "法务审核", "财务审核", "领导审批", "已生效"],
    sections: [
      {
        title: "基础信息",
        description: "用于识别合同主体、编号和业务类型，后续审批节点会复用这些信息。",
        fields: [
          {
            name: "contractName",
            label: "合同名称",
            value: "2026 年企业数字化服务采购合同",
            helper: "建议包含年度、项目或服务名称，便于归档检索。",
            icon: <FileText size={18} />
          },
          {
            name: "contractNo",
            label: "合同编号",
            value: "HT-2026-FR-0718",
            helper: "合同编号应与归档系统编号保持一致。",
            icon: <FileBadge2 size={18} />
          },
          {
            name: "contractType",
            label: "合同类型",
            type: "select",
            value: "采购合同",
            options: ["采购合同", "销售合同", "服务合同", "框架协议"],
            helper: "合同类型会影响法务和财务审核关注点。",
            icon: <ClipboardList size={18} />
          }
        ]
      },
      {
        title: "合同主体",
        description: "甲乙方名称需与营业执照或系统客户档案保持一致，避免发票和付款信息不匹配。",
        fields: [
          {
            name: "partyA",
            label: "甲方名称",
            value: "帆软软件有限公司",
            helper: "通常为本方签约主体或合同发起方。",
            icon: <Building2 size={18} />
          },
          {
            name: "partyB",
            label: "乙方名称",
            value: "杭州某某科技有限公司",
            helper: "需要与供应商主数据、发票抬头保持一致。",
            icon: <Building2 size={18} />
          }
        ]
      },
      {
        title: "金额与日期",
        description: "金额、币种和关键日期是财务审核重点，填写前应核对合同正文和付款条款。",
        fields: [
          {
            name: "amount",
            label: "合同金额",
            type: "number",
            value: "280000",
            helper: "填写含税总金额，若合同约定不含税需在备注说明。",
            icon: <WalletCards size={18} />
          },
          {
            name: "currency",
            label: "币种",
            type: "select",
            value: "人民币 CNY",
            options: ["人民币 CNY", "美元 USD", "欧元 EUR"],
            helper: "境外合同需同步确认汇率口径和付款币种。",
            icon: <WalletCards size={18} />
          },
          {
            name: "signDate",
            label: "签订日期",
            type: "date",
            value: "2026-07-18",
            helper: "应与合同签署页日期一致。",
            icon: <CalendarDays size={18} />
          },
          {
            name: "effectiveDate",
            label: "生效日期",
            type: "date",
            value: "2026-08-01",
            helper: "若有审批通过后生效条款，以合同正文约定为准。",
            icon: <CalendarDays size={18} />
          }
        ]
      },
      {
        title: "付款与发票",
        description: "付款方式、付款计划和发票信息需相互匹配，财务会重点检查节点、比例、税率和开票主体。",
        fields: [
          {
            name: "paymentMethod",
            label: "付款方式",
            type: "select",
            value: "分期付款",
            options: ["一次性付款", "分期付款", "预付款", "验收后付款"],
            helper: "选择分期付款时，应同步填写每个付款节点和比例。",
            icon: <WalletCards size={18} />
          },
          {
            name: "paymentPlan",
            label: "付款计划",
            type: "textarea",
            span: "wide",
            value: "首付款 40%，合同生效后 10 个工作日内支付；尾款 60%，项目验收通过后支付。",
            helper: "付款计划需能拆解为金额、比例、触发条件和预计时间。",
            icon: <SearchCheck size={18} />
          },
          {
            name: "invoiceInfo",
            label: "发票信息",
            type: "textarea",
            span: "wide",
            value: "供应商开具 6% 增值税专用发票，发票抬头与乙方名称一致。",
            helper: "发票类型、税率、抬头和纳税人识别号需完整。",
            icon: <ReceiptText size={18} />
          }
        ]
      },
      {
        title: "组织与补充说明",
        description: "归属部门决定预算归集和审批路径，备注说明用于记录合同正文之外的补充背景。",
        fields: [
          {
            name: "department",
            label: "归属部门",
            type: "select",
            value: "采购管理部",
            options: ["采购管理部", "销售运营部", "财务部", "产品研发部"],
            helper: "选择实际承担预算或负责履约跟进的部门。",
            icon: <Building2 size={18} />
          },
          {
            name: "remarks",
            label: "备注说明",
            type: "textarea",
            span: "wide",
            value: "本合同为年度服务采购，已完成供应商准入和预算预占。",
            helper: "仅填写与审批判断相关的信息，不替代合同正文。",
            icon: <Info size={18} />
          }
        ]
      }
    ]
  },
  {
    id: "expense-reimbursement",
    name: "费用报销流程表",
    shortName: "费用报销",
    breadcrumb: "流程中心 / 费用报销 / 新建申请",
    workflowNodes: ["报销提交", "部门审核", "财务复核", "出纳付款", "已付款"],
    sections: [
      {
        title: "报销基础信息",
        description: "用于说明费用发生背景、费用类型和金额，后续审核会根据这些信息判断真实性和预算口径。",
        fields: [
          {
            name: "expenseReason",
            label: "报销事由",
            value: "客户现场拜访产生的市内交通费",
            helper: "说明业务活动、费用原因和相关对象，避免只写“报销”。",
            icon: <FileText size={18} />
          },
          {
            name: "expenseType",
            label: "费用类型",
            type: "select",
            value: "交通费",
            options: ["差旅费", "交通费", "招待费", "办公费", "培训费"],
            helper: "费用类型会影响财务审核口径和预算科目。",
            icon: <Tags size={18} />
          },
          {
            name: "expenseAmount",
            label: "费用金额",
            type: "number",
            value: "368",
            helper: "填写本次申请报销的含税合计金额。",
            icon: <WalletCards size={18} />
          },
          {
            name: "occurredDate",
            label: "发生日期",
            type: "date",
            value: "2026-07-20",
            helper: "填写费用实际发生日期或业务活动日期。",
            icon: <CalendarDays size={18} />
          }
        ]
      },
      {
        title: "预算与票据",
        description: "所属项目、发票类型和发票号码是财务复核重点，需要与附件和预算系统保持一致。",
        fields: [
          {
            name: "project",
            label: "所属项目",
            value: "华东区客户成功支持项目",
            helper: "选择承担该费用的项目、成本中心或预算项目。",
            icon: <Building2 size={18} />
          },
          {
            name: "invoiceType",
            label: "发票类型",
            type: "select",
            value: "电子发票",
            options: ["增值税专用发票", "普通发票", "电子发票", "其他合规票据"],
            helper: "发票类型应与上传附件一致。",
            icon: <ReceiptText size={18} />
          },
          {
            name: "invoiceNo",
            label: "发票号码",
            value: "033002600211",
            helper: "填写票面载明的完整号码，财务会检查是否重复报销。",
            icon: <FileBadge2 size={18} />
          }
        ]
      },
      {
        title: "付款与附件",
        description: "收款账户决定付款准确性，附件说明用于解释票据、支付凭证和特殊差异。",
        fields: [
          {
            name: "paymentAccount",
            label: "收款账户",
            value: "员工本人招商银行尾号 6821",
            helper: "员工报销通常使用本人已备案银行卡。",
            icon: <CreditCard size={18} />
          },
          {
            name: "attachmentNote",
            label: "附件说明",
            type: "textarea",
            span: "wide",
            value: "已上传电子发票、打车平台行程单和客户拜访记录截图。",
            helper: "概括已上传凭证，金额或日期不一致时需说明原因。",
            icon: <SearchCheck size={18} />
          }
        ]
      }
    ]
  }
];

const defaultFormId = formConfigs[0].id;
const apiBaseUrl = "http://localhost:8000";
const apiUrl = `${apiBaseUrl}/api/assist`;
const apiStreamUrl = `${apiBaseUrl}/api/assist/stream`;
const sopUrl = `${apiBaseUrl}/api/sop`;

function toLines(value?: string | string[]) {
  if (!value) return [];
  return Array.isArray(value) ? value.filter(Boolean) : [value];
}

function formatConfidence(value: AssistResponse["confidence"]) {
  if (value === undefined || value === null || value === "") return "未返回";
  if (typeof value === "number") {
    return value <= 1 ? `${Math.round(value * 100)}%` : `${Math.round(value)}%`;
  }
  return value;
}

function getElementFromNode(node: Node | null) {
  if (!node) return null;
  return node.nodeType === Node.ELEMENT_NODE ? (node as Element) : node.parentElement;
}

function isEditableElement(element: Element | null) {
  return Boolean(element?.closest("input, textarea, select, [contenteditable='true']"));
}

function selectionTouchesEditableControl(selection: Selection) {
  return isEditableElement(getElementFromNode(selection.anchorNode)) || isEditableElement(getElementFromNode(selection.focusNode));
}

function clampPosition(rect: DOMRect): PopupPosition {
  const cardWidth = 340;
  const margin = 16;
  const left = Math.min(Math.max(rect.left, margin), window.innerWidth - cardWidth - margin);
  const top = Math.min(Math.max(rect.bottom + 10, margin), window.innerHeight - 260);
  return { left, top };
}

function collectFormData(root: HTMLElement): Record<string, string> {
  const data: Record<string, string> = {};
  root.querySelectorAll<HTMLElement>("[data-field-label]").forEach((fieldElement) => {
    const label = fieldElement.dataset.fieldLabel;
    if (!label) return;

    const control = fieldElement.querySelector<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>(
      "input, select, textarea"
    );
    const value = control?.value?.trim();
    if (value) {
      data[label] = value;
    }
  });
  return data;
}

function countFields(form: FormConfig) {
  return form.sections.reduce((count, section) => count + section.fields.length, 0);
}

function formatRecordFields(data: Record<string, string>, maxItems = 5) {
  return Object.entries(data)
    .filter(([, value]) => Boolean(String(value).trim()))
    .slice(0, maxItems)
    .map(([key, value]) => `${key}：${value}`);
}

function groupCrossFormRules(rules: CrossFormRule[]): CrossFormRule[] {
  const groups = new Map<string, CrossFormRule>();
  for (const rule of rules) {
    const key = `${rule.relationId}-${rule.targetFormId}`;
    const existing = groups.get(key);
    if (!existing) {
      groups.set(key, {
        ...rule,
        rule: rule.rule,
        currentFields: [...(rule.currentFields ?? [])],
        targetFields: [...(rule.targetFields ?? [])],
        fieldMappings: [...(rule.fieldMappings ?? [])]
      });
      continue;
    }

    const ruleLines = new Set(existing.rule.split("\n").map((line) => line.trim()).filter(Boolean));
    if (rule.rule.trim() && !ruleLines.has(rule.rule.trim())) {
      existing.rule = `${existing.rule}\n${rule.rule}`;
    }
    existing.currentFields = Array.from(new Set([...(existing.currentFields ?? []), ...(rule.currentFields ?? [])]));
    existing.targetFields = Array.from(new Set([...(existing.targetFields ?? []), ...(rule.targetFields ?? [])]));
    const mappings = [...(existing.fieldMappings ?? [])];
    for (const mapping of rule.fieldMappings ?? []) {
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

function formatRelationType(value?: string) {
  if (value === "upstream_reference") return "上游引用";
  if (value === "downstream_reference") return "下游联动";
  return value || "业务联动";
}

function shouldShowRelationReason(rule: CrossFormRule) {
  const reason = rule.relationReason?.trim();
  if (!reason) return false;
  return !rule.rule.includes(reason);
}

function readRouteFromHash(): AppRoute {
  const hash = window.location.hash;
  if (!hash.startsWith("#/sop")) return { page: "form" };

  const queryIndex = hash.indexOf("?");
  const params = new URLSearchParams(queryIndex >= 0 ? hash.slice(queryIndex + 1) : "");
  return {
    page: "sop",
    chunkId: params.get("chunk") ?? "",
    formId: params.get("formId") ?? defaultFormId,
  };
}

function buildSopHref(formId: string, chunkId?: string) {
  const params = new URLSearchParams();
  params.set("formId", formId);
  if (chunkId) params.set("chunk", chunkId);
  return `#/sop${params.toString() ? `?${params.toString()}` : ""}`;
}

export default function App() {
  const [route, setRoute] = useState<AppRoute>(() => readRouteFromHash());

  useEffect(() => {
    const handleHashChange = () => setRoute(readRouteFromHash());
    window.addEventListener("hashchange", handleHashChange);
    return () => window.removeEventListener("hashchange", handleHashChange);
  }, []);

  if (route.page === "sop") {
    return <SopDocumentPage formId={route.formId} targetChunkId={route.chunkId} />;
  }

  return <FormAssistApp />;
}

function FormAssistApp() {
  const formRef = useRef<HTMLDivElement>(null);
  const requestSeqRef = useRef(0);
  const selectionRangeRef = useRef<Range | null>(null);
  const pendingSelectionTimerRef = useRef<number | null>(null);
  const previewQueueRef = useRef<Array<{ section: "fillLogic" | "warnings"; text: string }>>([]);
  const previewStateRef = useRef({ fillLogic: "", warnings: "" });
  const previewTimerRef = useRef<number | null>(null);
  const finalResponseRef = useRef<AssistResponse | null>(null);
  const suppressAssistUntilRef = useRef(0);
  const [activeFormId, setActiveFormId] = useState(defaultFormId);
  const activeForm = formConfigs.find((form) => form.id === activeFormId) ?? formConfigs[0];
  const [workflowNode, setWorkflowNode] = useState<WorkflowNode>(activeForm.workflowNodes[0]);
  const [helpState, setHelpState] = useState<HelpState>({ status: "idle" });
  const [popupPosition, setPopupPosition] = useState<PopupPosition>({ top: 120, left: 520 });

  const resetPreview = useCallback(() => {
    previewQueueRef.current = [];
    previewStateRef.current = { fillLogic: "", warnings: "" };
    finalResponseRef.current = null;
    if (previewTimerRef.current !== null) {
      window.clearTimeout(previewTimerRef.current);
      previewTimerRef.current = null;
    }
  }, []);

  const enqueuePreview = useCallback(
    (section: "fillLogic" | "warnings", text: string, requestSeq: number) => {
      if (!text) return;
      previewQueueRef.current.push({ section, text });
      if (previewTimerRef.current !== null) return;

      const drain = () => {
        const item = previewQueueRef.current[0];
        if (!item) {
          previewTimerRef.current = null;
          return;
        }
        const character = item.text.charAt(0);
        item.text = item.text.slice(1);
        if (!item.text) previewQueueRef.current.shift();
        previewStateRef.current[item.section] += character;
        if (requestSeqRef.current === requestSeq) {
          setHelpState((current) =>
            current.status === "loading"
              ? { ...current, preview: { ...previewStateRef.current } }
              : current
          );
        }
        previewTimerRef.current = window.setTimeout(drain, 18);
      };
      previewTimerRef.current = window.setTimeout(drain, 18);
    },
    []
  );

  const requestAssist = useCallback(async (request: AssistRequest) => {
    const requestSeq = requestSeqRef.current + 1;
    requestSeqRef.current = requestSeq;
    resetPreview();
    setHelpState({ status: "loading", request, progress: "正在连接流式服务..." });

    try {
      const response = await fetch(apiStreamUrl, {
        method: "POST",
        headers: {
          "Content-Type": "application/json"
        },
        body: JSON.stringify(request)
      });

      if (!response.ok) {
        throw new Error(`接口返回 ${response.status}`);
      }

      if (!response.body) throw new Error("接口未返回流式响应");
      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      let completed = false;

      const consumeEvent = (event: AssistStreamEvent) => {
        if (requestSeqRef.current !== requestSeq) return;
        if (event.type === "status") {
          setHelpState((current) =>
            current.status === "loading"
              ? { ...current, progress: event.message || "正在生成解释..." }
              : current
          );
        } else if (event.type === "context") {
          setHelpState((current) =>
            current.status === "loading"
              ? { ...current, progress: event.message || "已完成 SOP 检索。", context: event }
              : current
          );
        } else if (event.type === "preview" && event.section) {
          enqueuePreview(event.section, event.text || "", requestSeq);
        } else if (event.type === "done" && event.response) {
          completed = true;
          finalResponseRef.current = event.response;
        } else if (event.type === "error") {
          throw new Error(event.message || "流式生成失败");
        }
      };

      const parseBuffer = (flush = false) => {
        const frames = buffer.split(/\r?\n\r?\n/);
        buffer = flush ? "" : frames.pop() || "";
        for (const frame of frames) {
          const dataLine = frame
            .split(/\r?\n/)
            .find((line) => line.startsWith("data:"));
          if (!dataLine) continue;
          const rawData = dataLine.slice(5).trim();
          if (!rawData) continue;
          let event: AssistStreamEvent;
          try {
            event = JSON.parse(rawData) as AssistStreamEvent;
          } catch {
            throw new Error("流式接口返回了无法解析的事件");
          }
          consumeEvent(event);
        }
      };

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        parseBuffer();
      }
      buffer += decoder.decode();
      parseBuffer(true);
      if (!completed) throw new Error("流式接口未返回完整结果");
      await waitForPreviewDrain(requestSeq);
      if (requestSeqRef.current !== requestSeq) return;
      const finalResponse = finalResponseRef.current;
      if (!finalResponse) throw new Error("流式接口未返回完整结果");
      finalResponseRef.current = null;
      setHelpState({ status: "success", request, data: finalResponse });
    } catch (error) {
      if (requestSeqRef.current !== requestSeq) return;
      try {
        const response = await fetch(apiUrl, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(request)
        });
        if (!response.ok) throw new Error(`接口返回 ${response.status}`);
        const data = (await response.json()) as AssistResponse;
        if (requestSeqRef.current !== requestSeq) return;
        setHelpState({ status: "success", request, data });
        return;
      } catch (fallbackError) {
        if (requestSeqRef.current !== requestSeq) return;
        setHelpState({
          status: "error",
          request,
          message: fallbackError instanceof Error ? fallbackError.message : error instanceof Error ? error.message : "请求失败"
        });
      }
    }
  }, [enqueuePreview, resetPreview]);

  const waitForPreviewDrain = useCallback(
    (requestSeq: number) =>
      new Promise<void>((resolve) => {
        const check = () => {
          if (
            requestSeqRef.current !== requestSeq ||
            (!previewQueueRef.current.length && previewTimerRef.current === null)
          ) {
            resolve();
            return;
          }
          window.setTimeout(check, 24);
        };
        check();
      }),
    []
  );

  const clearPendingSelection = useCallback(() => {
    if (pendingSelectionTimerRef.current === null) return;
    window.clearTimeout(pendingSelectionTimerRef.current);
    pendingSelectionTimerRef.current = null;
  }, []);

  const hideAssist = useCallback(() => {
    clearPendingSelection();
    resetPreview();
    requestSeqRef.current += 1;
    selectionRangeRef.current = null;
    setHelpState({ status: "idle" });
  }, [clearPendingSelection, resetPreview]);

  const closeAssist = useCallback(() => {
    hideAssist();
    window.getSelection()?.removeAllRanges();
  }, [hideAssist]);

  const suppressAssist = useCallback(() => {
    suppressAssistUntilRef.current = Date.now() + 900;
    hideAssist();
  }, [hideAssist]);

  useEffect(() => {
    return () => clearPendingSelection();
  }, [clearPendingSelection]);

  useEffect(() => {
    const handleKeyDown = (event: KeyboardEvent) => {
      const key = event.key.toLowerCase();
      if ((event.ctrlKey || event.metaKey) && ["c", "x", "v"].includes(key)) {
        suppressAssist();
      }
      if (event.key === "Escape") {
        closeAssist();
      }
    };

    const handleClipboard = () => suppressAssist();
    document.addEventListener("keydown", handleKeyDown, true);
    document.addEventListener("copy", handleClipboard, true);
    document.addEventListener("cut", handleClipboard, true);
    document.addEventListener("paste", handleClipboard, true);
    return () => {
      document.removeEventListener("keydown", handleKeyDown, true);
      document.removeEventListener("copy", handleClipboard, true);
      document.removeEventListener("cut", handleClipboard, true);
      document.removeEventListener("paste", handleClipboard, true);
    };
  }, [closeAssist, suppressAssist]);

  const handleSelection = useCallback(() => {
    if (Date.now() < suppressAssistUntilRef.current) return;

    const selection = window.getSelection();
    const selectedText = selection?.toString().trim();

    if (!selection || !selectedText || selection.rangeCount === 0 || !formRef.current) return;
    if (selectionTouchesEditableControl(selection)) return;

    const range = selection.getRangeAt(0);
    if (!formRef.current.contains(range.commonAncestorContainer)) return;

    const anchorElement = getElementFromNode(selection.anchorNode);
    const focusElement = getElementFromNode(selection.focusNode);
    const contextElement =
      anchorElement?.closest<HTMLElement>("[data-field-label], [data-section-title]") ??
      focusElement?.closest<HTMLElement>("[data-field-label], [data-section-title]");

    const fieldName =
      contextElement?.dataset.fieldLabel ??
      contextElement?.dataset.sectionTitle ??
      selectedText;

    selectionRangeRef.current = range.cloneRange();
    setPopupPosition(clampPosition(range.getBoundingClientRect()));
    void requestAssist({
      selectedText,
      formId: activeForm.id,
      fieldName,
      formName: activeForm.name,
      workflowNode,
      formData: collectFormData(formRef.current)
    });
  }, [activeForm.id, activeForm.name, requestAssist, workflowNode]);

  const scheduleSelectionAssist = useCallback(() => {
    clearPendingSelection();
    pendingSelectionTimerRef.current = window.setTimeout(() => {
      pendingSelectionTimerRef.current = null;
      handleSelection();
    }, 320);
  }, [clearPendingSelection, handleSelection]);

  const switchForm = useCallback(
    (formId: string) => {
      const nextForm = formConfigs.find((form) => form.id === formId);
      if (!nextForm || nextForm.id === activeForm.id) return;
      closeAssist();
      setActiveFormId(nextForm.id);
      setWorkflowNode(nextForm.workflowNodes[0]);
    },
    [activeForm.id, closeAssist]
  );

  useEffect(() => {
    const handleMouseUp = (event: MouseEvent) => {
      const target = event.target instanceof Element ? event.target : null;
      if (target?.closest(".assist-card")) return;
      if (isEditableElement(target)) return;
      if (helpState.status !== "idle") {
        closeAssist();
        return;
      }
      scheduleSelectionAssist();
    };
    document.addEventListener("mouseup", handleMouseUp);
    return () => document.removeEventListener("mouseup", handleMouseUp);
  }, [closeAssist, helpState.status, scheduleSelectionAssist]);

  useEffect(() => {
    if (helpState.status === "idle") return;

    let animationFrame = 0;
    const updatePopupPosition = () => {
      if (animationFrame) return;
      animationFrame = window.requestAnimationFrame(() => {
        animationFrame = 0;
        const range = selectionRangeRef.current;
        if (!range) return;
        const rect = range.getBoundingClientRect();
        if (rect.width === 0 && rect.height === 0) {
          closeAssist();
          return;
        }
        setPopupPosition(clampPosition(rect));
      });
    };

    window.addEventListener("scroll", updatePopupPosition, true);
    window.addEventListener("resize", updatePopupPosition);
    return () => {
      window.removeEventListener("scroll", updatePopupPosition, true);
      window.removeEventListener("resize", updatePopupPosition);
      if (animationFrame) window.cancelAnimationFrame(animationFrame);
    };
  }, [closeAssist, helpState.status]);

  const activeRequest = helpState.status === "idle" ? null : helpState.request;

  const completionStats = useMemo(
    () => [
      { label: "字段总数", value: String(countFields(activeForm)) },
      { label: "当前节点", value: workflowNode },
      { label: "SOP 映射", value: "N:N" }
    ],
    [activeForm, workflowNode]
  );

  return (
    <main className="app-shell">
      <aside className="sidebar">
        <div className="brand-row">
          <div className="brand-icon">
            <Sparkles size={20} />
          </div>
          <div>
            <h1>{activeForm.shortName}</h1>
            <p>流程表单填写帮助 demo</p>
          </div>
        </div>

        <div className="form-switcher" aria-label="表单选择">
          {formConfigs.map((form) => (
            <button
              className={form.id === activeForm.id ? "form-switch-item active" : "form-switch-item"}
              key={form.id}
              onClick={() => switchForm(form.id)}
              type="button"
            >
              <span>{form.shortName}</span>
              <small>{form.id === activeForm.id ? "当前表单" : "切换填写"}</small>
            </button>
          ))}
        </div>

        <nav className="step-list" aria-label="流程节点">
          {activeForm.workflowNodes.map((node, index) => (
            <button
              className={node === workflowNode ? "step-item active" : "step-item"}
              key={node}
              onClick={() => setWorkflowNode(node)}
              type="button"
            >
              <span className="step-index">{index + 1}</span>
              <span>{node}</span>
            </button>
          ))}
        </nav>

        <div className="sidebar-panel">
          <div className="panel-title">
            <BadgeCheck size={16} />
            填报状态
          </div>
          {completionStats.map((item) => (
            <div className="stat-row" key={item.label}>
              <span>{item.label}</span>
              <strong>{item.value}</strong>
            </div>
          ))}
        </div>
      </aside>

      <section className="workspace">
        <header className="toolbar">
          <div>
            <p className="breadcrumb">{activeForm.breadcrumb}</p>
            <h2>{activeForm.name}</h2>
          </div>
          <div className="toolbar-actions">
            <button className="ghost-button" type="button">
              暂存
            </button>
            <button className="primary-button" type="button">
              提交审批
            </button>
          </div>
        </header>

        <div className="notice-line">
          <Info size={16} />
          在字段名、分割线标题或说明文字上划选文本，即可查看基于 SOP 的填写建议。
        </div>

        <div className="form-surface" ref={formRef}>
          {activeForm.sections.map((section) => (
            <section className="form-section" key={section.title}>
              <div
                className="section-header"
                data-section-title={section.title}
              >
                <h3>{section.title}</h3>
                <p>{section.description}</p>
              </div>
              <div className="field-grid">
                {section.fields.map((field) => (
                  <FormField key={field.name} field={field} />
                ))}
              </div>
            </section>
          ))}
        </div>
      </section>

      {activeRequest && (
        <AssistCard
          helpState={helpState}
          position={popupPosition}
          onClose={closeAssist}
          onRetry={() => requestAssist(activeRequest)}
        />
      )}
    </main>
  );
}

function FormField({ field }: { field: FieldConfig }) {
  return (
    <label
      className={field.span === "wide" ? "field-row wide" : "field-row"}
      data-field-label={field.label}
      data-field-name={field.name}
    >
      <span className="field-label">
        <span className="field-icon">{field.icon}</span>
        {field.label}
      </span>
      {field.type === "select" ? (
        <span className="select-shell">
          <select defaultValue={field.value} aria-label={field.label}>
            {field.options?.map((option) => (
              <option key={option}>{option}</option>
            ))}
          </select>
          <ChevronDown size={16} />
        </span>
      ) : field.type === "textarea" ? (
        <textarea defaultValue={field.value} aria-label={field.label} rows={3} />
      ) : (
        <input
          aria-label={field.label}
          defaultValue={field.value}
          placeholder={field.placeholder}
          type={field.type ?? "text"}
        />
      )}
      {field.helper && <span className="field-helper">{field.helper}</span>}
    </label>
  );
}

function AssistCard({
  helpState,
  onClose,
  onRetry,
  position
}: {
  helpState: HelpState;
  onClose: () => void;
  onRetry: () => void;
  position: PopupPosition;
}) {
  const request = helpState.status === "idle" ? null : helpState.request;
  if (!request) return null;

  const sources = helpState.status === "success" ? helpState.data.sourceChunks ?? [] : [];
  const crossFormRules = helpState.status === "success" ? helpState.data.crossFormRules ?? [] : [];
  const groupedCrossFormRules = groupCrossFormRules(crossFormRules);
  const relatedFormRecords = helpState.status === "success" ? helpState.data.relatedFormRecords ?? [] : [];
  const historicalFormRecords = helpState.status === "success" ? helpState.data.historicalFormRecords ?? [] : [];
  const isDirectLlmAnswer =
    helpState.status === "success" && helpState.data.generationProvider === "llm_direct";

  return (
    <aside
      className="assist-card"
      style={{ top: position.top, left: position.left }}
      aria-live="polite"
      onMouseDown={(event) => event.stopPropagation()}
      onMouseUp={(event) => event.stopPropagation()}
    >
      <div className="assist-head">
        <div>
          <p>AI 填写帮助</p>
          <h4>{request.fieldName}</h4>
        </div>
        <button
          className="icon-button"
          onClick={onClose}
          onMouseDown={(event) => {
            event.preventDefault();
            event.stopPropagation();
          }}
          title="关闭"
          type="button"
        >
          <X size={16} />
        </button>
      </div>

      <div className="selection-chip">划选：{request.selectedText}</div>

      {helpState.status === "loading" && (
        <div className="empty-state stream-loading">
          <Loader2 className="spin" size={22} />
          <div>
            <span>{helpState.progress || "正在查询 SOP 并生成建议..."}</span>
            {helpState.preview && (
              <div className="stream-preview">
                {helpState.preview.fillLogic && (
                  <p><strong>填写建议</strong>{helpState.preview.fillLogic}</p>
                )}
                {helpState.preview.warnings && (
                  <p><strong>注意事项</strong>{helpState.preview.warnings}</p>
                )}
              </div>
            )}
          </div>
        </div>
      )}

      {helpState.status === "error" && (
        <div className="error-state">
          <AlertCircle size={20} />
          <div>
            <strong>暂时无法获取建议</strong>
            <p>{helpState.message}。请确认后端服务已启动在 localhost:8000。</p>
          </div>
          <button className="retry-button" onClick={onRetry} type="button">
            <RefreshCcw size={15} />
            重试
          </button>
        </div>
      )}

      {helpState.status === "success" && (
        <div className="assist-content">
          <section>
            <div className="content-title">
              <CheckCircle2 size={16} />
              填写逻辑
            </div>
            {toLines(helpState.data.fillLogic).length > 0 ? (
              toLines(helpState.data.fillLogic).map((line) => <p key={line}>{line}</p>)
            ) : (
              <p>暂无明确填写逻辑。</p>
            )}
          </section>

          <section>
            <div className="content-title">
              <AlertCircle size={16} />
              注意事项
            </div>
            {toLines(helpState.data.warnings).length > 0 ? (
              <ul>
                {toLines(helpState.data.warnings).map((warning) => (
                  <li key={warning}>{warning}</li>
                ))}
              </ul>
            ) : (
              <p>暂无明确注意事项。</p>
            )}
          </section>

          {(crossFormRules.length > 0 || relatedFormRecords.length > 0) && (
            <section>
              <div className="content-title">
                <SearchCheck size={16} />
                表单联动
              </div>
              {groupedCrossFormRules.length > 0 && (
                <div className="relation-list">
                  {groupedCrossFormRules.map((rule) => (
                    <article className="relation-item" key={`${rule.relationId}-${rule.targetFormId}`}>
                      <strong>{rule.targetFormName} · {formatRelationType(rule.relationType)}</strong>
                      {rule.fieldMappings?.length ? (
                        <div className="relation-mapping-list">
                          {rule.fieldMappings.slice(0, 6).map((mapping) => (
                            <div className="relation-mapping" key={`${mapping.currentField}-${mapping.targetField}`}>
                              <span>{mapping.currentField}</span>
                              <b>→</b>
                              <span>{mapping.targetField}</span>
                            </div>
                          ))}
                        </div>
                      ) : (
                        <p className="relation-fields">
                          当前字段：{rule.currentFields?.join("、") || "当前划词字段"}
                          <br />
                          关联字段：{rule.targetFields?.join("、") || "目标表单相关字段"}
                        </p>
                      )}
                      <div className="relation-rule-list">
                        {toLines(rule.rule).map((line) => <p key={line}>{line}</p>)}
                      </div>
                      <span>字段关系依据：{rule.fieldMappings?.some((mapping) => mapping.relation?.includes("业务语义")) ? "按业务语义匹配，请人工核对" : "SOP 联动规则"}</span>
                      {rule.fieldMappings?.some((mapping) => mapping.explanation) && (
                        <div className="relation-explanation-list">
                          {rule.fieldMappings.slice(0, 6).map((mapping) => (
                            mapping.explanation ? (
                              <p key={`${mapping.currentField}-${mapping.targetField}-explanation`}>
                                <b>{mapping.currentField} → {mapping.targetField}：</b>{mapping.explanation}
                              </p>
                            ) : null
                          ))}
                        </div>
                      )}
                      {shouldShowRelationReason(rule) && <span>关系说明：{rule.relationReason}</span>}
                      {rule.matchedRecordName && <span>匹配记录：{rule.matchedRecordName}</span>}
                    </article>
                  ))}
                </div>
              )}
              {relatedFormRecords.length > 0 && (
                <div className="record-list">
                  {relatedFormRecords.map((record) => (
                    <article className="record-item" key={record.recordId}>
                      <strong>{record.formName} / {record.displayName}</strong>
                      <ul>
                        {formatRecordFields(record.data).map((line) => (
                          <li key={line}>{line}</li>
                        ))}
                      </ul>
                    </article>
                  ))}
                </div>
              )}
            </section>
          )}

          {historicalFormRecords.length > 0 && (
            <section>
              <div className="content-title">
                <ClipboardList size={16} />
                历史填写案例
              </div>
              <p className="section-note">以下内容来自当前表单的历史提交，仅作为填写参考，不代表强制规则。</p>
              <div className="record-list">
                {historicalFormRecords.map((record) => (
                  <article className="record-item history-record-item" key={record.recordId}>
                    <strong>{record.displayName}</strong>
                    <span className="record-time">{record.submittedAt}</span>
                    <ul>
                      {formatRecordFields(record.data).map((line) => (
                        <li key={line}>{line}</li>
                      ))}
                    </ul>
                  </article>
                ))}
              </div>
            </section>
          )}

          <section>
            <div className="content-title">
              <FileText size={16} />
              来源出处
            </div>
            {sources.length > 0 ? (
              <div className="source-list">
                {sources.map((source, index) => (
                  <a
                    className="source-item source-link"
                    href={buildSopHref(source.formId ?? request.formId, source.id ?? source.chunkId)}
                    key={`${source.id ?? source.chunkId ?? index}`}
                  >
                    <strong>
                      {source.document ?? source.docName ?? source.source ?? "SOP 文档"}
                      {source.section || source.title ? ` / ${source.section ?? source.title}` : ""}
                    </strong>
                    {(source.content || source.text) && <p>{source.content ?? source.text}</p>}
                  </a>
                ))}
              </div>
            ) : isDirectLlmAnswer ? (
              <p>未检索到可引用的 SOP 来源，本次内容由 LLM 基于通用业务经验生成。</p>
            ) : (
              <p>后端未返回来源片段。</p>
            )}
          </section>

          <div className="confidence-row">
            <span>置信度</span>
            <strong>{formatConfidence(helpState.data.confidence)}</strong>
          </div>
          {helpState.data.retrievalProvider && (
            <div className="confidence-row muted">
              <span>检索来源</span>
              <strong>{helpState.data.retrievalProvider}</strong>
            </div>
          )}
          {helpState.data.generationProvider && (
            <div className="confidence-row muted">
              <span>生成方式</span>
              <strong>{formatGenerationProvider(helpState.data.generationProvider)}</strong>
            </div>
          )}
        </div>
      )}
    </aside>
  );
}

function SopDocumentPage({ formId, targetChunkId }: { formId: string; targetChunkId: string }) {
  const [documentState, setDocumentState] = useState<
    | { status: "loading" }
    | { status: "success"; data: SopDocumentResponse }
    | { status: "error"; message: string }
  >({ status: "loading" });

  useEffect(() => {
    let ignore = false;
    async function loadDocument() {
      setDocumentState({ status: "loading" });
      try {
        const url = `${sopUrl}?formId=${encodeURIComponent(formId)}`;
        const response = await fetch(url);
        if (!response.ok) {
          throw new Error(`接口返回 ${response.status}`);
        }
        const data = (await response.json()) as SopDocumentResponse;
        if (!ignore) setDocumentState({ status: "success", data });
      } catch (error) {
        if (!ignore) {
          setDocumentState({
            status: "error",
            message: error instanceof Error ? error.message : "请求失败"
          });
        }
      }
    }

    void loadDocument();
    return () => {
      ignore = true;
    };
  }, [formId]);

  useEffect(() => {
    if (documentState.status !== "success" || !targetChunkId) return;
    const target = document.getElementById(domIdFromChunkId(targetChunkId));
    target?.scrollIntoView({ block: "center" });
  }, [documentState.status, targetChunkId]);

  return (
    <main className="sop-page">
      <header className="sop-toolbar">
        <a className="back-link" href="#">
          <ArrowLeft size={17} />
          返回表单
        </a>
        <div>
          <p className="breadcrumb">SOP 原文 / 来源追溯</p>
          <h1>{documentState.status === "success" ? documentState.data.formName : "SOP 原文"}</h1>
        </div>
      </header>

      <section className="sop-document" aria-label="SOP 文档原文">
        {documentState.status === "loading" && (
          <div className="sop-state">
            <Loader2 className="spin" size={22} />
            <span>正在加载 SOP 原文...</span>
          </div>
        )}

        {documentState.status === "error" && (
          <div className="sop-state error">
            <AlertCircle size={22} />
            <span>{documentState.message}，请确认后端服务已启动。</span>
          </div>
        )}

        {documentState.status === "success" &&
          documentState.data.chunks.map((chunk) => {
            const active = targetChunkId === chunk.id;
            return (
              <article
                className={active ? "sop-chunk active" : "sop-chunk"}
                id={domIdFromChunkId(chunk.id)}
                key={chunk.id}
              >
                <div className="sop-chunk-meta">
                  <span>{chunk.id}</span>
                  {active && <strong>当前引用</strong>}
                </div>
                <h2>{chunk.title}</h2>
                <pre>{chunk.content}</pre>
              </article>
            );
          })}
      </section>
    </main>
  );
}

function domIdFromChunkId(chunkId: string) {
  return `sop-${encodeURIComponent(chunkId).replace(/%/g, "-")}`;
}

function formatGenerationProvider(provider: string): string {
  if (provider === "llm") return "LLM 生成";
  if (provider === "llm_text") return "LLM 文本生成";
  if (provider === "llm_direct") return "LLM 直接生成";
  if (provider === "llm_direct_text") return "LLM 直接文本生成";
  if (provider === "rule") return "规则抽取";
  return provider;
}
