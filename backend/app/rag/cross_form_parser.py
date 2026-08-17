from dataclasses import dataclass
import json
import re
from typing import Any

import yaml

RULE_BLOCK_START = "<!-- cross-form-rules:start -->"
RULE_BLOCK_END = "<!-- cross-form-rules:end -->"
RULE_SECTION_RE = re.compile(
    r"^##\s+5\.\s+表单联动规则\s*$"
    r"(?P<body>.*?)"
    r"(?=^##\s+\d+\.|\Z)",
    re.DOTALL | re.MULTILINE,
)
FENCED_BLOCK_RE = re.compile(
    r"```(?P<language>json|yaml|yml)?\s*\n(?P<body>.*?)```",
    re.DOTALL | re.IGNORECASE,
)


@dataclass(frozen=True)
class ParsedJoinField:
    current_field: str
    target_field: str


@dataclass(frozen=True)
class ParsedRelationRule:
    rule_id: str
    description: str
    target_query: str = ""


@dataclass(frozen=True)
class ParsedFieldMapping:
    current_field: str
    target_field: str
    relation: str = ""


@dataclass(frozen=True)
class ParsedFormRelation:
    relation_id: str
    source_form_id: str
    target_form_id: str
    target_form_name: str
    description: str
    relation_type: str
    trigger_fields: tuple[str, ...]
    rules: tuple[ParsedRelationRule, ...]
    current_fields: tuple[str, ...] = ()
    target_fields: tuple[str, ...] = ()
    field_mappings: tuple[ParsedFieldMapping, ...] = ()
    join_fields: tuple[ParsedJoinField, ...] = ()
    history_enabled: bool = True
    history_limit: int = 1


def parse_cross_form_rules(markdown: str, *, source_form_id: str) -> list[ParsedFormRelation]:
    """Parse one-hop cross-form relation blocks embedded in SOP markdown.

    The current SOP format stores each relation as a separate YAML fenced block
    under ``## 5. 表单联动规则``. Legacy JSON blocks wrapped by fixed comments
    are still accepted for older demo SOPs.
    """

    relations: list[ParsedFormRelation] = []
    for block in _iter_rule_blocks(markdown):
        for item in _parse_rule_block(block):
            relation = _parse_relation(item, source_form_id=source_form_id)
            if relation:
                relations.append(relation)
    return relations


def _iter_rule_blocks(markdown: str) -> list[str]:
    blocks: list[str] = []

    section_match = RULE_SECTION_RE.search(markdown)
    if section_match:
        blocks.extend(
            match.group("body").strip()
            for match in FENCED_BLOCK_RE.finditer(section_match.group("body"))
            if match.group("body").strip()
        )

    pattern = re.compile(
        rf"{re.escape(RULE_BLOCK_START)}(?P<body>.*?){re.escape(RULE_BLOCK_END)}",
        re.DOTALL,
    )
    blocks.extend(match.group("body").strip() for match in pattern.finditer(markdown))
    return blocks


def _parse_rule_block(block: str) -> list[dict[str, Any]]:
    normalized = block.strip()
    fence_match = FENCED_BLOCK_RE.search(normalized)
    if fence_match:
        normalized = fence_match.group("body").strip()

    data: Any = None
    try:
        data = json.loads(normalized)
    except json.JSONDecodeError:
        try:
            data = yaml.safe_load(normalized)
        except yaml.YAMLError:
            data = None

    if isinstance(data, dict):
        if any(key in data for key in ("relationId", "relation_id")):
            return [data]
        nested = data.get("relations") or data.get("rules") or []
        return [item for item in nested if isinstance(item, dict)] if isinstance(nested, list) else []
    if isinstance(data, list):
        return [item for item in data if isinstance(item, dict)]
    return []


def _parse_relation(raw: object, *, source_form_id: str) -> ParsedFormRelation | None:
    if not isinstance(raw, dict):
        return None

    relation_id = _as_nonempty_string(raw.get("relationId") or raw.get("relation_id"))
    target_form_id = _as_nonempty_string(
        raw.get("targetFormId") or raw.get("target_form_id") or raw.get("linkedFormId")
    )
    target_form_name = _as_nonempty_string(
        raw.get("targetFormName") or raw.get("target_form_name") or raw.get("linkedFormName")
    )
    trigger_fields = _as_string_tuple(raw.get("triggerFields") or raw.get("trigger_fields"))
    rules = _parse_rules(raw)
    current_fields = _as_string_tuple(raw.get("currentFormFields") or raw.get("current_form_fields"))
    target_fields = _as_string_tuple(
        raw.get("linkedFormFields")
        or raw.get("linked_form_fields")
        or raw.get("targetFormFields")
        or raw.get("target_form_fields")
    )

    if not relation_id or not target_form_id or not target_form_name or not trigger_fields or not rules:
        return None

    return ParsedFormRelation(
        relation_id=relation_id,
        source_form_id=_as_nonempty_string(raw.get("sourceFormId") or raw.get("source_form_id")) or source_form_id,
        target_form_id=target_form_id,
        target_form_name=target_form_name,
        description=_as_nonempty_string(raw.get("description") or raw.get("relationReason") or raw.get("relation_reason")),
        relation_type=_as_nonempty_string(
            raw.get("relationType")
            or raw.get("relation_type")
            or "业务联动"
        ),
        trigger_fields=trigger_fields,
        rules=rules,
        current_fields=current_fields,
        target_fields=target_fields,
        field_mappings=_parse_field_mappings(raw.get("fieldMappings") or raw.get("field_mappings")),
        join_fields=_parse_join_fields(raw.get("joinFields") or raw.get("join_fields")),
        history_enabled=_as_bool(raw.get("historyEnabled") if "historyEnabled" in raw else raw.get("history_enabled"), True),
        history_limit=max(0, min(5, _as_int(raw.get("historyLimit") or raw.get("history_limit"), 1))),
    )


def _parse_rules(raw: object) -> tuple[ParsedRelationRule, ...]:
    if isinstance(raw, dict) and "rules" not in raw:
        return _rules_from_flat_relation(raw)
    if isinstance(raw, dict):
        raw = raw.get("rules")
    if not isinstance(raw, list):
        return ()

    rules: list[ParsedRelationRule] = []
    for index, item in enumerate(raw, 1):
        if isinstance(item, str):
            rule_text = item.strip()
            if rule_text:
                rules.append(ParsedRelationRule(rule_id=f"rule_{index}", description=rule_text))
            continue
        if not isinstance(item, dict):
            continue
        rule_id = _as_nonempty_string(item.get("ruleId") or item.get("rule_id")) or f"rule_{index}"
        description = _as_nonempty_string(item.get("rule") or item.get("description"))
        if not description:
            continue
        rules.append(
            ParsedRelationRule(
                rule_id=rule_id,
                description=description,
                target_query=_as_nonempty_string(item.get("targetQuery") or item.get("target_query")),
            )
        )
    return tuple(rules)


def _rules_from_flat_relation(raw: dict[str, Any]) -> tuple[ParsedRelationRule, ...]:
    relation_id = _as_nonempty_string(raw.get("relationId") or raw.get("relation_id")) or "relation"
    relation_type = _as_nonempty_string(raw.get("relationType") or raw.get("relation_type"))
    description = _as_nonempty_string(raw.get("description"))
    current_fields = _as_string_tuple(raw.get("currentFormFields") or raw.get("current_form_fields"))
    linked_fields = _as_string_tuple(raw.get("linkedFormFields") or raw.get("linked_form_fields"))
    query_hints = _as_string_tuple(raw.get("queryHints") or raw.get("query_hints"))

    rule_parts = [description]
    if current_fields:
        rule_parts.append(f"当前表单相关字段：{'、'.join(current_fields)}。")
    if linked_fields:
        rule_parts.append(f"联动表单相关字段：{'、'.join(linked_fields)}。")

    description_text = " ".join(part for part in rule_parts if part).strip()
    if not description_text:
        return ()
    target_terms = [*linked_fields, *query_hints, *current_fields]
    return (
        ParsedRelationRule(
            rule_id=relation_type or relation_id,
            description=description_text,
            target_query=" ".join(target_terms),
        ),
    )


def _parse_join_fields(raw: object) -> tuple[ParsedJoinField, ...]:
    if not isinstance(raw, list):
        return ()

    fields: list[ParsedJoinField] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        current_field = _as_nonempty_string(item.get("currentField") or item.get("current_field"))
        target_field = _as_nonempty_string(item.get("targetField") or item.get("target_field"))
        if current_field and target_field:
            fields.append(ParsedJoinField(current_field=current_field, target_field=target_field))
    return tuple(fields)


def _parse_field_mappings(raw: object) -> tuple[ParsedFieldMapping, ...]:
    if not isinstance(raw, list):
        return ()

    mappings: list[ParsedFieldMapping] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        current_field = _as_nonempty_string(
            item.get("currentField")
            or item.get("current_field")
            or item.get("sourceField")
            or item.get("source_field")
        )
        target_field = _as_nonempty_string(
            item.get("targetField")
            or item.get("target_field")
            or item.get("linkedField")
            or item.get("linked_field")
        )
        if current_field and target_field:
            mappings.append(
                ParsedFieldMapping(
                    current_field=current_field,
                    target_field=target_field,
                    relation=_as_nonempty_string(item.get("relation") or item.get("description")),
                )
            )
    return tuple(mappings)


def _as_string_tuple(value: object) -> tuple[str, ...]:
    if isinstance(value, str):
        items = re.split(r"[,，;；、\n]+", value)
    elif isinstance(value, list):
        items = [str(item) for item in value]
    else:
        return ()
    return tuple(item.strip() for item in items if item.strip())


def _as_nonempty_string(value: object) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _as_bool(value: object, default: bool) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return default
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in {"true", "1", "yes", "on"}:
            return True
        if normalized in {"false", "0", "no", "off"}:
            return False
    return default


def _as_int(value: object, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default
