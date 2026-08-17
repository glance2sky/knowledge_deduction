# SOP 编写与切片规范

## 1. 目标

本项目中的 SOP 不是普通说明文，而是 RAG 的唯一业务知识源。

SOP 需要满足：

1. 结构稳定。
2. 可切片。
3. 可检索。
4. 可引用。
5. 可覆盖表单字段的常见填写问题。

## 2. 编写原则

1. 一张流程表对应一份 SOP。
2. SOP 内容必须和表单字段强绑定。
3. 每个关键字段都要有明确规则。
4. 每条规则尽量包含条件、约束、示例或例外。
5. 不要只写“建议填写”“按实际情况填写”这类空话。

## 3. 推荐章节结构

1. 业务背景
2. 适用范围
3. 流程节点说明
4. 字段填写规范
5. 审批规则
6. 异常场景处理
7. 术语说明

## 3.1 表单联动规则块

当 SOP 需要表达表单联动时，统一在 `## 5. 表单联动规则` 章节下使用独立的 `yaml` fenced code block。每个 YAML block 表达一条一跳联动关系，具体字段见本文末尾“SOP 内嵌表单联动规则格式”。解析要求：

1. 每个关系只表达一跳联动，不写递归、多跳或推导链。
2. 每条关系必须包含：`relationId`、`currentFormId`、`currentFormName`、`triggerFields`、`linkedFormId`、`linkedFormName`、`linkedSop`、`relationType`、`description`、`currentFormFields`、`linkedFormFields`、`queryHints`。
3. `triggerFields` 使用字符串数组，字段名尽量保持与表单页面一致。
4. `linkedFormFields` 是目标联动 SOP 强相关检索的优先字段，尽量填写目标表单真实字段名。
5. `queryHints` 是目标 SOP 检索的补充短语，用于表达联动条件、数量约束和异常边界。
6. 同一 SOP 可包含多个关系，但后端只解析当前表单到目标表单的一跳联动。

## 4. 切片规范

1. 按章节切，不按固定字数硬切。
2. 单个 chunk 优先保持一个完整业务语义。
3. 字段规则和其例外场景尽量放在同一 chunk。
4. chunk 中保留章节标题，方便来源展示。
5. 每个 chunk 都要能被用户看懂，不依赖前后文猜测。

## 5. 来源引用要求

RAG 返回内容时，来源至少要包含：

- 文档名
- 章节标题
- chunk id 或段落位置

## 6. 无答案规则

如果 SOP 中找不到明确规定：

1. 不要补编业务规则。
2. 返回“暂无明确规定，建议按常规业务逻辑填写”。
3. 如有必要，提示咨询流程负责人或业务 owner。

## 7. 与 agent 的分工

- `sop_writer` 负责写 SOP。
- `rag_specialist` 负责切片、检索、引用和回答组织。
- `test_evaluator` 负责验证 SOP 是否足够支撑测试集。

## SOP 内嵌表单联动规则格式

后端会解析 SOP 中 `## 5. 表单联动规则` 下的 YAML 代码块，只做当前表单到目标表单的一跳联动，不递归解析目标表单的联动规则。旧的固定注释 JSON 块仅作为兼容格式保留，新 SOP 统一使用 YAML。

````markdown
## 5. 表单联动规则

```yaml
relationId: sales-order_to_sales-outbound
currentFormId: "6419d478b9b91b00091e4d73"
currentFormName: 销售订单
triggerFields:
  - 销售订单编号
  - 销售产品明细
  - 销售数量
linkedFormId: "641a9e888e9ebe00082c3b0d"
linkedFormName: 销售出库
linkedSop: backend/data/sop/jiandaoyun-sales-outbound-sop.md
relationType: downstream_reference
description: 销售订单是销售出库的直接源数据，出库数量不得超过销售数量、待出库数量和当前可用库存数量。
currentFormFields:
  - 销售订单编号
  - 销售产品明细
  - 销售数量
linkedFormFields:
  - 选择销售订单
  - 销售订单编号
  - 出库产品明细
  - 本次出库数量
  - 出库数量校验
queryHints:
  - 销售订单生成销售出库
  - 出库数量不得超过销售数量
  - 待出库数量校验
```
````

字段约定：

- `relationId`：联动关系唯一标识。
- `currentFormId` / `currentFormName`：当前 SOP 对应表单。
- `linkedFormId` / `linkedFormName` / `linkedSop`：目标联动表单及其 SOP。
- `relationType`：联动类型，例如 `upstream_reference` 或 `downstream_reference`。
- `description`：触发该联动的业务原因。
- `triggerFields`：当前划词字段或划词文本命中其中任一字段时触发。
- `currentFormFields`：当前表单中参与联动判断的字段。
- `linkedFormFields`：联动表单 SOP 检索优先使用的目标字段。
- `queryHints`：联动 SOP 检索补充短语，适合放数量约束、来源追溯、异常边界。
