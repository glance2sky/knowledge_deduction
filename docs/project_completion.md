# AI 知识推演-流程表单填写帮助 Demo

## 项目完成文档
 
**项目状态**：Demo 闭环已完成，可进行本地 Web 演示和真实简道云浏览器插件演示  

## 1. 项目概述

本项目面向简道云流程表单填报场景，验证“伴随式 AI 填写帮助”的可行性。

用户在填写表单时，可以直接划选字段名、分割线标题、说明文字或普通页面文本。系统会获取划选内容所在的表单上下文，将划词内容包装为完整语义查询，检索当前表单对应的 SOP，并通过规则模板或大语言模型生成填写帮助。最终结果以智能卡片形式展示，包含：

- 字段填写逻辑；
- 填报注意事项；
- 当前表单或联动表单的 SOP 来源；
- 表单联动规则；
- 关联表单历史记录摘要；
- 置信度和生成方式。

项目最终形成了两种可演示形态：

1. 本地 Web Demo：用于展示完整的表单填写、划词、检索、生成和来源追溯链路。
2. Edge/Chrome 浏览器插件：用于将能力接入真实简道云页面，在实际表单中进行划词帮助。

## 2. 项目背景与目标

简道云表单通常承载复杂的业务流程，字段背后往往对应业务制度、填报规范、审批要求和异常处理规则。用户在填写表单时，需要在表单页面和业务文档之间反复切换，理解成本较高。

本项目希望验证以下产品设想：

> 用户不离开表单页面，只需要划选当前不理解的字段或说明文字，即可获得与当前表单、字段和流程节点相关的填写帮助，并且能够追溯到具体 SOP 原文。

项目核心目标包括：

1. 构建一个可交互的流程表单填写帮助 Demo。
2. 建立“划词内容 + 表单上下文 + SOP 检索 + LLM 生成”的完整技术链路。
3. 验证一张表单对应一份 SOP 向多表单、多 SOP 的扩展方式。
4. 探索表单联动规则如何沉淀到 SOP，并参与智能回答。
5. 验证浏览器插件在真实简道云页面中的接入可行性。
6. 确保生成结果可以追溯到 SOP 原文，无法确认时不强行编造业务规则。

## 3. 项目完成情况

| 能力 | 完成情况 | 说明 |
| --- | --- | --- |
| 本地流程表单 Web Demo | 已完成 | 支持表单展示、字段填写、流程节点切换和划词帮助 |
| 多表单、多 SOP 映射 | 已完成 | 当前支持合同管理、费用报销及真实简道云销售管理表单 |
| 划词交互 | 已完成 | 选区旁显示 AI 按钮，点击后展示智能帮助卡片 |
| 表单上下文采集 | 已完成 | 支持表单名、字段名、流程节点、表单数据等上下文 |
| 本地 RAG 检索 | 已完成 | 基于 Markdown SOP 切片和 BM25 风格打分 |
| LLM 结构化生成 | 已完成 | 支持 OpenAI 兼容接口，默认可接入阿里百炼 |
| 无 SOP 依据兜底 | 已完成 | 明确标识 LLM 直答或返回暂无明确规定 |
| SOP 来源追溯 | 已完成 | 来源携带文档、章节、chunk id 和 formId |
| SOP 原文跳转 | 已完成 | 点击来源后跳转到本地 SOP 页面并定位 chunk |
| 一跳表单联动 | 已完成 | 从当前 SOP 解析联动规则并检索目标 SOP 强相关片段 |
| 关联历史提交记录 | Demo 已完成 | 当前使用本地 JSON 模拟记录，尚未接入真实简道云查询接口 |
| 浏览器插件 | 已完成 | 支持 Edge/Chrome Manifest V3，并限制注入简道云域名 |
| 复制粘贴拦截 | 已完成 | 降低复制、剪切、粘贴动作触发智能卡片的干扰 |
| 真实简道云销售表单适配 | 已完成基础适配 | 已建立 5 张销售管理表单的 formId、SOP 和联动关系 |
| RAGFlow 外部检索 | 可选能力 | 已保留接入代码，默认不启用，默认链路使用本地 RAG |

整体判断：项目已经完成预期 Demo 的主要功能闭环，具备项目汇报、方案验证和真实页面演示条件。真实业务生产化仍需要补充权限、数据接口、稳定性和运维能力。

## 4. 交付形态

### 4.1 本地 Web Demo

本地 Web Demo 使用 React、TypeScript 和 Vite 构建，提供：

- 合同管理流程表；
- 费用报销流程表；
- 多张表单之间的切换；
- 流程节点切换；
- 表单字段和表单数据展示；
- 划词后弹出 AI 填写帮助；
- 智能提示卡片关闭、重试和定位；
- SOP 来源查看与原文定位。

### 4.2 简道云浏览器插件

浏览器插件基于 Manifest V3 实现，支持 Edge 和 Chrome。插件只注入简道云相关域名，避免对普通网页造成干扰。

插件工作方式：

1. 用户在简道云表单中划选文本。
2. 插件判断选区是否位于表单字段、子表单或说明区域。
3. 插件从当前 URL、页面标题、表单容器和附近 DOM 推断上下文。
4. 选区附近显示 AI 按钮。
5. 用户点击按钮后，插件请求本地后端 `/api/assist`。
6. 后端检索 SOP 并调用 LLM 生成结构化建议。
7. 插件展示填写逻辑、注意事项、来源、联动信息和置信度。

## 5. 系统总体架构

```text
真实简道云页面 / 本地 Web Demo
              |
              v
      划词交互与上下文采集
              |
              v
       POST /api/assist
              |
              v
        语义 Query 构造
              |
              v
   根据 formId 选择当前表单 SOP
              |
              v
      本地 SOP BM25 风格检索
       |                  |
       | 无可信召回          | 可信召回
       v                  v
  LLM 直接解释        SOP 片段 + 联动上下文
       |                  |
       +---------> LLM 结构化生成
                          |
                          v
                 AssistResponse JSON
                          |
                          v
         智能卡片 / SOP 原文来源页面
```

后端默认使用本地轻量 RAG。RAGFlow 作为可选外部检索能力保留，只有显式配置 `RAGFLOW_ENABLED=true` 时才会调用。

## 6. 核心业务链路

### 6.1 前端划词

前端监听鼠标选区，在选区形成后获取：

- `selectedText`：用户划选的文本；
- `fieldName`：选区所在字段名或分区标题；
- `formId`：当前表单 ID；
- `formName`：当前表单名称；
- `workflowNode`：当前流程节点；
- `formData`：当前页面已填写或可见的字段数据；
- `contextKind`：表单字段或普通网页文本；
- `contextConfidence`：上下文识别置信度。

系统不会把所有选中文本都强行当成表单字段。对于按钮、菜单、普通说明文字或无法确认字段语义的内容，会标记为 `web-text`，进入普通文本解释分支。

### 6.2 语义 Query 构造

后端不会只使用两个字或一段孤立划词内容进行检索，而是将其包装为完整业务语义。例如：

```text
我目前在填写简道云平台的「销售订单」表单。
当前流程节点是「当前页面」，当前关注字段是「销售数量」。
我划选了「销售数量」，但不太了解它在当前字段中的填写含义、
填写规则、限制条件和注意事项。
请结合业务 SOP，解释该划词内容在当前表单场景下应该如何理解和填写。
```

如果页面中存在已填写数据，系统会将有限长度的字段上下文加入 Query，帮助模型和检索器理解数量、客户、订单、金额等业务关系。

### 6.3 当前表单 SOP 隔离

`formId` 是 SOP 隔离检索的核心字段。后端先根据 `formId` 找到当前表单对应的 SOP，再只在该 SOP 的切片集合中进行检索。

这样可以避免：

- 合同管理字段误召回费用报销规则；
- 费用报销字段误召回合同管理规则；
- 多张真实销售表单拥有相同字段名时发生跨表误召回。

### 6.4 无可信 SOP 依据时的处理

本地检索结果必须满足字段或划词内容的直接证据要求。若没有召回足够可信的片段：

1. 已配置 LLM 时，进入 `llm_direct` 分支。
2. LLM 根据划词内容和页面上下文生成保守的通用解释。
3. 返回内容明确说明“未在 SOP 中检索到明确依据，该建议由 LLM 基于通用经验生成”。
4. `sourceChunks` 为空，避免用户误认为通用回答来自 SOP。
5. 未配置 LLM 时，返回“暂无明确规定，建议按常规业务逻辑填写或咨询流程负责人”。

该策略优先保证业务可信度，避免将弱相关文本包装成正式制度。

## 7. 本地 RAG 实现

### 7.1 SOP 加载和切片

SOP 以 Markdown 文件存储在 `backend/data/sop/`。

加载器按 Markdown 二级、三级和四级标题切片，每个 chunk 保留：

- chunk id；
- 标题；
- 来源文件名；
- 标题层级；
- 原文内容；
- 关键词集合。

当前 chunk id 示例：

```text
jiandaoyun-sales-order-sop.md#chunk-014
```

切片策略优先保证一个字段规则、一个异常处理规则或一个业务章节的完整语义，避免固定字数切割导致规则上下文丢失。

### 7.2 BM25 风格检索

本地检索没有引入向量数据库和 embedding 模型，而是使用轻量 BM25 风格打分，结合以下信息：

- 划选文本；
- 字段名；
- 表单名称；
- 当前流程节点；
- 字段别名；
- 节点别名；
- chunk 标题；
- chunk 内容；
- 业务关键词。

检索过程中还会对字段标题进行额外加权。例如，划选内容与 chunk 标题完全一致时，会显著提高该 chunk 的排序优先级。

该方案适合当前 Demo 的原因：

1. SOP 文档规模较小。
2. 字段名称和业务规则具有较强关键词特征。
3. 不需要额外部署向量数据库。
4. 本地运行、调试和提交成本较低。
5. 检索结果天然保留原文来源，便于追溯。

### 7.3 RAGFlow 可选接入

项目保留 `backend/app/rag/ragflow_client.py` 作为外部检索扩展。启用后，RAGFlow 负责返回候选 chunk，后端仍会进行：

- 返回结果解析；
- 当前表单证据校验；
- 字段相关性重排；
- 不可信结果回退本地检索。

默认情况下不启用 RAGFlow，项目交付版本以本地 SOP RAG 作为主链路。

## 8. LLM 生成策略

### 8.1 结构化输出

后端通过 system prompt 约束 LLM 返回 JSON：

```json
{
  "fillLogic": "填写逻辑说明",
  "warnings": [
    "注意事项 1",
    "注意事项 2"
  ],
  "confidence": 0.85
}
```

后端对模型返回做了容错处理：

- 正常 JSON：按结构化字段返回；
- 非 JSON 文本：保留原始文本，标记 `llm_text`；
- LLM 调用异常：进入规则抽取或兜底分支；
- 无 SOP 依据：标记 `llm_direct`，并补充来源缺失说明。

### 8.2 LLM 输入内容

送入 LLM 的内容包括：

- 语义化 Query；
- 当前表单名称；
- 当前字段；
- 当前流程节点；
- 用户划选内容；
- 当前表单 SOP 检索片段；
- 表单联动规则；
- 联动表单 SOP 强相关片段；
- 关联表单历史记录摘要。

LLM 的回答原则是：

1. 当前表单 SOP 片段是首要依据。
2. 联动规则用于解释当前字段和其他表单的业务关系。
3. 联动 SOP 只提供强相关片段，不整篇送入模型。
4. 不得将没有证据的内容说成正式业务规则。
5. 无法确认时必须给出保守说明。

## 9. SOP 设计与知识组织

每张表单对应一份 SOP。当前 SOP 通常包含：

1. 业务背景；
2. 适用范围；
3. 流程节点说明；
4. 字段填写规范；
5. 表单联动规则；
6. 审批规则；
7. 异常场景处理；
8. 术语说明。

字段规则尽量包含：

- 填写逻辑；
- 数据来源；
- 格式要求；
- 数量或金额限制；
- 审批影响；
- 异常处理；
- 注意事项。

当前真实简道云销售管理场景已经建立以下 SOP：

| 表单 | formId | SOP |
| --- | --- | --- |
| 报价单 | `6419d471ac5fd100089e0324` | `jiandaoyun-sales-quotation-sop.md` |
| 销售订单 | `6419d478b9b91b00091e4d73` | `jiandaoyun-sales-order-sop.md` |
| 销售出库 | `641a9e888e9ebe00082c3b0d` | `jiandaoyun-sales-outbound-sop.md` |
| 销售退货 | `641a9cb96dcaf10008694bc0` | `jiandaoyun-sales-return-sop.md` |
| 销售换货 | `64338089a08d7e00089bfcb8` | `jiandaoyun-sales-exchange-sop.md` |

此外还保留：

- 合同管理 SOP；
- 费用报销 SOP。

## 10. 表单联动实现

### 10.1 设计原则

当前 Demo 采用一跳联动，不做递归联动。

当前表单自身的 SOP 中保存与其他表单的关系、触发字段、关联字段、目标表单和业务约束。用户划词后，后端只检索当前表单 SOP；如果划词命中联动规则，则从目标表单 SOP 中检索少量强相关片段。

这种方式避免了：

- 递归遍历多个 SOP；
- 将整篇关联 SOP 送入 LLM；
- 多表单关系网络导致的检索噪声；
- 联动链路不可解释。

### 10.2 SOP 内嵌规则格式

联动关系保存在当前 SOP 的 `## 5. 表单联动规则` 章节中，以 YAML block 表达：

```yaml
relationId: sales-order_to_sales-outbound
currentFormId: "6419d478b9b91b00091e4d73"
linkedFormId: "641a9e888e9ebe00082c3b0d"
linkedFormName: 销售出库
triggerFields:
  - 销售订单编号
  - 销售数量
linkedFormFields:
  - 选择销售订单
  - 本次出库数量
queryHints:
  - 出库数量不得超过待出库数量
```

后端解析后返回：

- `crossFormRules`：命中的联动规则；
- `relatedFormRecords`：匹配到的关联历史记录；
- `historicalFormRecords`：当前表单匹配到的历史填写案例；
- `sourceChunks`：当前 SOP 和联动 SOP 的强相关来源片段。

### 10.3 历史提交数据

项目已经实现了历史记录增强的数据结构和本地模拟读取逻辑。当前实现分为两类：

- `historicalFormRecords`：当前表单自己的历史填写案例，不要求触发表单联动；
- `relatedFormRecords`：命中一跳表单联动后，从目标关联表单中读取的历史提交记录。

当前表单案例来自 `backend/data/form_history/<formId>.json`，关联表单案例来自 `backend/data/form_instances/<formId>.json`，均属于 Demo 数据。

后端会先按当前 `formId` 隔离数据，再根据当前字段、划选内容和表单已填写值进行轻量匹配。若没有字段级命中，则回退到当前表单最近提交案例，保证宽泛说明文字也能看到可参考的业务样例。

历史案例会作为独立上下文送入 LLM。LLM 可以从案例中总结常见填法或引用具体示例，但 system prompt 明确要求不能把历史案例当成强制制度；卡片中也会将其与 SOP 来源、表单联动记录分开展示。

真实生产版本需要接入简道云表单实例查询接口，并补充权限、分页、排序、字段映射和数据脱敏。

## 11. 来源追溯与 SOP 原文页面

来源追溯是本项目的核心验收能力之一。

每个来源 chunk 至少包含：

- `id`；
- `title`；
- `source`；
- `content`；
- `score`；
- `formId`。

其中 `formId` 用于准确区分当前表单 SOP 和联动表单 SOP，避免前端通过文件名猜测来源表单。

本地前端提供 `/api/sop` 接口：

```text
GET /api/sop?formId=<formId>
```

点击智能卡片中的来源出处后，前端会携带 `formId` 和 `chunkId` 打开 SOP 原文页面，并自动滚动到对应 chunk。

该机制使生成结果具备：

1. 可解释性；
2. 可核对性；
3. 业务规则追溯能力；
4. 前端和后端问题排查能力。

## 12. 浏览器插件交互实现

### 12.1 上下文识别

由于真实简道云页面结构复杂，插件没有依赖单一固定 DOM 结构，而是采用多层启发式策略：

1. 从 URL hash 中解析 `appId` 和 `formId`。
2. 从填写弹层标题、当前表单链接和页面标题推断表单名称。
3. 从 `.fx-field` 等字段容器识别普通字段。
4. 从 `.fx-subform`、`.subform-cell` 等容器识别子表单字段。
5. 从字段组件、`input`、`textarea` 和 `select` 收集可见表单数据。
6. 结合选区附近文本和页面上下文判断 `form-field` 或 `web-text`。

### 12.2 交互稳定性

插件已经处理以下交互问题：

- 卡片内选中文字后滚动页面，卡片继续锚定原始页面选区；
- 点击卡片关闭按钮不会因选区重新计算而重新出现；
- 点击卡片外部区域关闭卡片；
- 页面滚动时卡片跟随原始选区移动；
- 复制、剪切、粘贴动作不会频繁触发新的 AI 卡片；
- 点击来源出处打开 SOP 原文页面；
- 后端异常时展示可重试的错误状态。

### 12.3 当前插件支持范围

当前插件默认注入：

```text
https://jiandaoyun.com/*
https://*.jiandaoyun.com/*
https://jiandaoyun.com.cn/*
https://*.jiandaoyun.com.cn/*
https://jdy-jiandaoyun.hl.cn/*
https://*.jdy-jiandaoyun.hl.cn/*
```

后端地址默认是：

```text
http://127.0.0.1:8000
```

来源原文页面默认使用：

```text
http://127.0.0.1:5173
```

## 13. 接口说明

### 13.1 健康检查

```http
GET /health
```

返回内容包括：

- 服务状态；
- LLM 是否启用；
- LLM 地址和模型；
- RAGFlow 是否启用；
- 已加载表单；
- 每张表单的 SOP 来源和 chunk 数量。

### 13.2 智能帮助

```http
POST /api/assist
Content-Type: application/json
```

请求示例：

```json
{
  "selectedText": "销售数量",
  "formId": "6419d471ac5fd100089e0324",
  "fieldName": "销售数量",
  "formName": "报价单",
  "workflowNode": "当前页面",
  "formData": {
    "选择客户": "示例客户",
    "出库仓库": "主仓库"
  },
  "contextKind": "form-field",
  "contextConfidence": 0.95
}
```

响应核心字段：

```json
{
  "fillLogic": "填写逻辑说明",
  "warnings": [
    "注意事项"
  ],
  "sourceChunks": [
    {
      "id": "jiandaoyun-sales-quotation-sop.md#chunk-010",
      "title": "4.8 销售数量",
      "source": "jiandaoyun-sales-quotation-sop.md",
      "score": 18.2,
      "content": "相关 SOP 原文片段",
      "formId": "6419d471ac5fd100089e0324"
    }
  ],
  "crossFormRules": [],
  "relatedFormRecords": [],
  "confidence": 0.9,
  "query": "语义化后的请求",
  "retrievalProvider": "local",
  "generationProvider": "llm"
}
```

### 13.3 SOP 原文

```http
GET /api/sop?formId=<formId>
```

用于加载指定表单 SOP 的所有 chunk，供前端来源页面展示和定位。

## 14. 验证与测试

项目已有以下验证脚本和测试资料：

- `backend/data/test_cases.json`：合同管理、费用报销和无答案场景测试集；
- `POST /api/forms/sops`：动态添加表单和 SOP，默认关闭表单联动；
- `GET /api/forms/sops`：查询已加载的表单和 SOP；
- `backend/scripts/validate_cases.py`：基础功能和测试集验证；
- `backend/scripts/validate_resilience.py`：普通网页文本、未知真实 formId、非 JSON LLM 返回等异常场景验证；
- `docs/plugin_real_world_test_plan.md`：真实简道云销售管理表单插件回归测试计划；
- `backend/assist_requests.jsonl`：真实插件划词请求日志。

已完成的技术验证包括：

```powershell
python -m compileall backend\app backend\scripts
python backend\scripts\validate_resilience.py
cd frontend
npm run build
node --check ..\browser-extension\content.js
```

此外还验证了真实 `/api/assist` 请求返回的 `sourceChunks.formId`，当前表单来源和一跳联动表单来源可以携带准确的真实简道云表单 ID。

### SSE 流式解释

新增 `POST /api/assist/stream`，后端先返回查询构造、SOP 检索等状态事件，再从 LLM 的结构化输出中提取“填写建议”和“注意事项”的自然语言增量，最后返回完整 `AssistResponse`。Web Demo 和浏览器插件均使用 `fetch + ReadableStream` 消费 SSE，并在预览队列排空后复用原有结构化卡片；流式失败时回退到同步 `/api/assist`。

真实简道云测试重点覆盖：

1. 报价单；
2. 销售订单；
3. 销售出库；
4. 销售退货；
5. 销售换货。

重点检查：

- AI 按钮是否出现；
- `formId` 和字段上下文是否正确；
- 是否命中当前 SOP；
- 是否触发一跳联动；
- 来源是否能够跳转；
- 卡片滚动和关闭是否稳定；
- 复制粘贴是否受到干扰。

## 15. 项目目录

```text
knowledge_deduction/
├── backend/
│   ├── app/
│   │   ├── main.py                 # FastAPI 接口
│   │   ├── schemas.py              # 请求响应模型
│   │   └── rag/                    # 本地 RAG、LLM 和联动逻辑
│   ├── data/
│   │   ├── sop/                    # 本地 SOP 文档
│   │   ├── form_instances/         # Demo 历史表单记录
│   │   └── test_cases.json         # 测试集
│   └── scripts/                    # 验证、启动和同步脚本
├── frontend/
│   └── src/
│       ├── App.tsx                 # Web Demo 和 SOP 原文页
│       └── styles.css              # 页面和智能卡片样式
├── browser-extension/
│   ├── content.js                  # 简道云页面划词和卡片
│   ├── content.css                 # 插件样式
│   ├── background.js               # 插件后台脚本
│   └── manifest.json               # Manifest V3 配置
├── docs/
│   ├── requirements.md             # 需求说明
│   ├── technical_design.md         # 技术实现方案
│   ├── sop_design.md               # SOP 设计规范
│   ├── plugin_real_world_test_plan.md
│   ├── deployment_guide.md         # 部署和插件安装指南
│   ├── add_form_sop_guide.md       # 新增表单和 SOP 接入指南
│   ├── cross_form_relation_design.md
│   ├── assist_card_field_guide.md
│   └── project_completion.md       # 本文档
├── AGENTS.md                       # 多 Agent 协作约定
└── 日报.md                         # 项目过程记录
```

## 16. 本地启动方式

如需将项目交给其他人部署，请优先阅读：

```text
docs/deployment_guide.md
```

如果需要为新的简道云表单接入 SOP，请阅读：

```text
docs/add_form_sop_guide.md
```

该文档从项目解压、运行环境准备、LLM 配置、前后端启动，到 Edge/Chrome 加载插件和常见问题排查进行了完整说明。

### 16.1 启动后端

```powershell
cd D:\data_file\code\fanruan\knowledge_deduction\backend
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

检查：

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
```

### 16.2 配置 LLM

在 `backend/.env` 中配置 OpenAI 兼容接口：

```env
LLM_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
LLM_API_KEY=<YOUR_LLM_API_KEY>
LLM_MODEL=qwen-plus
```

项目文档不保存真实 API Key，部署或演示时应通过本地 `.env` 或环境变量注入。

### 16.3 启动前端

```powershell
cd D:\data_file\code\fanruan\knowledge_deduction\frontend
npm install
npm run dev -- --host 127.0.0.1 --port 5173
```

访问：

```text
http://127.0.0.1:5173
```

### 16.4 加载浏览器插件

1. 打开 Edge 的 `edge://extensions/` 或 Chrome 的 `chrome://extensions/`。
2. 开启开发人员模式。
3. 选择“加载解压缩的扩展”。
4. 选择目录：

```text
D:\data_file\code\fanruan\knowledge_deduction\browser-extension
```

5. 刷新简道云页面。
6. 在表单字段或说明文字上划词，点击 AI 按钮。

## 17. 当前限制

### 17.1 真实业务数据

销售管理 SOP 是根据真实表单结构和 Demo 验证需要编写的业务规则，不等同于客户正式制度。正式落地前需要由业务负责人确认字段规则、审批边界、数量限制和异常处理。

### 17.2 简道云上下文识别

插件当前采用 DOM 启发式识别。对于动态弹窗、复杂布局、子表单嵌套和特殊组件，字段识别准确率仍需要通过更多真实页面样本提升。

### 17.3 历史记录接口

当前表单和关联表单历史记录目前均读取本地模拟 JSON，尚未接入真实简道云数据查询接口。正式接入需要处理：

- 用户权限；
- 数据范围；
- 查询条件；
- 分页和排序；
- 字段映射；
- 敏感数据脱敏。

### 17.4 延迟

本地检索和联动判断耗时较低，主要延迟来自 LLM 同步调用。后续可以考虑：

- 结果缓存；
- 常见字段规则字典；
- 流式输出；
- LLM 请求超时和重试策略；
- 本地规则与 LLM 的分层调用。

### 17.5 插件配置

当前插件后端地址和来源页面地址是本地默认值，尚未提供 options 配置页。后续可将服务地址、启用开关和日志级别配置化。

## 18. 后续优化方向

1. 接入真实简道云表单实例查询接口，替换本地历史记录模拟数据。
2. 建立更稳定的简道云字段元数据采集方式，降低 DOM 启发式识别的不确定性。
3. 增加常见字段的规则字典，减少简单问题的 LLM 调用。
4. 增加请求缓存和相似问题缓存，降低重复划词的响应时间。
5. 支持 SSE 或其他流式输出方式，改善 LLM 生成过程中的等待体验。
6. 增加插件 options 页面，配置后端地址、前端地址和启用范围。
7. 将 SOP、表单元数据、联动规则和历史记录抽象成可配置知识对象。
8. 增加更完整的自动化测试和真实页面回归测试。
9. 在正式业务场景中补充权限控制、审计日志、错误监控和数据脱敏。

## 19. 最终结论

本项目已经完成从用户划词到 AI 填写帮助展示的端到端 Demo 闭环：

```text
简道云表单划词
  -> 获取字段和表单上下文
  -> 构造完整语义 Query
  -> 根据 formId 检索对应 SOP
  -> 判断是否存在一跳表单联动
  -> 召回当前及联动 SOP 强相关片段
  -> 调用 LLM 生成结构化填写建议
  -> 展示填写逻辑、注意事项和来源出处
  -> 点击来源跳转 SOP 原文
```

从项目目标看，已经完成：

- 本地 Web Demo；
- N 表单:N SOP；
- 本地 RAG 检索；
- LLM 结构化生成；
- 无依据兜底；
- 来源追溯；
- 一跳表单联动；
- 浏览器插件接入真实简道云页面；
- 关键交互问题修复和异常场景验证。

因此，项目当前可以作为一个完整的实习项目 Demo 进行演示和汇报。后续工作重点不再是补齐 MVP 闭环，而是围绕真实业务落地继续提升数据接入、权限、安全、稳定性和可配置性。
