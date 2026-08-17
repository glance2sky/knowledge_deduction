# Project Agent Guidance

本项目是“AI 知识推演-流程表单填写帮助 demo”。目标是在简道云流程表单填报场景中，验证用户划选表单字段或说明文字后，AI 是否能基于业务 SOP 提供可追溯的填写帮助。

## 协作方式

复杂任务优先使用多 agent 拆分，主 agent 负责需求澄清、任务拆解、冲突协调、结果集成和最终联调。

可用项目级 agent：

- `requirement_analyst`：需求拆解、用户故事、里程碑、验收标准和范围控制。
- `frontend_worker`：前端表单 demo、划词交互、提示卡片和接口调用。
- `backend_worker`：API 服务、请求响应 schema、服务启动和前后端接口联调。
- `sop_writer`：根据流程表单 demo 编写对应业务 SOP、字段填写规范和规则来源语料。
- `rag_specialist`：SOP 文档切片、检索策略、prompt 设计、来源引用和无答案兜底。
- `test_evaluator`：测试集、验收标准、召回率、延迟和端到端体验验证。
- `docs_writer`：技术方案、README、项目汇报和演示说明。

## 目录边界

- `frontend_worker` 主要修改 `frontend/`。
- `backend_worker` 主要修改 `backend/app/`，但不直接实现 `backend/app/rag/`。
- `sop_writer` 主要修改 `backend/data/sop/`、`backend/data/` 中的 SOP 语料和 `docs/sop_design.md`。
- `rag_specialist` 主要修改 `backend/app/rag/` 和 RAG 相关设计文档，消费 `sop_writer` 产出的 SOP，不负责凭空编写业务规则。
- `test_evaluator` 主要修改 `tests/`、`backend/data/test_cases.json` 和 `docs/evaluation_report.md`。
- `requirement_analyst` 主要修改 `docs/requirements.md`、`docs/roadmap.md`。
- `docs_writer` 主要修改 `docs/` 和 `README.md`。

多个 agent 不应同时修改同一批文件。遇到跨目录接口变更时，先在最终回复中说明建议，由主 agent 统一协调。

## MVP 范围

优先完成一个闭环：

1. 一个复杂度适中的流程表单 demo。
2. 一份对应业务 SOP。
3. 用户划选字段名、分割线文字或富文本描述后弹出 AI 帮助卡片。
4. 后端接收划词文本和表单上下文。
5. RAG 模块检索 SOP 片段并生成结构化填写建议。
6. 返回内容包含填写逻辑、填报注意事项和来源出处。
7. 当 SOP 中没有明确规定时，系统返回兜底说明，不强行编造。

加分项如多流程表、多 SOP、跨表单业务联动，只有在 MVP 闭环稳定后再推进。

## 工程约定

- 优先保持实现简单可演示，避免为了架构完整性牺牲交付速度。
- MVP 必须保持“1 流程表 : 1 SOP”的对应关系：前端表单字段确定后，由 `sop_writer` 编写同场景 SOP，再交给 `rag_specialist` 做切片和检索。
- 前后端接口字段必须清晰稳定，并在文档中说明。
- AI 输出应优先采用结构化 JSON，方便前端渲染和测试评估。
- RAG 回答必须保留来源信息，来源至少包含文档名、章节或 chunk id。
- 不确定的业务规则不能编造，应返回“暂无明确规定”的兜底表达。
- 文档和代码应围绕实习项目汇报可解释、可演示、可验证来组织。
