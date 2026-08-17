# AI 划词解释助手浏览器插件

这是一个 Edge/Chrome Manifest V3 本地插件，用于把当前项目的 SOP 填写帮助能力接入简道云表单平台。

## 功能

1. 在简道云相关页面中划选字段名、说明文字或普通文本。
2. 选区旁出现 `AI` 小按钮。
3. 点击按钮后，插件优先请求当前项目后端 `POST /api/assist/stream`，逐步展示查询、检索以及不暴露 JSON 字段名的自然语言生成预览。
4. 流式接口失败时自动回退到 `POST /api/assist`。
5. 弹出解释卡片，展示填写逻辑、注意事项、历史填写案例、来源出处、表单联动和置信度。

当前已有 SOP 的简道云表单在 `backend/data/form_history/` 中配有本地模拟历史提交案例。插件请求会携带真实表单 `formId`，后端只读取当前表单对应的案例，并通过 `historicalFormRecords` 返回；卡片会单独展示这些记录，并标注其仅供参考。

## 启动后端

如果希望“未命中 SOP 的划词”继续交给 LLM 根据划词内容和上下文解释，需要先创建：

```text
D:\data_file\code\fanruan\knowledge_deduction\backend\.env
```

内容示例：

```env
LLM_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
LLM_API_KEY=<YOUR_LLM_API_KEY>
LLM_MODEL=qwen-plus
```

后端现在会自动读取 `backend/.env`，也可以继续使用 PowerShell 环境变量。

```powershell
cd D:\data_file\code\fanruan\knowledge_deduction\backend
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

启动后可以检查：

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
```

其中 `llmEnabled` 应为 `true`。当 SOP 未命中且 LLM 可用时，卡片里的“生成方式”会显示 `LLM 直接生成`。

后端还会把每次 `/api/assist` 和 `/api/assist/stream` 的入参写入：

```text
D:\data_file\code\fanruan\knowledge_deduction\backend\assist_requests.jsonl
```

每行是一条 JSON，方便后续按时间、表单、字段和划词内容排查问题。

## 在 Edge 中加载插件

1. 打开 Edge。
2. 地址栏输入 `edge://extensions/`。
3. 打开左侧或页面上的“开发人员模式”。
4. 点击“加载解压缩的扩展”。
5. 选择目录：

```text
D:\data_file\code\fanruan\knowledge_deduction\browser-extension
```

6. 打开简道云表单平台页面，划选文本，点击选区旁的 `AI` 按钮。

当前插件默认只会注入以下页面：

```text
https://jiandaoyun.com/*
https://*.jiandaoyun.com/*
https://jiandaoyun.com.cn/*
https://*.jiandaoyun.com.cn/*
https://jdy-jiandaoyun.hl.cn/*
https://*.jdy-jiandaoyun.hl.cn/*
```

如果后续使用其他私有部署域名，需要在 `manifest.json` 的 `content_scripts.matches` 中补充对应域名，并在 `content.js` 的白名单里同步补充。

## 在 Chrome 中加载插件

1. 打开 `chrome://extensions/`。
2. 打开“开发者模式”。
3. 点击“加载已解压的扩展程序”。
4. 选择本目录。

## 当前上下文推断策略

真实简道云页面没有固定字段结构，所以插件会尽量从选区附近推断：

1. 平台上下文：从 URL hash 中解析 `appId` 和 `formId`，例如 `/dashboard#/app/{appId}/form/{formId}`。
2. 表单名：优先读取填写弹层 `.fx-form-data-dialog .header-title`，其次读取左侧当前表单链接和页面标题。
3. 普通字段：优先识别 `.fx-field` 容器，字段名读取 `.field-name`，字段内容读取 `.field-component`。
4. 子表单字段：识别 `.fx-subform`、`.subform-cell` 和 `.subform-title`，优先使用 `title` 属性作为干净字段名。
5. 表单数据：优先收集简道云字段组件中的可见值，再补充 `input/textarea/select` 的当前值。
6. 兜底策略：如果真实简道云 `formId` 没有配置本地 SOP，后端不会误用 demo SOP，而是进入 LLM 直接解释并标明未检索到 SOP 依据。

## 已知限制

1. 插件还没有 options 页面，后端地址默认是 `http://127.0.0.1:8000`。
2. 对真实简道云页面的字段识别是启发式推断，需要后续结合实际 DOM 再优化。
3. 来源出处可以打开本地前端 SOP 原文页，默认依赖 `http://127.0.0.1:5173` 已启动。
4. 后端若未配置 LLM，未命中 SOP 时只能返回兜底话术；配置 LLM 后会进入 `llm_direct` 分支。
