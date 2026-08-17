# 项目部署与浏览器插件安装指南

## 1. 适用场景

本文面向拿到项目压缩包后首次部署的使用者，说明如何：

1. 准备运行环境；
2. 配置 LLM；
3. 启动后端；
4. 启动前端；
5. 在 Edge 或 Chrome 中安装浏览器插件；
6. 验证整个链路；
7. 排查常见问题。

当前项目是本地 Demo，插件、前端和后端默认运行在同一台 Windows 电脑上。

## 2. 解压项目

将项目压缩包解压到一个不包含中文空格的目录，例如：

```text
D:\projects\knowledge_deduction
```

解压后，项目根目录应至少包含：

```text
knowledge_deduction/
├── backend/
├── browser-extension/
├── frontend/
├── docs/
├── README.md
└── AGENTS.md
```

后续命令中的项目路径以：

```text
D:\projects\knowledge_deduction
```

为例。实际使用时请替换为自己的解压路径。

## 3. 运行环境

### 3.1 Python

建议安装 Python 3.10 或更高版本。

检查：

```powershell
python --version
```

### 3.2 Node.js

建议安装 Node.js 18 或更高版本，用于启动 React/Vite 前端。

检查：

```powershell
node --version
npm --version
```

### 3.3 浏览器

支持：

- Microsoft Edge；
- Google Chrome。

插件使用 Manifest V3，并通过“加载解压缩的扩展”方式安装。当前项目不是浏览器商店发布版本。

## 4. 配置 LLM

### 4.1 创建环境文件

在后端目录创建：

```text
D:\projects\knowledge_deduction\backend\.env
```

内容示例：

```env
LLM_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
LLM_API_KEY=<YOUR_LLM_API_KEY>
LLM_MODEL=qwen-plus
```

将 `<YOUR_LLM_API_KEY>` 替换为实际 API Key。

不要把真实 API Key 写入项目文档、提交到代码仓库或发送给其他无关人员。

### 4.2 不配置 LLM 是否可以运行

可以运行。

不配置 LLM 时：

- 本地 SOP 检索仍然可用；
- 后端会使用规则抽取生成填写逻辑和注意事项；
- 无法命中 SOP 时只能返回“暂无明确规定”等兜底内容；
- 不会执行 LLM 直接解释。

如果需要完整体验，建议配置 LLM。

## 5. 安装后端依赖

打开 PowerShell：

```powershell
cd D:\projects\knowledge_deduction\backend
python -m pip install -r requirements.txt
```

如果电脑上有多个 Python 版本，建议确认安装依赖和启动服务使用的是同一个 Python。

## 6. 启动后端

在 PowerShell 中执行：

```powershell
cd D:\projects\knowledge_deduction\backend
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

启动成功后，后端地址为：

```text
http://127.0.0.1:8000
```

不要关闭当前 PowerShell 窗口，否则后端会停止。

### 6.1 检查后端健康状态

打开另一个 PowerShell 窗口：

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
```

正常情况下应看到：

- `status` 为 `ok`；
- `forms` 中包含已加载的表单和 SOP；
- 配置了 LLM 时，`llmEnabled` 为 `true`；
- 默认本地 RAG 下，`ragflowEnabled` 为 `false`。

## 7. 安装前端依赖

打开新的 PowerShell：

```powershell
cd D:\projects\knowledge_deduction\frontend
npm install
```

## 8. 启动前端

执行：

```powershell
cd D:\projects\knowledge_deduction\frontend
npm run dev -- --host 127.0.0.1 --port 5173
```

启动成功后，前端地址为：

```text
http://127.0.0.1:5173
```

打开该地址可以体验本地 Web Demo。

前端服务还有一个作用：浏览器插件点击“来源出处”后，会打开本地前端的 SOP 原文页面。因此，即使用户主要使用真实简道云插件，也建议同时启动前端。

## 9. 在 Edge 中安装插件

### 9.1 打开扩展管理页

在 Edge 地址栏输入：

```text
edge://extensions/
```

### 9.2 开启开发人员模式

打开扩展管理页右上角的：

```text
开发人员模式
```

### 9.3 加载插件目录

点击：

```text
加载解压缩的扩展
```

选择项目中的目录：

```text
D:\projects\knowledge_deduction\browser-extension
```

注意：选择的是 `browser-extension` 文件夹本身，不是其中的 `content.js` 或 `manifest.json` 文件。

### 9.4 刷新简道云页面

插件加载成功后：

1. 打开或刷新简道云页面；
2. 进入一个表单填写页面；
3. 在字段名、说明文字或子表单字段上划词；
4. 点击选区附近的 `AI` 按钮。

插件当前默认注入以下域名：

```text
https://jiandaoyun.com/*
https://*.jiandaoyun.com/*
https://jiandaoyun.com.cn/*
https://*.jiandaoyun.com.cn/*
https://jdy-jiandaoyun.hl.cn/*
https://*.jdy-jiandaoyun.hl.cn/*
```

如果使用其他简道云私有部署域名，需要同时修改：

- `browser-extension/manifest.json` 中的 `content_scripts.matches`；
- `browser-extension/content.js` 中的域名白名单。

## 10. 在 Chrome 中安装插件

### 10.1 打开扩展管理页

在 Chrome 地址栏输入：

```text
chrome://extensions/
```

### 10.2 开启开发者模式

打开页面右上角的：

```text
开发者模式
```

### 10.3 加载解压缩的扩展程序

点击：

```text
加载已解压的扩展程序
```

选择：

```text
D:\projects\knowledge_deduction\browser-extension
```

然后刷新简道云页面即可。

## 11. 推荐启动顺序

建议按照以下顺序启动：

```text
1. 启动后端
2. 检查 /health
3. 启动前端
4. 在浏览器扩展管理页加载或重新加载插件
5. 刷新简道云页面
6. 进入表单并划词测试
```

完整服务地址：

```text
后端 API：  http://127.0.0.1:8000
前端页面： http://127.0.0.1:5173
健康检查： http://127.0.0.1:8000/health
SOP 接口： http://127.0.0.1:8000/api/sop?formId=<formId>
```

## 12. 验证整个链路

### 12.1 验证 Web Demo

打开：

```text
http://127.0.0.1:5173
```

然后：

1. 选择一个表单；
2. 选择流程节点；
3. 在字段名或说明文字上划词；
4. 点击 AI 按钮；
5. 检查填写逻辑、注意事项和来源出处；
6. 点击来源出处，确认能打开 SOP 原文并定位 chunk。

### 12.2 验证真实简道云插件

进入简道云销售管理表单，例如：

- 报价单；
- 销售订单；
- 销售出库；
- 销售退货；
- 销售换货。

划词后重点检查：

- AI 按钮是否出现在选区附近；
- 智能提示框是否出现；
- 当前字段名称是否识别正确；
- 是否命中对应表单 SOP；
- 表单联动区域是否出现；
- 来源出处是否可以跳转；
- 页面滚动时卡片是否跟随选区；
- 复制粘贴是否不会频繁触发卡片。

### 12.3 查看请求日志

后端会记录每次 `/api/assist` 请求：

Web Demo 和插件默认优先调用 `/api/assist/stream`。该接口是 POST SSE 接口，客户端使用 `fetch` 读取响应流；流式接口不可用时会自动回退到 `/api/assist`。

```text
D:\projects\knowledge_deduction\backend\assist_requests.jsonl
```

每行是一条 JSON，包含：

- 时间；
- `formId`；
- `formName`；
- `fieldName`；
- `selectedText`；
- `workflowNode`；
- `contextKind`；
- `contextConfidence`；
- `formData`。

查看最近请求：

```powershell
Get-Content D:\projects\knowledge_deduction\backend\assist_requests.jsonl -Tail 5
```

## 13. 更新代码或插件后的操作

如果只修改了后端 Python 代码：

1. 停止后端；
2. 重新启动后端；
3. 刷新浏览器页面。

如果修改了 `browser-extension` 中的文件：

1. 打开 `edge://extensions/` 或 `chrome://extensions/`；
2. 点击插件卡片上的“重新加载”；
3. 刷新简道云页面。

如果修改了前端代码：

- Vite 开发模式通常会自动更新；
- 如果页面状态异常，可以手动刷新 `http://127.0.0.1:5173`。

## 14. 常见问题

### 14.1 AI 按钮不出现

检查：

1. 是否加载了正确的 `browser-extension` 目录；
2. 是否打开了开发人员模式；
3. 插件是否匹配当前简道云域名；
4. 是否重新加载插件并刷新了页面；
5. 选区是否位于页面可识别的文本区域；
6. 是否正在进行复制、剪切或粘贴动作。

### 14.2 卡片提示后端无法连接

检查：

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
```

如果失败，说明后端没有正常启动，或端口不是 `8000`。

### 14.3 来源出处无法打开

来源出处默认打开：

```text
http://127.0.0.1:5173/#/sop?formId=...&chunk=...
```

因此需要：

1. 启动前端；
2. 确认 `http://127.0.0.1:5173` 可以访问；
3. 确认插件中的前端地址仍然是默认地址。

### 14.4 没有 LLM 生成内容

检查 `backend/.env`：

```env
LLM_BASE_URL=...
LLM_API_KEY=...
LLM_MODEL=...
```

然后重启后端，并检查：

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
```

确认 `llmEnabled` 为 `true`。

### 14.5 划词内容被识别为网页文本

插件对真实简道云页面使用启发式上下文识别。复杂弹窗、子表单或特殊布局可能导致字段识别不准确。

可以查看：

```text
backend/assist_requests.jsonl
```

重点检查：

- `contextKind`；
- `contextConfidence`；
- `formId`；
- `fieldName`；
- `formData`。

### 14.6 端口被占用

检查端口：

```powershell
Get-NetTCPConnection -LocalPort 8000 -State Listen
Get-NetTCPConnection -LocalPort 5173 -State Listen
```

可以停止占用端口的进程，或改用其他端口。但如果修改端口，需要同步修改插件代码中的默认后端地址或前端地址。

## 15. 打包给其他人的建议

发送项目压缩包前，建议包含：

```text
backend/
browser-extension/
frontend/
docs/
README.md
AGENTS.md
```

建议不要包含：

```text
backend/.env
backend/assist_requests.jsonl
logs/
frontend/node_modules/
frontend/dist/
```

原因：

- `.env` 可能包含 API Key；
- 日志可能包含真实划词内容和表单上下文；
- `node_modules` 体积较大，可以由接收者重新安装；
- `dist` 不是开发启动所必需的。

交付给其他人时，建议同时提供：

1. 本文档；
2. 一份不包含真实 Key 的 `.env.example`；
3. 可演示的测试账号或脱敏后的截图；
4. 项目适配的简道云域名说明；
5. 当前支持的表单和 `formId` 列表。

## 16. 当前部署边界

当前项目是本地 Demo，不是生产部署包。以下能力尚未包含：

- 浏览器商店签名发布；
- 插件自动更新；
- 后端公网部署；
- 用户登录和权限控制；
- 真实简道云历史记录 API 接入；
- 多用户并发控制；
- 生产级日志、监控和审计；
- 插件 options 配置页面。

因此，其他人可以按照本文在自己的 Windows 电脑上完成本地部署和演示，但正式业务使用前还需要补充安全、权限和运维能力。
