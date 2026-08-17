from dataclasses import dataclass
from pathlib import Path
from typing import Any
import json
import re

from app.rag.cross_form_parser import (
    ParsedFieldMapping,
    ParsedFormRelation,
    ParsedJoinField,
    parse_cross_form_rules,
)
from app.schemas import AssistRequest, CrossFormRule, RelatedFormRecord


BASE_DIR = Path(__file__).resolve().parents[2]
FORM_INSTANCE_DIR = BASE_DIR / "data" / "form_instances"


@dataclass(frozen=True)
class JoinField:
    current_field: str
    target_field: str


@dataclass(frozen=True)
class RelationRule:
    rule_id: str
    description: str
    target_query: str = ""


@dataclass(frozen=True)
class FormRelation:
    relation_id: str
    source_form_id: str
    target_form_id: str
    target_form_name: str
    description: str
    trigger_fields: tuple[str, ...]
    rules: tuple[RelationRule, ...]
    relation_type: str = "业务联动"
    current_fields: tuple[str, ...] = ()
    target_fields: tuple[str, ...] = ()
    field_mappings: tuple[ParsedFieldMapping, ...] = ()
    join_fields: tuple[JoinField, ...] = ()
    history_enabled: bool = True
    history_limit: int = 1


FORM_RELATIONS: dict[str, tuple[FormRelation, ...]] = {
    "expense-reimbursement": (
        FormRelation(
            relation_id="expense_contract_payment",
            source_form_id="expense-reimbursement",
            target_form_id="contract-management",
            target_form_name="合同管理流程表",
            description="合同类费用报销需要参考关联合同的金额、付款计划、付款条件和发票约定。",
            trigger_fields=("费用金额", "所属项目", "发票类型", "发票号码", "附件说明"),
            join_fields=(
                JoinField(current_field="所属项目", target_field="合同名称"),
                JoinField(current_field="费用对象", target_field="乙方名称"),
            ),
            rules=(
                RelationRule(
                    rule_id="amount_reference_contract",
                    description="合同类费用报销时，费用金额应参考关联合同金额、已付款情况和剩余可报销额度。",
                ),
                RelationRule(
                    rule_id="invoice_match_contract",
                    description="报销发票信息应与关联合同主体、供应商和合同发票约定保持一致。",
                ),
                RelationRule(
                    rule_id="acceptance_required_for_payment",
                    description="如果关联合同付款方式为验收后付款，报销附件或附件说明应包含验收证明、验收截图或验收通过说明。",
                ),
            ),
        ),
    ),
}


def build_cross_form_context(payload: AssistRequest) -> tuple[list[CrossFormRule], list[RelatedFormRecord]]:
    return build_cross_form_context_from_sop(payload)


def build_cross_form_context_from_sop(
    payload: AssistRequest,
    *,
    sop_markdown: str = "",
    source_form_id: str = "",
) -> tuple[list[CrossFormRule], list[RelatedFormRecord]]:
    rules: list[CrossFormRule] = []
    records: list[RelatedFormRecord] = []

    relations = _triggered_relations_from_sop(
        payload,
        sop_markdown=sop_markdown,
        source_form_id=source_form_id,
    )
    for relation in relations:
        matched_records = _load_related_records(relation, payload)
        records.extend(matched_records)
        matched_record = matched_records[0] if matched_records else None

        current_fields, target_fields, field_mappings = _build_field_relation(
            relation,
            payload=payload,
        )
        relation_rule_text = "\n".join(
            f"- {rule.description}" for rule in relation.rules if rule.description
        )
        primary_rule = relation.rules[0] if relation.rules else None
        rules.append(
            CrossFormRule(
                relationId=relation.relation_id,
                targetFormId=relation.target_form_id,
                targetFormName=relation.target_form_name,
                ruleId=primary_rule.rule_id if primary_rule else relation.relation_id,
                rule=relation_rule_text or relation.description,
                relationReason=relation.description,
                relationType=getattr(relation, "relation_type", "业务联动"),
                currentFields=current_fields,
                targetFields=target_fields,
                fieldMappings=[
                    {
                        "currentField": mapping.current_field,
                        "targetField": mapping.target_field,
                        "relation": mapping.relation,
                        "explanation": _mapping_explanation(
                            relation=relation,
                            rule=relation_rule_text or relation.description,
                            current_field=mapping.current_field,
                            target_field=mapping.target_field,
                        ),
                    }
                    for mapping in field_mappings
                ],
                matchedRecordId=matched_record.recordId if matched_record else "",
                matchedRecordName=matched_record.displayName if matched_record else "",
            )
        )

    return rules, records


def format_cross_form_context(rules: list[CrossFormRule], records: list[RelatedFormRecord]) -> str:
    if not rules and not records:
        return "未触发表单联动规则。"

    lines: list[str] = []
    if rules:
        lines.append("触发的表单联动规则：")
        for index, rule in enumerate(rules, 1):
            matched = f"；匹配历史记录={rule.matchedRecordName}" if rule.matchedRecordName else ""
            mapping_text = _format_field_mappings(rule)
            current_text = "、".join(rule.currentFields) or "当前划词字段"
            target_text = "、".join(rule.targetFields) or "目标表单相关字段"
            lines.append(
                f"[{index}] 当前字段={current_text}；关联表单={rule.targetFormName}；"
                f"关系类型={rule.relationType or '业务联动'}；"
                f"目标字段={target_text}；字段关系={mapping_text}；规则={rule.rule}；"
                f"原因={rule.relationReason}{matched}"
            )

    if records:
        lines.append("关联表单历史提交记录：")
        for index, record in enumerate(records, 1):
            fields = _format_record_data(record.data)
            lines.append(
                f"[{index}] 表单={record.formName}；记录={record.displayName}；提交时间={record.submittedAt}；字段={fields}"
            )

    return "\n".join(lines)


def _triggered_relations_from_sop(
    payload: AssistRequest,
    *,
    sop_markdown: str,
    source_form_id: str,
) -> list[FormRelation | ParsedFormRelation]:
    parsed_relations = parse_cross_form_rules(
        sop_markdown,
        source_form_id=source_form_id or payload.formId,
    ) if sop_markdown else []
    candidates: tuple[FormRelation | ParsedFormRelation, ...]
    candidates = tuple(parsed_relations) if parsed_relations else FORM_RELATIONS.get(payload.formId, ())
    trigger_text = f"{payload.fieldName} {payload.selectedText}"
    return [
        relation
        for relation in candidates
        if any(field in trigger_text or trigger_text in field for field in relation.trigger_fields)
    ]


def _build_field_relation(
    relation: FormRelation | ParsedFormRelation,
    *,
    payload: AssistRequest,
) -> tuple[list[str], list[str], list[ParsedFieldMapping]]:
    trigger_text = f"{payload.fieldName} {payload.selectedText}".strip()
    configured_current = list(getattr(relation, "current_fields", ()) or ())
    configured_target = list(getattr(relation, "target_fields", ()) or ())
    explicit = list(getattr(relation, "field_mappings", ()) or ())
    join_fields = list(getattr(relation, "join_fields", ()) or ())

    active_current = [
        field for field in configured_current
        if field and (field in trigger_text or trigger_text in field)
    ]
    if not active_current:
        active_current = [
            field for field in getattr(relation, "trigger_fields", ())
            if field and (field in trigger_text or trigger_text in field)
        ]
    if not active_current and payload.fieldName.strip():
        active_current = [payload.fieldName.strip()]

    mappings: list[ParsedFieldMapping] = [
        ParsedFieldMapping(
            current_field=item.current_field,
            target_field=item.target_field,
            relation=item.relation or "SOP 中配置的字段映射",
        )
        for item in explicit
    ]
    mappings.extend(
        ParsedFieldMapping(
            current_field=item.current_field,
            target_field=item.target_field,
            relation="历史记录匹配字段",
        )
        for item in join_fields
        if not any(
            existing.current_field == item.current_field
            and existing.target_field == item.target_field
            for existing in mappings
        )
    )

    for current_field in active_current:
        for target_field in _infer_target_fields(current_field, configured_target):
            if any(
                item.current_field == current_field and item.target_field == target_field
                for item in mappings
            ):
                continue
            mappings.append(
                ParsedFieldMapping(
                    current_field=current_field,
                    target_field=target_field,
                    relation="按字段名称或业务语义匹配",
                )
            )

    mappings = _dedupe_mappings(mappings)
    mapped_current = [item.current_field for item in mappings]
    mapped_target = [item.target_field for item in mappings]
    current_fields = _dedupe_strings(active_current or mapped_current)
    target_fields = _dedupe_strings(mapped_target or configured_target[:8])
    return current_fields, target_fields, mappings[:8]


def _mapping_explanation(
    *,
    relation: FormRelation | ParsedFormRelation,
    rule: str,
    current_field: str,
    target_field: str,
) -> str:
    relation_type = getattr(relation, "relation_type", "业务联动")
    if target_field == "选择报价单":
        return (
            f"{target_field}不是由{current_field}自动生成的字段，而是用于建立销售订单与报价单的来源关系；"
            f"选择正确报价单后，才能继续核对{current_field}及客户、产品、价格和折扣。"
        )
    if target_field == "报价单编号":
        return (
            f"{target_field}用于追溯{current_field}所在的报价单来源；"
            "填写或核对该编号时，应确认对应客户、产品、价格、折扣和毛利率一致。"
        )
    if target_field == "订单毛利率 %":
        return (
            f"{target_field}应参考{current_field}进行核对，而不是脱离报价单单独填写；"
            "如果报价单不是销售订单的自动来源，需要人工确认两者一致后再提交。"
        )
    if "毛利率" in current_field or "毛利率" in target_field:
        return (
            f"{current_field}用于反映报价利润水平；{target_field}应参考或继承该毛利率，"
            "并继续按目标表单的毛利率阈值和金额校验规则核对。"
        )
    if "数量" in current_field or "数量" in target_field:
        return (
            f"{current_field}提供数量依据；{target_field}用于目标表单的可用数量、"
            "出库/退货/换货数量计算或超量校验，实际填写不得超过业务可用数量。"
        )
    if any(token in current_field or token in target_field for token in ("客户", "产品", "订单", "报价单")):
        return (
            f"{current_field}作为{relation_type}中的业务来源；{target_field}用于目标表单"
            "带出或核对对应的客户、产品、订单或报价信息，未自动带出时需要人工核对。"
        )
    return f"{current_field}与{target_field}存在业务关联；具体填写以当前关系规则为准：{rule}"


def _infer_target_fields(current_field: str, target_fields: list[str]) -> list[str]:
    if not current_field:
        return []
    exact = [field for field in target_fields if _normalize_field(field) == _normalize_field(current_field)]
    if exact:
        return exact[:2]

    groups = _field_groups(current_field)
    matched: list[tuple[int, str]] = []
    for target_field in target_fields:
        target_groups = _field_groups(target_field)
        overlap = groups & target_groups
        if overlap:
            score = len(overlap) * 10
            if "数量" in overlap and "数量" in current_field and "数量" in target_field:
                score += 3
            if "编号" in overlap and "编号" in current_field and "编号" in target_field:
                score += 3
            matched.append((score, target_field))
    matched.sort(key=lambda item: (-item[0], target_fields.index(item[1])))
    return [field for _, field in matched[:3]]


def _field_groups(field: str) -> set[str]:
    groups: set[str] = set()
    for token in ("客户", "产品", "明细", "数量", "金额", "编号", "名称", "仓库", "仓位", "订单", "报价", "价格", "单价", "折扣", "毛利", "出库", "退货", "换货"):
        if token in field:
            groups.add(token)
    return groups


def _normalize_field(field: str) -> str:
    return re.sub(r"[\s%（）()/_：:、，,.-]+", "", field).lower()


def _dedupe_strings(values: list[str]) -> list[str]:
    result: list[str] = []
    for value in values:
        if value and value not in result:
            result.append(value)
    return result


def _dedupe_mappings(values: list[ParsedFieldMapping]) -> list[ParsedFieldMapping]:
    result: list[ParsedFieldMapping] = []
    for value in values:
        if any(
            item.current_field == value.current_field
            and item.target_field == value.target_field
            for item in result
        ):
            continue
        result.append(value)
    return result


def _format_field_mappings(rule: CrossFormRule) -> str:
    if rule.fieldMappings:
        return "；".join(
            f"{item.currentField} -> {item.targetField}（{item.explanation or item.relation or '业务关联'}）"
            for item in rule.fieldMappings
        )
    if rule.targetFields:
        return f"当前字段与目标字段存在关联，目标字段范围：{'、'.join(rule.targetFields)}"
    return "当前 SOP 未配置更细的字段映射"


def _load_related_records(relation: FormRelation | ParsedFormRelation, payload: AssistRequest) -> list[RelatedFormRecord]:
    if not relation.history_enabled:
        return []

    path = FORM_INSTANCE_DIR / f"{relation.target_form_id}.json"
    if not path.exists():
        return []

    raw_records = json.loads(path.read_text(encoding="utf-8"))
    scored_records = [
        (_score_record(record, relation, payload), record)
        for record in raw_records
        if isinstance(record, dict)
    ]
    scored_records.sort(key=lambda item: (item[0], str(item[1].get("submittedAt", ""))), reverse=True)

    if relation.join_fields:
        scored_records = [item for item in scored_records if item[0] > 0]
    selected = [record for _, record in scored_records[: relation.history_limit]]
    return [
        RelatedFormRecord(
            relationId=relation.relation_id,
            formId=str(record.get("formId") or relation.target_form_id),
            formName=str(record.get("formName") or relation.target_form_name),
            recordId=str(record.get("recordId") or ""),
            displayName=str(record.get("displayName") or record.get("recordId") or ""),
            submittedAt=str(record.get("submittedAt") or ""),
            data=dict(record.get("data") or {}),
        )
        for record in selected
    ]


def _score_record(record: dict[str, Any], relation: FormRelation | ParsedFormRelation, payload: AssistRequest) -> int:
    record_data = dict(record.get("data") or {})
    score = 0
    for join_field in relation.join_fields:
        current_value = str(payload.formData.get(join_field.current_field, "")).strip()
        target_value = str(record_data.get(join_field.target_field, "")).strip()
        if current_value and target_value and (current_value in target_value or target_value in current_value):
            score += 3

    visible_text = " ".join(str(value) for value in payload.formData.values() if str(value).strip())
    record_text = " ".join(str(value) for value in record_data.values() if str(value).strip())
    for token in _candidate_tokens(visible_text):
        if token in record_text:
            score += 1
    return score


def _candidate_tokens(text: str) -> set[str]:
    separators = " ，,。；;、（）()[]【】\n\t"
    normalized = text
    for separator in separators:
        normalized = normalized.replace(separator, " ")
    return {token.strip() for token in normalized.split(" ") if len(token.strip()) >= 4}


def _format_record_data(data: dict[str, Any], max_items: int = 10) -> str:
    items: list[str] = []
    for key, value in data.items():
        text = str(value).strip()
        if not text:
            continue
        items.append(f"{key}={text}")
        if len(items) >= max_items:
            break
    return "；".join(items)
