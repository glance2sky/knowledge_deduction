# 合同管理流程表前端

这是“AI 知识推演-流程表单填写帮助 demo”的 MVP 前端。当前实现采用 Vite + React + TypeScript，仅负责合同管理流程表单、划词交互和 AI 帮助卡片渲染。

## 启动

```bash
npm install
npm run dev
```

默认访问地址：

```text
http://localhost:5173
```

## 构建验证

```bash
npm run build
```

## 后端接口

划选表单字段名、分割线标题或说明文字后，前端会请求：

```http
POST http://localhost:8000/api/assist
Content-Type: application/json
```

请求体：

```json
{
  "selectedText": "付款方式",
  "fieldName": "付款方式",
  "formName": "合同管理流程表",
  "workflowNode": "合同发起",
  "formData": {
    "合同金额": "280000",
    "付款方式": "分期付款",
    "付款计划": "首付款 40%，尾款 60%"
  }
}
```

期望响应：

```json
{
  "fillLogic": "根据合同付款条款选择一次性付款、分期付款、预付款或验收后付款。",
  "warnings": ["选择分期付款时，需要同步填写付款节点、比例和触发条件。"],
  "sourceChunks": [
    {
      "document": "contract-management-sop.md",
      "section": "付款方式",
      "content": "付款方式需与合同正文付款条款保持一致。"
    }
  ],
  "confidence": 0.86,
  "query": "我目前在填写简道云平台的「合同管理流程表」表单...",
  "retrievalProvider": "ragflow"
}
```

`fillLogic` 和 `warnings` 兼容字符串或字符串数组。`sourceChunks` 兼容 `document/docName`、`section/title`、`content/text` 字段。

前端优先请求 `POST http://localhost:8000/api/assist/stream`。这是 POST SSE 接口，前端通过 `fetch` 读取事件流：`status/context` 用于更新过程状态，`preview` 用于逐步展示填写建议和注意事项，`done` 携带完整结构化响应。流式接口失败时自动回退到 `/api/assist`。
