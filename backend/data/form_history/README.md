# 历史填写案例

本目录存放当前 Demo 使用的本地模拟历史填写记录。

文件名使用简道云表单 `formId`，例如：

```text
6419d471ac5fd100089e0324.json
```

每条记录包含：

- `recordId`：历史提交记录 ID；
- `displayName`：卡片中展示的记录名称；
- `submittedAt`：提交时间；
- `formId`、`formName`：所属表单；
- `data`：历史提交字段和值。

后端会根据当前请求的 `formId` 只加载当前表单对应的案例，并优先匹配当前字段、划选内容和当前表单已填写值；没有字段级命中时，会返回当前表单最近的案例。

历史案例的定位是“参考样例”，不是 SOP 制度依据。它会：

1. 作为上下文传入 LLM，帮助模型解释常见填写方式；
2. 通过 `historicalFormRecords` 返回给前端；
3. 在 Web Demo 和浏览器插件中以“历史填写案例”独立展示。

`relatedFormRecords` 仍专用于表单联动命中的目标表单历史记录，不能与当前表单的 `historicalFormRecords` 混用。
