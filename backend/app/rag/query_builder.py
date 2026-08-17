from typing import Any

from app.schemas import AssistRequest


IMPORTANT_FIELD_NAMES = {
    "合同名称",
    "合同编号",
    "合同类型",
    "甲方名称",
    "乙方名称",
    "合同金额",
    "币种",
    "签订日期",
    "生效日期",
    "付款方式",
    "付款计划",
    "发票信息",
    "归属部门",
    "备注说明",
    "报销事由",
    "费用类型",
    "费用金额",
    "发生日期",
    "所属项目",
    "发票类型",
    "发票号码",
    "收款账户",
    "附件说明",
}


def build_assist_query(payload: AssistRequest) -> str:
    """Build a retrieval query with enough business context for RAGFlow."""

    if payload.formId == "generic-webpage" or payload.contextKind == "web-text":
        return "\n".join(
            [
                f"我目前在网页「{payload.formName}」中阅读或操作。",
                f"我划选了「{payload.selectedText}」，但不确定这段内容在当前页面中的含义或需要注意什么。",
                "请结合页面上下文进行简洁解释。如果它不像表单字段，请不要强行按字段填写规则回答。",
            ]
        )

    form_context = _format_form_context(payload.formData)
    parts = [
        f"我目前在填写简道云平台的「{payload.formName}」表单。",
        f"当前流程节点是「{payload.workflowNode}」，当前关注字段是「{payload.fieldName}」。",
        f"我划选了「{payload.selectedText}」，但不太了解它在当前字段中的填写含义、填写规则、限制条件和注意事项。",
    ]
    if form_context:
        parts.append(f"当前表单中已填写或可见的其他字段内容包括：{form_context}。")
    parts.append("请结合业务 SOP，解释该划词内容在当前表单场景下应该如何理解和填写。")
    return "\n".join(parts)


def _format_form_context(form_data: dict[str, Any], max_items: int = 12) -> str:
    if not form_data:
        return ""

    items: list[str] = []
    for key, value in form_data.items():
        if key not in IMPORTANT_FIELD_NAMES and len(items) >= max_items:
            continue
        normalized = _normalize_value(value)
        if normalized:
            items.append(f"{key}={normalized}")
        if len(items) >= max_items:
            break
    return "；".join(items)


def _normalize_value(value: Any, max_length: int = 120) -> str:
    if value is None:
        return ""
    if isinstance(value, (list, tuple)):
        text = "、".join(str(item).strip() for item in value if str(item).strip())
    elif isinstance(value, dict):
        text = "；".join(f"{k}:{v}" for k, v in value.items() if str(v).strip())
    else:
        text = str(value).strip()

    if not text:
        return ""
    return text if len(text) <= max_length else text[: max_length - 3].rstrip() + "..."
