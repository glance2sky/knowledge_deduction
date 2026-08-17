# SOP Data

本目录用于存放 MVP 场景中的业务 SOP 文档。

当前项目优先遵循“1 流程表 : 1 SOP”的关系：

1. `frontend_worker` 先确定流程表单 demo 的字段、流程节点和交互内容。
2. `sop_writer` 根据该表单编写对应业务 SOP。
3. `rag_specialist` 基于 SOP 做切片、检索、来源引用和无答案兜底。

SOP 文档应尽量使用 Markdown，章节结构要稳定，方便后续生成 chunk id 和来源引用。
