# 技术实现方案

## 1. 目标链路

```text
用户划词
  -> 前端识别选区和字段上下文
  -> POST /api/assist
  -> 后端构造检索查询
  -> 根据 formId 选择当前表单对应 SOP
  -> RAG 检索该 SOP
  -> 生成结构化填写建议
  -> 前端提示卡片展示
```

## 2. 前端设计

前端支持多张流程表单切换，当前 demo 包含合同管理流程表和费用报销流程表。每张表单拥有独立字段配置、流程节点和 SOP 映射。

关键能力：

1. 展示真实感较强的流程表单。
2. 捕获用户文本选择。
3. 判断选区所属字段。
4. 在选区附近展示提示卡片。
5. 调用后端接口并渲染结果。

请求字段建议：

```json
{
  "formId": "contract-management",
  "selectedText": "付款方式",
  "fieldName": "付款方式",
  "formName": "合同管理",
  "workflowNode": "合同发起"
}
```

## 3. 后端设计

后端提供 `POST /api/assist`。

为降低等待 LLM 完整响应的体感延迟，新增 `POST /api/assist/stream`。该接口以 SSE 返回 `status`、`context`、`preview`、`done` 和 `error` 事件。后端从模型尚未完成的 JSON 中提取“填写建议”和“注意事项”的自然语言增量，不把 `fillLogic`、`warnings` 等 JSON 字段名直接展示给用户。由于接口是 POST，Web Demo 与浏览器插件使用 `fetch()` + `ReadableStream` 读取；收到 `preview` 时逐字展示生成预览，收到 `done` 后切换为完整结构化 `AssistResponse`。原 `/api/assist` 保留作为兼容和回退接口。

请求中的 `formId` 是 SOP 隔离的核心字段。后端会基于 `formId` 选择对应 SOP，只在该 SOP 内做本地检索；如果未传 `formId`，为了兼容旧请求，默认使用 `contract-management`。

响应字段建议：

```json
{
  "fillLogic": "根据合同正文中的付款条款选择付款方式。",
  "warnings": ["若选择分期付款，应同步填写付款计划。"],
  "sourceChunks": [
    {
      "chunkId": "contract-management-sop#4.2",
      "title": "4.2 付款方式",
      "content": "付款方式需根据合同正文中的付款条款填写。"
    }
  ],
  "confidence": "high"
}
```

## 4. RAG 策略

当前后端支持两种检索方式，其中默认使用本地轻量 RAG：

1. 本地 SOP BM25 检索：根据 `formId` 读取对应 SOP，例如 `contract-management -> contract-management-sop.md`、`expense-reimbursement -> expense-reimbursement-sop.md`。SOP 按 Markdown 标题切片，不做向量化存储，不做 embedding 相似度计算；请求到达时根据划词、字段名、表单名和流程节点构造查询词，使用 BM25 风格分数召回 SOP chunk，再叠加字段标题、节点别名等少量业务权重。
2. RAGFlow 可选检索：只有显式配置 `RAGFLOW_ENABLED=true`，并配置 `RAGFLOW_BASE_URL`、`RAGFLOW_API_KEY`、`RAGFLOW_DATASET_IDS` 后，才调用 `POST /api/v1/retrieval` 获取 SOP chunk。当前默认使用本地 N:N SOP 映射，RAGFlow 仅作为外部检索扩展保留。

本地检索的设计取舍：

1. SOP 规模小，BM25 风格词项匹配足以覆盖字段解释、审批节点和异常场景。
2. 不引入向量库、embedding 模型和异步索引流程，降低本地演示和实习项目汇报成本。
3. 每次请求只检索当前 `formId` 对应的 SOP，避免合同字段召回费用报销 SOP，或费用报销字段召回合同管理 SOP。
4. 检索结果仍保留 `sourceChunks`，前端可以展示文档名、章节标题、chunk id 和片段内容。
5. 当最佳 chunk 与当前划词或字段缺少直接证据时，不把弱相关片段伪装成 SOP 依据；如果 LLM 可用，则进入 direct LLM 分支，由 LLM 基于通用业务经验回答，并明确标注“未在 SOP 中检索到明确依据”。如果 LLM 不可用，才返回“暂无明确规定”兜底。

RAGFlow 请求与响应约定：

1. 默认不发送 RAGFlow 请求；`RAGFLOW_ENABLED=true` 时才进入该分支。
2. 请求使用 JSON body，必填 `question` 和非空 `dataset_ids`；`document_ids` 只有在配置 `RAGFLOW_DOCUMENT_IDS` 时才发送，避免空列表在不同版本实现中产生差异。
3. 可调检索参数来自环境变量：`RAGFLOW_PAGE_SIZE`、`RAGFLOW_TOP_K`、`RAGFLOW_SIMILARITY_THRESHOLD`、`RAGFLOW_VECTOR_SIMILARITY_WEIGHT`、`RAGFLOW_KEYWORD`、`RAGFLOW_TIMEOUT_SECONDS`。
4. 成功响应按 `data.chunks` 解析，兼容 RAGFlow 映射后的 `id`、`content`、`document_id`、`document_keyword`、`dataset_id`、`similarity`，以及内部字段 `chunk_id`、`content_with_weight`、`doc_id`、`docnm_kwd`、`kb_id`、`score`。
5. `sourceChunks` 中保留 chunk id、文档名、document id、dataset id、相似度和片段内容，供前端展示来源引用。
6. RAGFlow HTTP 错误、非 0 `code`、非法 JSON 或不可用服务都会被视为检索失败，由 `AssistService` 自动回退到本地 SOP 检索。

本地 Docker RAGFlow 入口通常为 `http://127.0.0.1:8080`。部分 RAGFlow/Infinity 版本在设置非 0 `similarity_threshold` 时可能返回 `SIMILARITY()` 相关异常，因此可选 RAGFlow 配置建议使用 `RAGFLOW_SIMILARITY_THRESHOLD=0.0`；客户端也会在遇到该异常时自动以 `0.0` 重试。

RAGFlow 返回的 chunk 可能跨越多个 Markdown 小节。无 LLM 模式下，后端会先根据当前划词和字段名做轻量重排，再把 source chunk 聚焦到最相关的小节或条目，避免把相邻字段的“填写逻辑”误作为当前字段答案。

查询不再只使用用户划选文本，而是包装为更完整的业务语义：

```text
我目前在填写简道云平台的「合同管理流程表」表单。
当前流程节点是「财务审核」，当前关注字段是「付款方式」。
我划选了「付款方式」，但不太了解它在当前字段中的填写含义、填写规则、限制条件和注意事项。
当前表单中已填写或可见的其他字段内容包括：合同金额=280000；付款计划=...
请结合业务 SOP，解释该划词内容在当前表单场景下应该如何理解和填写。
```

## 5. LLM 生成策略

检索到 SOP 片段后，后端会构造 system prompt，要求 LLM：

1. 只能基于提供的 SOP 片段回答。
2. 不得编造未被片段支持的业务规则。
3. 以严格 JSON 返回 `fillLogic`、`warnings`、`confidence`。
4. 无证据时返回“暂无明确规定，建议按常规业务逻辑填写或咨询流程负责人”。

未配置 LLM 时，后端使用规则模板从检索片段中抽取“填写逻辑”和“注意事项”，保持 demo 可运行。

当本地 RAG 未召回到可信 SOP 片段但 LLM 已配置时，后端会使用 direct LLM prompt 生成通用建议。该模式返回 `generationProvider=llm_direct`，`sourceChunks=[]`，并在 `warnings` 中说明未检索到 SOP 明确依据，避免用户误以为该建议来自 SOP。

## 6. 测试与评估

测试集位于 `backend/data/test_cases.json`。

重点评估：

1. 是否召回正确 SOP 章节。
2. 是否包含填写逻辑。
3. 是否包含注意事项。
4. 是否带来源引用。
5. 无答案场景是否拒绝编造。
