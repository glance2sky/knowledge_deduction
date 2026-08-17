from pathlib import Path
from typing import Any
import json
import re

from app.schemas import AssistRequest, HistoricalFormRecord


BASE_DIR = Path(__file__).resolve().parents[2]
FORM_HISTORY_DIR = BASE_DIR / "data" / "form_history"


def load_historical_form_records(
    payload: AssistRequest,
    *,
    limit: int = 2,
) -> list[HistoricalFormRecord]:
    """Load the most relevant examples from the current form's local history."""
    if payload.contextKind == "web-text" or payload.formId == "generic-webpage":
        return []

    path = FORM_HISTORY_DIR / f"{payload.formId}.json"
    if not path.exists():
        return []
    try:
        raw_records = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    if not isinstance(raw_records, list):
        return []

    scored = [
        (_score_record(record, payload), record)
        for record in raw_records
        if isinstance(record, dict)
    ]
    scored.sort(
        key=lambda item: (item[0], str(item[1].get("submittedAt", ""))),
        reverse=True,
    )
    # Every demo record contains the form fields, so the field-aware score is
    # sufficient to keep examples useful without introducing vector search.
    selected = [item for item in scored if item[0] > 0][:limit]
    if not selected:
        # A broad selection such as a section title may not match a single
        # field name; still show recent same-form examples in the card.
        selected = scored[:limit]
    return [
        HistoricalFormRecord(
            formId=str(record.get("formId") or payload.formId),
            formName=str(record.get("formName") or payload.formName),
            recordId=str(record.get("recordId") or ""),
            displayName=str(record.get("displayName") or record.get("recordId") or ""),
            submittedAt=str(record.get("submittedAt") or ""),
            data=dict(record.get("data") or {}),
        )
        for _, record in selected
    ]


def format_historical_form_context(records: list[HistoricalFormRecord]) -> str:
    if not records:
        return "当前表单暂无可展示的历史填写案例。"

    lines = [
        "当前表单历史填写案例（仅用于帮助用户理解常见填法，不代表强制制度）："
    ]
    for index, record in enumerate(records, 1):
        lines.append(
            f"[{index}] 记录={record.displayName}；提交时间={record.submittedAt}；"
            f"字段={_format_record_data(record.data)}"
        )
    return "\n".join(lines)


def _score_record(record: dict[str, Any], payload: AssistRequest) -> int:
    data = dict(record.get("data") or {})
    field_name = _normalize(payload.fieldName)
    selected_text = _normalize(payload.selectedText)
    score = 0

    for key, value in data.items():
        normalized_key = _normalize(key)
        if field_name and (field_name == normalized_key or field_name in normalized_key):
            score += 10
        elif selected_text and (
            selected_text == normalized_key
            or selected_text in normalized_key
            or normalized_key in selected_text
        ):
            score += 7

        value_text = _normalize(value)
        if field_name and field_name in value_text:
            score += 2
        if selected_text and len(selected_text) >= 2 and selected_text in value_text:
            score += 2

    visible_values = " ".join(
        _normalize(value) for value in payload.formData.values() if _normalize(value)
    )
    record_text = " ".join(
        _normalize(value) for value in data.values() if _normalize(value)
    )
    for token in _candidate_tokens(visible_values):
        if token in record_text:
            score += 2
    return score


def _format_record_data(data: dict[str, Any], max_items: int = 8) -> str:
    items: list[str] = []
    for key, value in data.items():
        text = _normalize(value)
        if not text:
            continue
        items.append(f"{key}={text}")
        if len(items) >= max_items:
            break
    return "；".join(items)


def _candidate_tokens(text: str) -> set[str]:
    return {
        token
        for token in re.split(r"[，,。；;、（）()\[\]【】\s]+", text)
        if len(token) >= 3
    }


def _normalize(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, (list, tuple)):
        return "、".join(_normalize(item) for item in value if _normalize(item))
    if isinstance(value, dict):
        return "；".join(
            f"{key}:{_normalize(item)}"
            for key, item in value.items()
            if _normalize(item)
        )
    return str(value).strip().replace("\n", " ")
