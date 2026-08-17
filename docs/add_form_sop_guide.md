# 新增表单与 SOP 接入指南

## 1. 适用场景

当需要为简道云中的一张新表单增加 AI 划词填写帮助时，需要完成两部分接入：

1. 为该表单编写一份对应的 SOP；
2. 将表单和 SOP 的映射注册到后端。

当前项目采用：

```text
一张表单 -> 一份独立 SOP
```

真实简道云浏览器插件会从当前页面 URL 自动读取表单 `formId`，然后将划词内容发送给后端。后端根据 `formId` 找到对应 SOP 并进行检索。

## 2. 接入后整体链路

```text
简道云新表单
  -> 获取 formId、表单名称和字段信息
  -> 编写对应 SOP Markdown
  -> 将 formId 注册到后端 SOP_CONFIGS
  -> 重启后端
  -> 插件从 URL 自动读取 formId
  -> 根据 formId 检索对应 SOP
  -> LLM 生成填写逻辑和注意事项
  -> 前端展示来源出处
```

## 3. 必需准备的信息

### 3.1 表单 ID

表单 ID 是接入的核心字段。

简道云常见页面 URL 格式：

```text
https://www.jiandaoyun.com/dashboard#/app/{appId}/form/{formId}
```

例如：

```text
https://www.jiandaoyun.com/dashboard#/app/6a6af3102ab523149c87a04a/form/6419d471ac5fd100089e0324
```

其中：

```text
appId  = 6a6af3102ab523149c87a04a
formId = 6419d471ac5fd100089e0324
```

当前插件主要使用 `formId`，`appId` 主要用于定位和记录表单所属应用。

### 3.2 表单名称

例如：

```text
采购申请单
```

表单名称用于：

- 后端配置；
- Query 语义包装；
- LLM 上下文；
- 日志排查；
- 前端展示。

### 3.3 表单字段列表

建议从真实简道云填写页面整理以下信息：

- 普通字段名称；
- 下拉字段选项；
- 日期、金额、数量字段；
- 子表单名称；
- 子表单中的字段名称；
- 说明文字和分割线标题；
- 必填字段；
- 自动计算字段；
- 字段之间的联动关系。

字段名称应尽量保持与简道云页面一致，否则可能影响插件字段识别和 SOP 检索。

### 3.4 流程节点

如果表单是流程表单，还需要整理：

```text
发起
部门审核
财务审核
领导审批
完成
```

流程节点会参与 Query 构造和 SOP 检索。

### 3.5 业务规则

每个重要字段至少需要明确：

- 填写逻辑；
- 数据来源；
- 格式要求；
- 可填写范围；
- 金额或数量限制；
- 必填条件；
- 审批影响；
- 异常处理；
- 是否需要参考其他表单。

如果业务没有明确规定，应在 SOP 中明确写出“暂无明确规定”，不要补编规则。

## 4. 创建 SOP 文件

将新 SOP 保存到：

```text
backend/data/sop/
```

文件名建议使用小写英文、数字和短横线，例如：

```text
purchase-request-sop.md
```

文件名不要求与表单名称完全一致，但必须在后端配置中准确填写。

## 5. 推荐 SOP 结构

新 SOP 建议使用以下结构：

```markdown
# 采购申请单 SOP

## 1. 业务背景

说明该表单用于什么业务。

## 2. 适用范围

说明哪些业务场景使用该表单。

## 3. 流程节点说明

### 3.1 申请发起

### 3.2 部门审核

### 3.3 财务审核

### 3.4 领导审批

## 4. 字段填写规范

### 4.1 申请事由

填写逻辑：

- 说明申请的业务目的和实际需求。

注意事项：

- 不要只填写“采购”或“日常使用”等无法说明目的的内容。

### 4.2 申请金额

填写逻辑：

- 填写预计采购总金额，并与明细金额合计保持一致。

注意事项：

- 金额单位必须统一；
- 超过审批阈值时需要进入对应审批流程。

## 5. 表单联动规则

## 6. 审批规则

## 7. 异常场景处理

## 8. 术语说明
```

## 6. 字段规则编写要求

### 6.1 字段标题

字段标题应尽量与页面保持一致：

```markdown
### 4.2 申请金额
```

不要只写：

```markdown
### 金额
```

因为多个表单可能都有“金额”字段，完整字段名更有利于表单隔离和来源追溯。

### 6.2 填写逻辑

填写逻辑应回答：

```text
这个字段应该填写什么，以及填写依据是什么？
```

推荐写法：

```markdown
填写逻辑：

- 申请金额填写本次采购预计含税总金额；
- 金额应与采购明细中各项金额合计一致；
- 如存在分批采购，应在备注中说明分批原因。
```

### 6.3 注意事项

注意事项应回答：

```text
填写该字段时有哪些限制、校验条件或风险？
```

推荐写法：

```markdown
注意事项：

- 不得填写无法提供明细依据的估算金额；
- 超过部门审批额度时，需要提交额外审批；
- 币种和金额单位应与合同或报价单保持一致。
```

### 6.4 异常场景

不要只写“按实际情况填写”。应尽量描述：

- 什么情况下异常；
- 应该检查什么；
- 如何处理；
- 需要联系谁。

## 7. 后端注册表单和 SOP

打开：

```text
backend/app/rag/service.py
```

找到 `SOP_CONFIGS`，新增一项：

```python
"NEW_FORM_ID": SopConfig(
    form_id="NEW_FORM_ID",
    form_name="新表单名称",
    path=SOP_DIR / "new-form-sop.md",
),
```

实际示例：

```python
"650000000000000000000001": SopConfig(
    form_id="650000000000000000000001",
    form_name="采购申请单",
    path=SOP_DIR / "purchase-request-sop.md",
),
```

注意：

1. `form_id` 必须与简道云 URL 中的真实 `formId` 完全一致；
2. `form_name` 应与表单名称一致；
3. `path` 必须指向真实存在的 SOP 文件；
4. 字典 key、`form_id` 和 URL 中的 `formId` 应保持一致。

## 8. 是否需要修改浏览器插件

### 8.1 通常不需要修改

对于普通新增表单，插件会从当前简道云 URL 自动读取：

```text
formId
```

因此通常不需要在 `browser-extension/content.js` 中新增表单 ID。

只要满足以下条件即可：

1. 当前页面 URL 能解析出 `formId`；
2. 插件匹配当前简道云域名；
3. 后端已注册该 `formId`；
4. 后端对应 SOP 文件存在。

### 8.2 需要修改插件的情况

以下情况可能需要修改插件：

1. 新表单使用了新的私有部署域名；
2. 来源文档需要兼容旧版文件名推断；
3. 当前 URL 结构无法被 `parseJiandaoyunRoute()` 识别；
4. 需要为某些特殊页面增加字段容器选择器；
5. 需要增加新的表单名称或字段识别别名。

新的私有域名需要同时修改：

```text
browser-extension/manifest.json
browser-extension/content.js
```

## 9. 是否需要修改本地 Web Demo

如果只想让真实简道云插件支持新表单，通常不需要修改：

```text
frontend/src/App.tsx
```

如果还希望本地 Web Demo 左侧可以切换和填写新表单，则需要在 `frontend/src/App.tsx` 的 `formConfigs` 中增加：

- 表单 ID；
- 表单名称；
- 流程节点；
- 分区；
- 字段；
- 字段类型；
- 字段默认值；
- 字段说明。

Web Demo 配置示例：

```tsx
{
  id: "650000000000000000000001",
  name: "采购申请单",
  shortName: "采购申请",
  breadcrumb: "流程中心 / 采购管理 / 新建申请",
  workflowNodes: ["申请发起", "部门审核", "财务审核", "领导审批"],
  sections: [
    {
      title: "申请信息",
      description: "填写采购申请的业务背景和金额。",
      fields: [
        {
          name: "reason",
          label: "申请事由",
          type: "textarea",
          value: "",
          icon: <FileText size={18} />
        }
      ]
    }
  ]
}
```

## 10. 配置表单联动

如果新表单与其他表单存在业务关系，在 SOP 的以下章节中增加 YAML 规则：

```markdown
## 5. 表单联动规则
```

示例：

```yaml
relationId: purchase-request_to_purchase-order
currentFormId: "650000000000000000000001"
currentFormName: 采购申请单
triggerFields:
  - 申请金额
  - 采购明细
  - 预算项目
linkedFormId: "650000000000000000000002"
linkedFormName: 采购订单
linkedSop: backend/data/sop/purchase-order-sop.md
relationType: downstream_reference
description: 采购订单需要参考已审批采购申请中的申请明细、数量和预算金额。
currentFormFields:
  - 申请金额
  - 采购明细
  - 预算项目
linkedFormFields:
  - 采购申请单号
  - 采购明细
  - 采购数量
  - 采购金额
queryHints:
  - 采购申请生成采购订单
  - 申请金额与订单金额核对
  - 已审批申请才能下单
```

联动规则中的 `linkedFormId` 必须已经在后端 `SOP_CONFIGS` 中注册，并且目标 SOP 文件必须存在。

## 11. 配置历史提交记录

如果需要在联动时读取目标表单历史记录，当前 Demo 需要在：

```text
backend/data/form_instances/
```

中提供目标表单的 JSON 文件。

文件名必须是：

```text
<linkedFormId>.json
```

示例：

```text
backend/data/form_instances/650000000000000000000002.json
```

记录格式：

```json
[
  {
    "recordId": "purchase-order-001",
    "displayName": "采购订单 PO-001",
    "submittedAt": "2026-08-05T10:00:00+08:00",
    "formId": "650000000000000000000002",
    "formName": "采购订单",
    "data": {
      "采购申请单号": "PR-001",
      "采购明细": "办公设备",
      "采购数量": "10",
      "采购金额": "12000"
    }
  }
]
```

如果需要精确匹配，可以在联动 YAML 中增加：

```yaml
joinFields:
  - currentField: 申请单号
    targetField: 采购申请单号
historyEnabled: true
historyLimit: 1
```

当前历史记录是本地 Demo 数据，不是实时简道云数据。

## 12. 新增表单接入检查清单

### 12.1 表单信息

- [ ] 已确认真实 `formId`；
- [ ] 已记录 `appId`；
- [ ] 已确认表单名称；
- [ ] 已整理普通字段和子表单字段；
- [ ] 已整理流程节点；
- [ ] 已明确字段业务规则。

### 12.2 SOP 文件

- [ ] SOP 已放入 `backend/data/sop/`；
- [ ] SOP 文件为 UTF-8 编码；
- [ ] 字段标题与真实页面一致；
- [ ] 每个重要字段都有填写逻辑；
- [ ] 每个重要字段都有注意事项；
- [ ] 异常场景有明确处理方式；
- [ ] 联动关系已按 YAML 格式编写；
- [ ] 来源章节结构清晰、可切片。

### 12.3 后端配置

- [ ] 已在 `SOP_CONFIGS` 中注册；
- [ ] `formId` 映射正确；
- [ ] SOP 文件路径正确；
- [ ] 联动目标表单已经注册；
- [ ] 历史记录文件路径和格式正确。

## 13. 启动和验证

### 13.1 重启后端

修改 SOP 或 `SOP_CONFIGS` 后必须重启后端：

```powershell
cd D:\projects\knowledge_deduction\backend
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### 13.2 检查表单是否加载

```powershell
$health = Invoke-RestMethod http://127.0.0.1:8000/health
$health.forms | Format-Table
```

确认返回列表中出现新表单：

```text
formId    = 新表单 ID
formName  = 新表单名称
sopSource = 新 SOP 文件名
```

### 13.3 测试 SOP 接口

```powershell
Invoke-RestMethod "http://127.0.0.1:8000/api/sop?formId=NEW_FORM_ID"
```

应能返回：

- 表单 ID；
- 表单名称；
- SOP 来源；
- chunk 列表。

### 13.4 测试智能帮助接口

```powershell
$body = @{
  selectedText = "申请金额"
  formId = "NEW_FORM_ID"
  fieldName = "申请金额"
  formName = "采购申请单"
  workflowNode = "申请发起"
  formData = @{
    "采购明细" = "办公设备"
  }
  contextKind = "form-field"
  contextConfidence = 0.95
} | ConvertTo-Json -Depth 5

Invoke-RestMethod `
  -Uri "http://127.0.0.1:8000/api/assist" `
  -Method Post `
  -ContentType "application/json" `
  -Body $body
```

重点确认：

- `sourceChunks` 是否来自新 SOP；
- `sourceChunks[].formId` 是否为新表单 ID；
- `crossFormRules` 是否正确触发；
- `relatedFormRecords` 是否正确匹配；
- `generationProvider` 是否符合预期。

### 13.5 重新加载插件

如果修改了后端或 SOP：

1. 重启后端；
2. 刷新简道云页面。

如果修改了插件代码：

1. 打开 `edge://extensions/` 或 `chrome://extensions/`；
2. 点击插件卡片上的“重新加载”；
3. 刷新简道云页面。

## 14. 常见问题

### 14.1 后端没有加载新表单

检查：

1. `SOP_CONFIGS` 的 key 是否正确；
2. `form_id` 是否与 key 一致；
3. SOP 文件是否确实存在；
4. 文件名大小写是否一致；
5. 修改后是否重启后端。

### 14.2 插件读取不到新表单 ID

检查：

1. URL 是否包含 `/dashboard#/app/{appId}/form/{formId}`；
2. 页面是否是简道云域名白名单内的域名；
3. 后端日志中的 `formId` 是否正确；
4. `backend/assist_requests.jsonl` 中是否记录了请求。

### 14.3 新表单总是进入 LLM 直接回答

通常表示后端没有识别到本地 SOP，检查：

- 后端 `SOP_CONFIGS`；
- 请求中的 `formId`；
- SOP 文件路径；
- SOP 字段标题；
- 是否重启后端。

### 14.4 联动没有触发

检查：

1. 当前划词字段是否出现在 `triggerFields`；
2. `currentFormId` 是否正确；
3. YAML 缩进和字段名称是否正确；
4. 目标表单是否已经注册；
5. 目标 SOP 是否存在；
6. 是否只是划选了与触发字段无关的说明文字。

## 15. 新增表单需要哪些信息

如果由其他开发者协助接入，建议一次性提供：

```text
appId：
formId：
表单名称：
表单 URL：
流程节点：
字段列表：
子表单字段：
字段填写规则：
异常处理规则：
关联表单：
关联字段：
关联表单 SOP：
是否需要历史记录：
```

最小可用信息是：

```text
formId
表单名称
SOP 文件
字段名称
字段填写规则
```

## 16. 现阶段接入边界

当前新增表单接入属于本地 Demo 配置方式：

- 需要手动放置 SOP 文件；
- 需要手动修改后端 `SOP_CONFIGS`；
- 需要重启后端；
- 插件本身没有表单配置页面；
- 历史记录使用本地 JSON；
- 不支持在线上传 SOP；
- 不支持自动从简道云读取表单元数据。

未来可以增加：

1. SOP 上传和表单绑定管理页面；
2. 表单元数据自动同步；
3. 表单 ID 到 SOP 的配置文件；
4. 插件 options 页面；
5. 不重启后端的动态配置；
6. 真实简道云历史记录查询。

## 17. 总结

新增一张简道云表单的最小接入流程是：

```text
获取 formId
  -> 编写对应 SOP Markdown
  -> 将 SOP 放入 backend/data/sop/
  -> 在 backend/app/rag/service.py 注册 formId -> SOP
  -> 重启后端
  -> 检查 /health
  -> 刷新插件所在的简道云页面
  -> 划词验证
```

如果需要表单联动，则额外完成：

```text
在当前 SOP 中增加 YAML 联动规则
  -> 注册目标表单和目标 SOP
  -> 可选增加本地历史记录 JSON
  -> 验证 crossFormRules、relatedFormRecords 和 sourceChunks
```

## 18. 通过接口主动添加表单和 SOP

当前后端提供动态注册接口，不需要直接修改 `backend/app/rag/service.py`：

```http
POST /api/forms/sops
Content-Type: application/json
```

请求示例：

```json
{
  "formId": "650000000000000000000001",
  "formName": "采购申请单",
  "sopMarkdown": "# 采购申请单 SOP\n\n## 1. 业务背景\n\n用于提交采购申请。\n\n## 4. 字段填写规范\n\n### 4.1 申请金额\n\n填写逻辑：\n\n- 填写本次采购预计含税总金额。\n\n注意事项：\n\n- 金额应与采购明细合计一致。\n"
}
```

`relationEnabled` 默认是 `false`，因此通过该接口新增的表单默认不会触发表单联动：

```json
{
  "formId": "650000000000000000000001",
  "formName": "采购申请单",
  "sopMarkdown": "...",
  "relationEnabled": false
}
```

当前不需要为新表单配置联动时，可以省略 `relationEnabled`。

接口成功返回：

```json
{
  "formId": "650000000000000000000001",
  "formName": "采购申请单",
  "sopSource": "custom-650000000000000000000001.md",
  "chunkCount": 4,
  "relationEnabled": false,
  "persisted": true
}
```

接口会完成以下动作：

1. 将 SOP 保存到 `backend/data/sop/custom-<formId>.md`；
2. 将表单注册信息保存到 `backend/data/form_registry.json`；
3. 立即加载 SOP chunk，不需要重启后端；
4. 后续 `/api/assist` 请求可以直接按新 `formId` 检索；
5. 由于 `relationEnabled=false`，不会解析该表单 SOP 中的联动规则。

### 18.1 PowerShell 调用示例

```powershell
$body = @{
  formId = "650000000000000000000001"
  formName = "采购申请单"
  sopMarkdown = @"
# 采购申请单 SOP

## 1. 业务背景

用于提交采购申请。

## 4. 字段填写规范

### 4.1 申请金额

填写逻辑：

- 填写本次采购预计含税总金额。

注意事项：

- 金额应与采购明细合计一致。
"@
} | ConvertTo-Json -Depth 5

Invoke-RestMethod `
  -Uri "http://127.0.0.1:8000/api/forms/sops" `
  -Method Post `
  -ContentType "application/json" `
  -Body $body
```

### 18.2 Python 调用示例

```python
import requests

response = requests.post(
    "http://127.0.0.1:8000/api/forms/sops",
    json={
        "formId": "650000000000000000000001",
        "formName": "采购申请单",
        "sopMarkdown": "# 采购申请单 SOP\n\n## 4. 字段填写规范\n\n### 4.1 申请金额\n\n填写逻辑：填写预计采购总金额。\n\n注意事项：金额应与明细合计一致。\n",
    },
    timeout=10,
)
response.raise_for_status()
print(response.json())
```

### 18.3 查询已注册表单

```http
GET /api/forms/sops
```

返回所有已加载的内置表单和动态表单：

```json
[
  {
    "formId": "650000000000000000000001",
    "formName": "采购申请单",
    "sopSource": "custom-650000000000000000000001.md",
    "chunkCount": 4,
    "relationEnabled": false
  }
]
```

### 18.4 覆盖动态表单

如果需要更新已经通过接口添加的动态 SOP，可以使用：

```json
{
  "formId": "650000000000000000000001",
  "formName": "采购申请单",
  "sopMarkdown": "更新后的 SOP 内容",
  "overwrite": true
}
```

`overwrite=true` 只允许覆盖动态添加的表单，不允许覆盖项目内置表单。

### 18.5 添加后验证

先查询注册结果：

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/forms/sops |
  Where-Object { $_.formId -eq "650000000000000000000001" }
```

再测试 SOP 原文接口：

```powershell
Invoke-RestMethod `
  "http://127.0.0.1:8000/api/sop?formId=650000000000000000000001"
```

最后测试智能帮助：

```powershell
$assistBody = @{
  selectedText = "申请金额"
  formId = "650000000000000000000001"
  fieldName = "申请金额"
  formName = "采购申请单"
  workflowNode = "申请发起"
  formData = @{}
  contextKind = "form-field"
  contextConfidence = 0.95
} | ConvertTo-Json -Depth 5

Invoke-RestMethod `
  -Uri "http://127.0.0.1:8000/api/assist" `
  -Method Post `
  -ContentType "application/json" `
  -Body $assistBody
```

由于新表单默认关闭联动，预期：

```json
{
  "crossFormRules": [],
  "relatedFormRecords": []
}
```

插件侧只需要刷新当前简道云页面，不需要修改插件代码。因为插件会从当前 URL 自动读取新表单的 `formId`。
