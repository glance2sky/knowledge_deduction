from pathlib import Path
import json
import sys


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.rag.service import AssistService  # noqa: E402
from app.schemas import AssistRequest  # noqa: E402


class MockLlmClient:
    enabled = True
    base_url = "mock://llm"
    model = "mock"

    def __init__(self) -> None:
        self.response: dict | str | None = {
            "fillLogic": "模拟 LLM 返回的填写建议。",
            "warnings": ["模拟 LLM 返回的注意事项。"],
            "confidence": 0.4,
        }

    def generate_json_or_text(self, *_args, **_kwargs):
        return self.response


def main() -> int:
    failures: list[str] = []
    service = AssistService()
    mock_llm = MockLlmClient()
    service.llm_client = mock_llm

    generic_response = service.assist(
        AssistRequest(
            selectedText="保存",
            formId="generic-webpage",
            fieldName="网页划选内容",
            formName="某业务系统页面",
            workflowNode="当前页面",
            contextKind="web-text",
            contextConfidence=0.25,
        )
    )
    if generic_response.sourceChunks:
        failures.append("generic-webpage should not return SOP source chunks")
    if generic_response.generationProvider not in {"llm_direct", "llm_direct_text", "llm_direct_failed", "rule"}:
        failures.append(f"unexpected generic generationProvider={generic_response.generationProvider}")

    mock_llm.response = "这是一段非 JSON 的模型回答。"
    text_response = service.assist(
        AssistRequest(
            selectedText="页面设置",
            formId="generic-webpage",
            fieldName="网页划选内容",
            formName="某业务系统页面",
            workflowNode="当前页面",
            contextKind="web-text",
            contextConfidence=0.25,
        )
    )
    if text_response.generationProvider != "llm_direct_text":
        failures.append(f"non-json LLM output should become llm_direct_text, got {text_response.generationProvider}")
    if "非 JSON" not in json.dumps(text_response.model_dump(), ensure_ascii=False):
        failures.append("non-json LLM output was not preserved in response")

    mock_llm.response = {
        "fillLogic": "报价单字段解释示例。",
        "warnings": ["未在 SOP 中检索到明确依据，该建议由 LLM 基于页面上下文生成。"],
        "confidence": 0.3,
    }
    real_jdy_response = service.assist(
        AssistRequest(
            selectedText="未知字段",
            formId="unknown-real-jdy-form",
            fieldName="未知字段",
            formName="未知真实简道云表单",
            workflowNode="当前页面",
            formData={},
            contextKind="form-field",
            contextConfidence=0.9,
        )
    )
    if real_jdy_response.sourceChunks:
        failures.append("unknown real Jiandaoyun formId should not fall back to demo SOP chunks")
    if real_jdy_response.generationProvider != "llm_direct":
        failures.append(f"unknown real Jiandaoyun formId should use llm_direct, got {real_jdy_response.generationProvider}")

    for failure in failures:
        print(f"FAIL {failure}")
    if failures:
        return 1
    print("PASS resilience checks")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
