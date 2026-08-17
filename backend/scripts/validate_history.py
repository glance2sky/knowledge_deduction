from pathlib import Path
import json
import sys


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.rag.service import AssistService  # noqa: E402
from app.schemas import AssistRequest  # noqa: E402


class CapturingLlmClient:
    enabled = True
    base_url = "mock://llm"
    model = "mock"

    def __init__(self) -> None:
        self.prompts: list[str] = []

    def generate_json_or_text(self, _system_prompt: str, user_prompt: str):
        self.prompts.append(user_prompt)
        return {
            "fillLogic": "可以参考历史案例中的客户、数量和金额填写方式，再结合当前业务实际填写。",
            "warnings": ["历史案例仅供参考，不能直接复制具体客户或金额。"],
            "confidence": 0.86,
        }


def main() -> int:
    service = AssistService()
    llm = CapturingLlmClient()
    service.llm_client = llm

    response = service.assist(
        AssistRequest(
            selectedText="客户名称",
            formId="6419d471ac5fd100089e0324",
            fieldName="客户名称",
            formName="报价单",
            workflowNode="报价发起",
            formData={"报价日期": "2026-08-10"},
            contextKind="form-field",
            contextConfidence=0.95,
        )
    )
    if len(response.historicalFormRecords) < 2:
        print("FAIL current form history records were not returned")
        return 1
    if response.historicalFormRecords[0].formId != "6419d471ac5fd100089e0324":
        print("FAIL history record formId is not isolated to current form")
        return 1
    if not llm.prompts or "当前表单历史填写案例" not in llm.prompts[0]:
        print("FAIL historical records were not included in the LLM prompt")
        return 1
    if "QT-20260805-001" not in llm.prompts[0]:
        print("FAIL expected quotation example was not included in the LLM prompt")
        return 1

    broad_response = service.assist(
        AssistRequest(
            selectedText="报价单明细请选择产品",
            formId="6419d471ac5fd100089e0324",
            fieldName="报价单明细",
            formName="报价单",
            workflowNode="报价发起",
            formData={},
            contextKind="form-field",
            contextConfidence=0.9,
        )
    )
    if not broad_response.historicalFormRecords:
        print("FAIL broad section selection should fall back to recent examples")
        return 1

    if json.dumps(response.model_dump(), ensure_ascii=False).find("historicalFormRecords") < 0:
        print("FAIL response serialization omitted historicalFormRecords")
        return 1
    print("PASS history validation")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
