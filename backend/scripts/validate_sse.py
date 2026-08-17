from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient

from app import main
from app.rag.service import AssistService


class FakeLlmClient:
    enabled = True
    base_url = "mock://llm"
    model = "mock"

    def stream_json_or_text(self, _system_prompt: str, _user_prompt: str):
        content = (
            '{"fillLogic":"请填写业务对象名称。",'
            '"warnings":["提交前核对名称一致性"],"confidence":0.82}'
        )
        for part in (content[:18], content[18:43], content[43:]):
            yield part


class DisabledRagflowClient:
    enabled = False
    config = None


class DisabledLlmClient:
    enabled = False
    base_url = ""
    model = ""


def _request_payload():
    return {
        "selectedText": "合同名称",
        "formId": "contract-management",
        "fieldName": "合同名称",
        "formName": "合同管理流程表",
        "workflowNode": "合同发起",
        "formData": {},
    }


def main_check() -> int:
    service = AssistService()
    service.ragflow_client = DisabledRagflowClient()
    service.llm_client = FakeLlmClient()
    main.assist_service = service
    response = TestClient(main.app).post(
        "/api/assist/stream",
        json=_request_payload(),
    )
    if response.status_code != 200:
        print(f"FAIL unexpected status={response.status_code}")
        return 1
    for event_type in ("status", "context", "preview", "done"):
        if f"event: {event_type}" not in response.text:
            print(f"FAIL missing event={event_type}")
            return 1
    done_lines = [
        line[6:]
        for line in response.text.splitlines()
        if line.startswith("data:") and '"type": "done"' in line
    ]
    if not done_lines:
        print("FAIL missing done payload")
        return 1
    result = json.loads(done_lines[-1])["response"]
    if result["generationProvider"] not in {"llm", "llm_direct"}:
        print(f"FAIL unexpected provider={result['generationProvider']}")
        return 1

    fallback_service = AssistService()
    fallback_service.ragflow_client = DisabledRagflowClient()
    fallback_service.llm_client = DisabledLlmClient()
    main.assist_service = fallback_service
    fallback_response = TestClient(main.app).post(
        "/api/assist/stream",
        json=_request_payload(),
    )
    if fallback_response.status_code != 200 or "event: done" not in fallback_response.text:
        print("FAIL disabled LLM stream should still return done")
        return 1
    fallback_done = [
        line[6:]
        for line in fallback_response.text.splitlines()
        if line.startswith("data:") and '"type": "done"' in line
    ]
    if not fallback_done:
        print("FAIL disabled LLM stream missing done payload")
        return 1
    fallback_result = json.loads(fallback_done[-1])["response"]
    if fallback_result["generationProvider"] != "rule":
        print(f"FAIL unexpected fallback provider={fallback_result['generationProvider']}")
        return 1
    print("PASS SSE validation")
    return 0


if __name__ == "__main__":
    raise SystemExit(main_check())
