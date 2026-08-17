import json
import logging
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

from app.rag.service import AssistService
from app.schemas import (
    AddFormSopRequest,
    AddFormSopResponse,
    AssistRequest,
    AssistResponse,
    SopDocumentChunk,
    SopDocumentResponse,
)


app = FastAPI(
    title="Knowledge Deduction Backend",
    description="MVP API for SOP-based form filling assistance.",
    version="0.1.0",
)

BACKEND_DIR = Path(__file__).resolve().parents[1]
ASSIST_LOG_PATH = BACKEND_DIR / "assist_requests.jsonl"
ASSIST_LOGGER = logging.getLogger("knowledge_deduction.assist_request")
if not ASSIST_LOGGER.handlers:
    ASSIST_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    handler = logging.FileHandler(ASSIST_LOG_PATH, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(message)s"))
    ASSIST_LOGGER.addHandler(handler)
    ASSIST_LOGGER.setLevel(logging.INFO)
    ASSIST_LOGGER.propagate = False

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

assist_service = AssistService()


@app.get("/health")
def health() -> dict[str, object]:
    ragflow_config = assist_service.ragflow_client.config
    return {
        "status": "ok",
        "ragflowEnabled": assist_service.ragflow_client.enabled,
        "ragflowBaseUrl": ragflow_config.base_url if ragflow_config else "",
        "ragflowDatasetIds": ragflow_config.dataset_ids if ragflow_config else [],
        "ragflowDocumentIds": ragflow_config.document_ids if ragflow_config else [],
        "llmEnabled": assist_service.llm_client.enabled,
        "llmBaseUrl": assist_service.llm_client.base_url,
        "llmModel": assist_service.llm_client.model,
        "forms": [
            {
                "formId": form_id,
                "formName": assist_service.sop_configs[form_id].form_name,
                "sopSource": assist_service.sop_configs[form_id].path.name,
                "chunkCount": len(chunks),
            }
            for form_id, chunks in assist_service.chunks_by_form.items()
        ],
    }


@app.post("/api/assist", response_model=AssistResponse)
def assist(payload: AssistRequest) -> AssistResponse:
    _log_assist_request(payload)
    return assist_service.assist(payload)


@app.post("/api/assist/stream")
def assist_stream(payload: AssistRequest) -> StreamingResponse:
    """Stream assist progress and model output as server-sent events."""
    _log_assist_request(payload)

    def event_stream():
        try:
            for event in assist_service.stream_assist(payload):
                yield _encode_sse_event(event)
        except Exception as error:
            # Keep the stream parseable even when an unexpected backend error
            # occurs after the response headers have already been sent.
            yield _encode_sse_event(
                {
                    "type": "error",
                    "message": str(error) or "流式生成失败",
                }
            )

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.post("/api/forms/sops", response_model=AddFormSopResponse, status_code=201)
def add_form_sop(payload: AddFormSopRequest) -> AddFormSopResponse:
    try:
        config = assist_service.register_form_sop(
            form_id=payload.formId,
            form_name=payload.formName,
            sop_markdown=payload.sopMarkdown,
            relation_enabled=payload.relationEnabled,
            overwrite=payload.overwrite,
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error

    return AddFormSopResponse(
        formId=config.form_id,
        formName=config.form_name,
        sopSource=config.path.name,
        chunkCount=len(assist_service.get_chunks(config.form_id)),
        relationEnabled=config.relation_enabled,
    )


@app.get("/api/forms/sops")
def list_form_sops() -> list[dict[str, object]]:
    return [
        {
            "formId": form_id,
            "formName": config.form_name,
            "sopSource": config.path.name,
            "chunkCount": len(assist_service.chunks_by_form.get(form_id, [])),
            "relationEnabled": config.relation_enabled,
        }
        for form_id, config in assist_service.sop_configs.items()
        if form_id in assist_service.chunks_by_form
    ]


@app.get("/api/sop", response_model=SopDocumentResponse)
def sop_document(formId: str = "contract-management") -> SopDocumentResponse:
    config = assist_service.get_sop_config(formId)
    chunks = [
        SopDocumentChunk(
            id=chunk.id,
            title=chunk.title,
            source=chunk.source,
            level=chunk.level,
            content=chunk.content,
        )
        for chunk in assist_service.get_chunks(formId)
    ]
    source = chunks[0].source if chunks else config.path.name
    return SopDocumentResponse(
        formId=config.form_id,
        formName=config.form_name,
        source=source,
        chunks=chunks,
    )


def _log_assist_request(payload: AssistRequest) -> None:
    try:
        record = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "formId": payload.formId,
            "formName": payload.formName,
            "fieldName": payload.fieldName,
            "selectedText": payload.selectedText,
            "workflowNode": payload.workflowNode,
            "contextKind": payload.contextKind,
            "contextConfidence": payload.contextConfidence,
            "formData": payload.formData,
        }
        ASSIST_LOGGER.info(json.dumps(record, ensure_ascii=False, default=str))
    except Exception:
        # Never let debug logging break the assist flow.
        ASSIST_LOGGER.exception("Failed to write assist request log")


def _encode_sse_event(event: dict[str, object]) -> str:
    event_type = str(event.get("type") or "message")
    payload = json.dumps(event, ensure_ascii=False, default=str)
    return f"event: {event_type}\ndata: {payload}\n\n"
