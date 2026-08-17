from pathlib import Path
import json
import sys


ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = ROOT.parent
sys.path.insert(0, str(ROOT))

from app.rag.service import AssistService  # noqa: E402
from app.schemas import AssistRequest  # noqa: E402


def main() -> int:
    service = AssistService()
    test_cases_path = ROOT / "data" / "test_cases.json"
    cases = json.loads(test_cases_path.read_text(encoding="utf-8"))

    failed = 0
    for case in cases:
        response = service.assist(
            AssistRequest(
                selectedText=case["selectedText"],
                formId=case.get("formId", "contract-management"),
                fieldName=case["fieldName"],
                formName=case["formName"],
                workflowNode=case["workflowNode"],
                formData=case.get("formData", {}),
            )
        )
        text = json.dumps(response.model_dump(), ensure_ascii=False)
        missing = [
            item
            for item in case["expectedContains"]
            if not contains_expected_item(item, text, response, service)
        ]
        status = "PASS" if not missing else "FAIL"
        print(f"{status} {case['id']} confidence={response.confidence} missing={missing}")
        if missing:
            failed += 1

    return 1 if failed else 0


def contains_expected_item(item: str, text: str, response, service: AssistService) -> bool:
    if item == "填写逻辑":
        return bool(response.fillLogic)
    if item == "注意事项":
        return bool(response.warnings)
    if item == "来源":
        return bool(response.sourceChunks)
    if item in {"暂无明确规定", "常规业务逻辑"} and response.generationProvider in {"llm_direct", "llm_direct_failed"}:
        return service.llm_client.enabled and not response.sourceChunks
    return item in text


if __name__ == "__main__":
    raise SystemExit(main())
