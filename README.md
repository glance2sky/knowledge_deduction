# AI 知识推演 - 流程表单填写帮助 Demo

本项目用于验证“伴随式 AI 帮助”在简道云流程表单填报场景中的可行性。

当前版本采用“N 流程表 : N SOP”的方式，每张表单都有独立 SOP：

1. 前端提供合同管理、费用报销等流程表单 demo，并支持切换当前填写表单。
2. 用户划选字段名、分割线文字或说明文字。
3. 前端把划选文本、`formId` 和表单上下文发送给后端。
4. 后端根据 `formId` 只加载并检索当前表单对应的 SOP。
5. 后端读取当前表单对应的历史填写案例，并将其作为 LLM 的补充上下文。
6. 前端展示填写逻辑、注意事项、历史案例和 SOP 来源。

## 当前目录

```text
.codex/agents/          项目级 subagent 配置
frontend/               Vite + React + TypeScript 前端 demo
backend/app/            FastAPI 后端与本地 RAG 服务
backend/data/sop/       MVP 使用的 SOP 文档
backend/data/form_history/  各简道云表单的模拟历史填写案例
backend/data/           测试集和业务数据
docs/                   需求、SOP 设计和技术文档
```

部署和浏览器插件安装说明见：

- `docs/deployment_guide.md`：从解压项目到启动服务、安装插件和排查问题的完整指南。
- `docs/add_form_sop_guide.md`：新增简道云表单和 SOP 的接入流程。
- `docs/resume_project_summary.md`：面向简历和面试的项目总结。
- `browser-extension/README.md`：浏览器插件专项说明。
- `docs/project_completion.md`：项目完成情况、技术架构和交付结论。

## 多 Agent 协作

本项目通过 `.codex/agents/` 定义研发协作角色：

- `requirement_analyst`：需求拆解和验收标准
- `frontend_worker`：前端表单和划词交互
- `backend_worker`：API 服务和接口联调
- `sop_writer`：根据表单编写 SOP
- `rag_specialist`：SOP 切片、检索和来源引用
- `test_evaluator`：测试集和评估
- `docs_writer`：技术方案和汇报文档

具体协作规则见 `AGENTS.md`。

## MVP 数据

当前示例场景包括“合同管理”和“费用报销”。

- 合同管理 SOP：`backend/data/sop/contract-management-sop.md`
- 费用报销 SOP：`backend/data/sop/expense-reimbursement-sop.md`
- 测试集：`backend/data/test_cases.json`
- 需求说明：`docs/requirements.md`
- SOP 设计：`docs/sop_design.md`

## 本地 RAG 与 LLM 配置

后端默认不依赖 RAGFlow：会根据请求中的 `formId` 选择对应 SOP Markdown 文件，按标题切片，并使用本地 BM25 风格打分检索相关 SOP 片段。未配置 LLM 时，会使用规则模板生成填写建议。

当本地检索没有召回足够可信的 SOP 片段时，后端不会把弱相关内容包装成 SOP 依据。若已配置 LLM，则进入 `llm_direct` 分支，由 LLM 基于通用业务经验生成保守建议，并返回 `sourceChunks=[]` 和明确的“未在 SOP 中检索到明确依据”提示；若未配置 LLM，则返回“暂无明确规定”的兜底说明。

如需把检索片段交给 LLM 生成最终结构化内容，请配置 OpenAI 兼容接口：

可以在 `backend/.env` 中写入以下配置，后端启动时会自动读取：

```env
LLM_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
LLM_API_KEY=<YOUR_LLM_API_KEY>
LLM_MODEL=qwen-plus
```

也可以直接在 PowerShell 当前进程中设置：

```powershell
$env:LLM_BASE_URL="https://dashscope.aliyuncs.com/compatible-mode/v1"
$env:LLM_API_KEY="<YOUR_LLM_API_KEY>"
$env:LLM_MODEL="qwen-plus"
```

RAGFlow 作为可选外部检索能力保留，但默认不启用。如需接入 `D:\data_file\code\fanruan\ragflow` 对应的平台，请先把本项目的合同管理 SOP 上传到 RAGFlow：

```powershell
cd D:\data_file\code\fanruan\knowledge_deduction
$env:RAGFLOW_BASE_URL="http://127.0.0.1:8080"
$env:RAGFLOW_API_KEY="<YOUR_RAGFLOW_API_KEY>"
python backend\scripts\sync_ragflow_sop.py
```

脚本会创建或复用 `knowledge-deduction-contract-sop` 知识库，上传 `backend/data/sop/contract-management-sop.md`，触发解析，并输出后端启动需要的环境变量。

启用 RAGFlow 检索时需要显式设置：

```powershell
$env:RAGFLOW_ENABLED="true"
$env:RAGFLOW_BASE_URL="http://127.0.0.1:8080"
$env:RAGFLOW_API_KEY="<YOUR_RAGFLOW_API_KEY>"
$env:RAGFLOW_DATASET_IDS="<DATASET_ID_1>,<DATASET_ID_2>"
$env:RAGFLOW_PAGE_SIZE="5"
$env:RAGFLOW_TOP_K="20"
$env:RAGFLOW_SIMILARITY_THRESHOLD="0.0"
$env:RAGFLOW_VECTOR_SIMILARITY_WEIGHT="0.3"
$env:RAGFLOW_KEYWORD="true"
```

当前后端链路为：

```text
前端划词和表单上下文
  -> 携带 formId 选择当前表单对应 SOP
  -> 构造完整语义 query
  -> 本地 SOP BM25 检索（可选 RAGFlow）
  -> 读取当前 formId 对应的历史填写案例
  -> 无可信 SOP 命中时进入 LLM 直答兜底
  -> system prompt 约束 LLM 返回 JSON
  -> 前端展示填写逻辑、注意事项、历史案例、来源和置信度
```

## 启动方式

### 后端

```powershell
cd D:\data_file\code\fanruan\knowledge_deduction\backend
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

后端地址：

```text
http://127.0.0.1:8000
```

### 前端

```powershell
cd D:\data_file\code\fanruan\knowledge_deduction\frontend
npm install
npm run dev -- --host 127.0.0.1 --port 5173
```

前端地址：

```text
http://127.0.0.1:5173
```

## 动态添加表单和 SOP

后端提供以下接口，可以主动注册新的简道云表单和对应 SOP：

```http
POST /api/forms/sops
GET /api/forms/sops
```

新增表单默认不触发表单联动。详细请求格式、PowerShell 示例和验证步骤见：

```text
docs/add_form_sop_guide.md
```

## 验证

```powershell
cd D:\data_file\code\fanruan\knowledge_deduction
python backend\scripts\validate_cases.py
python -m compileall backend\app backend\scripts
cd frontend
npm run build
```
