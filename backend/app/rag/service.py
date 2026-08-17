from pathlib import Path
import re
import json
from dataclasses import dataclass
from collections.abc import Iterator

from app.rag.loader import SopChunk, load_sop_chunks
from app.rag.retriever import RetrievalResult
from app.rag.llm_client import LlmClient, parse_json_or_text_content
from app.rag.cross_form_parser import parse_cross_form_rules
from app.rag.prompts import (
    ASSIST_SYSTEM_PROMPT,
    DIRECT_ASSIST_SYSTEM_PROMPT,
    build_direct_llm_user_prompt,
    build_llm_user_prompt,
)
from app.rag.query_builder import build_assist_query
from app.rag.ragflow_client import RagflowClient
from app.rag.relation_config import build_cross_form_context_from_sop, format_cross_form_context
from app.rag.history_records import (
    format_historical_form_context,
    load_historical_form_records,
)
from app.rag.retriever import UNKNOWN_FALLBACK, build_query_terms, is_confident, retrieve_chunks
from app.schemas import (
    AssistRequest,
    AssistResponse,
    CrossFormRule,
    HistoricalFormRecord,
    RelatedFormRecord,
    SourceChunk,
)


BASE_DIR = Path(__file__).resolve().parents[2]
SOP_DIR = BASE_DIR / "data" / "sop"
FORM_REGISTRY_PATH = BASE_DIR / "data" / "form_registry.json"
DEFAULT_FORM_ID = "contract-management"
_UNSET_LLM_RESULT = object()


@dataclass(frozen=True)
class SopConfig:
    form_id: str
    form_name: str
    path: Path
    relation_enabled: bool = True


SOP_CONFIGS: dict[str, SopConfig] = {
    "contract-management": SopConfig(
        form_id="contract-management",
        form_name="合同管理流程表",
        path=SOP_DIR / "contract-management-sop.md",
    ),
    "expense-reimbursement": SopConfig(
        form_id="expense-reimbursement",
        form_name="费用报销流程表",
        path=SOP_DIR / "expense-reimbursement-sop.md",
    ),
    "6419d471ac5fd100089e0324": SopConfig(
        form_id="6419d471ac5fd100089e0324",
        form_name="报价单",
        path=SOP_DIR / "jiandaoyun-sales-quotation-sop.md",
    ),
    "6419d478b9b91b00091e4d73": SopConfig(
        form_id="6419d478b9b91b00091e4d73",
        form_name="销售订单",
        path=SOP_DIR / "jiandaoyun-sales-order-sop.md",
    ),
    "641a9e888e9ebe00082c3b0d": SopConfig(
        form_id="641a9e888e9ebe00082c3b0d",
        form_name="销售出库",
        path=SOP_DIR / "jiandaoyun-sales-outbound-sop.md",
    ),
    "641a9cb96dcaf10008694bc0": SopConfig(
        form_id="641a9cb96dcaf10008694bc0",
        form_name="销售退货",
        path=SOP_DIR / "jiandaoyun-sales-return-sop.md",
    ),
    "64338089a08d7e00089bfcb8": SopConfig(
        form_id="64338089a08d7e00089bfcb8",
        form_name="销售换货",
        path=SOP_DIR / "jiandaoyun-sales-exchange-sop.md",
    ),
}


class AssistService:
    def __init__(self, sop_configs: dict[str, SopConfig] = SOP_CONFIGS) -> None:
        self.sop_configs = dict(sop_configs)
        self._load_dynamic_form_configs()
        self.chunks_by_form = {
            form_id: load_sop_chunks(config.path)
            for form_id, config in self.sop_configs.items()
            if config.path.exists()
        }
        self.ragflow_client = RagflowClient()
        self.llm_client = LlmClient()

    def _load_dynamic_form_configs(self) -> None:
        if not FORM_REGISTRY_PATH.exists():
            return
        try:
            records = json.loads(FORM_REGISTRY_PATH.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return
        if not isinstance(records, list):
            return

        for record in records:
            if not isinstance(record, dict):
                continue
            form_id = str(record.get("formId") or "").strip()
            form_name = str(record.get("formName") or "").strip()
            source = str(record.get("sopSource") or "").strip()
            if not form_id or not form_name or not source:
                continue
            path = (SOP_DIR / source).resolve()
            if path.parent != SOP_DIR.resolve() or not path.exists():
                continue
            self.sop_configs[form_id] = SopConfig(
                form_id=form_id,
                form_name=form_name,
                path=path,
                relation_enabled=bool(record.get("relationEnabled", False)),
            )

    def register_form_sop(
        self,
        *,
        form_id: str,
        form_name: str,
        sop_markdown: str,
        relation_enabled: bool = False,
        overwrite: bool = False,
    ) -> SopConfig:
        normalized_form_id = form_id.strip()
        normalized_form_name = form_name.strip()
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}", normalized_form_id):
            raise ValueError("formId 只能包含字母、数字、下划线和短横线，长度不超过 128。")
        if not normalized_form_name:
            raise ValueError("formName 不能为空。")
        if not sop_markdown.strip():
            raise ValueError("sopMarkdown 不能为空。")
        if normalized_form_id in SOP_CONFIGS:
            raise ValueError("内置表单不允许通过该接口覆盖，请直接修改项目配置。")
        if normalized_form_id in self.sop_configs and not overwrite:
            raise ValueError("该动态表单已存在，请设置 overwrite=true 后覆盖。")

        SOP_DIR.mkdir(parents=True, exist_ok=True)
        source_name = f"custom-{normalized_form_id}.md"
        path = SOP_DIR / source_name
        path.write_text(sop_markdown.strip() + "\n", encoding="utf-8")
        config = SopConfig(
            form_id=normalized_form_id,
            form_name=normalized_form_name,
            path=path,
            relation_enabled=relation_enabled,
        )
        self.sop_configs[normalized_form_id] = config
        self.chunks_by_form[normalized_form_id] = load_sop_chunks(path)
        self._persist_dynamic_form_config(config)
        return config

    def _persist_dynamic_form_config(self, config: SopConfig) -> None:
        records: list[dict[str, object]] = []
        if FORM_REGISTRY_PATH.exists():
            try:
                existing = json.loads(FORM_REGISTRY_PATH.read_text(encoding="utf-8"))
                if isinstance(existing, list):
                    records = [item for item in existing if isinstance(item, dict)]
            except (OSError, json.JSONDecodeError):
                records = []

        records = [
            item for item in records
            if str(item.get("formId") or "").strip() != config.form_id
        ]
        records.append(
            {
                "formId": config.form_id,
                "formName": config.form_name,
                "sopSource": config.path.name,
                "relationEnabled": config.relation_enabled,
            }
        )
        FORM_REGISTRY_PATH.parent.mkdir(parents=True, exist_ok=True)
        temp_path = FORM_REGISTRY_PATH.with_suffix(".json.tmp")
        temp_path.write_text(
            json.dumps(records, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        temp_path.replace(FORM_REGISTRY_PATH)

    def resolve_form_id(self, form_id: str | None) -> str:
        if form_id and form_id in self.chunks_by_form:
            return form_id
        return DEFAULT_FORM_ID

    def has_local_sop(self, form_id: str | None) -> bool:
        return bool(form_id and form_id in self.chunks_by_form)

    def get_sop_config(self, form_id: str | None) -> SopConfig:
        resolved_form_id = self.resolve_form_id(form_id)
        return self.sop_configs[resolved_form_id]

    def get_chunks(self, form_id: str | None) -> list[SopChunk]:
        return self.chunks_by_form.get(self.resolve_form_id(form_id), [])

    def _read_sop_markdown(self, form_id: str | None) -> str:
        if not form_id:
            return ""
        config = self.sop_configs.get(form_id)
        if not config or not config.path.exists():
            return ""
        return config.path.read_text(encoding="utf-8")

    def _retrieve_related_sop_chunks(
        self,
        payload: AssistRequest,
        cross_form_rules: list[CrossFormRule],
        *,
        current_sop_markdown: str,
    ) -> list[SourceChunk]:
        if not cross_form_rules:
            return []

        chunks: list[SourceChunk] = []
        seen_chunk_ids: set[str] = set()
        target_queries = _target_queries_by_rule(
            current_sop_markdown,
            source_form_id=payload.formId,
        )
        for rule in cross_form_rules:
            target_chunks = self.chunks_by_form.get(rule.targetFormId, [])
            if not target_chunks:
                continue
            configured_query = target_queries.get((rule.relationId, rule.ruleId), ())
            results = _retrieve_related_results(
                target_chunks,
                payload=payload,
                rule=rule,
                configured_queries=configured_query,
            )
            for result in results:
                if result.score < 3.0 or result.chunk.id in seen_chunk_ids:
                    continue
                seen_chunk_ids.add(result.chunk.id)
                chunks.append(
                    SourceChunk(
                        id=result.chunk.id,
                        title=result.chunk.title,
                        source=result.chunk.source,
                        score=result.score,
                        content=_compact_content(result.chunk, max_chars=360),
                        formId=rule.targetFormId,
                    )
                )
                if len(chunks) >= 4:
                    return chunks
        return chunks

    def assist(self, payload: AssistRequest) -> AssistResponse:
        query, _current_sop_markdown, cross_form_rules, related_form_records, historical_form_records, related_sop_chunks = (
            self._prepare_assist_context(payload)
        )
        if payload.formId == "generic-webpage" or payload.contextKind == "web-text":
            return self._assist_without_sop_evidence(
                payload,
                query,
                cross_form_rules=cross_form_rules,
                related_form_records=related_form_records,
                historical_form_records=historical_form_records,
                related_sop_chunks=related_sop_chunks,
            )
        if not self.has_local_sop(payload.formId):
            return self._assist_without_sop_evidence(
                payload,
                query,
                cross_form_rules=cross_form_rules,
                related_form_records=related_form_records,
                historical_form_records=historical_form_records,
                related_sop_chunks=related_sop_chunks,
            )
        if self.ragflow_client.enabled:
            try:
                ragflow_chunks = self.ragflow_client.retrieve(query)
                ragflow_chunks = _rerank_source_chunks(
                    ragflow_chunks,
                    payload.selectedText,
                    payload.fieldName,
                )
                if _ragflow_chunks_are_supported(ragflow_chunks, payload):
                    return self._assist_with_chunks(
                        payload=payload,
                        query=query,
                        source_chunks=ragflow_chunks,
                        retrieval_provider="ragflow",
                        cross_form_rules=cross_form_rules,
                        related_form_records=related_form_records,
                        historical_form_records=historical_form_records,
                        related_sop_chunks=related_sop_chunks,
                    )
            except RuntimeError:
                # Keep the demo usable when RAGFlow is unavailable or misconfigured.
                pass

        return self._assist_with_local_retrieval(
            payload,
            query,
            cross_form_rules=cross_form_rules,
            related_form_records=related_form_records,
            historical_form_records=historical_form_records,
            related_sop_chunks=related_sop_chunks,
        )

    def stream_assist(self, payload: AssistRequest) -> Iterator[dict[str, object]]:
        """Yield progress, token and final response events for SSE clients."""
        yield {"type": "status", "stage": "query", "message": "正在构造语义化查询。"}
        query, _current_sop_markdown, cross_form_rules, related_form_records, historical_form_records, related_sop_chunks = (
            self._prepare_assist_context(payload)
        )
        yield {"type": "status", "stage": "query", "message": "已构造语义化查询。"}

        if payload.formId == "generic-webpage" or payload.contextKind == "web-text":
            yield {"type": "status", "stage": "context", "message": "识别为网页文本，跳过当前表单 SOP 检索。"}
            yield {
                "type": "context",
                "stage": "context",
                "message": "当前请求没有表单 SOP 证据，将使用保守解释。",
                "sourceChunks": [],
                "crossFormRules": [rule.model_dump() for rule in cross_form_rules],
                "relatedFormRecords": [record.model_dump() for record in related_form_records],
                "historicalFormRecords": [record.model_dump() for record in historical_form_records],
            }
            response = yield from self._stream_without_sop_evidence(
                payload,
                query,
                cross_form_rules=cross_form_rules,
                related_form_records=related_form_records,
                historical_form_records=historical_form_records,
                related_sop_chunks=related_sop_chunks,
            )
            yield {"type": "done", "response": response.model_dump()}
            return

        if not self.has_local_sop(payload.formId):
            yield {"type": "status", "stage": "context", "message": "未找到当前表单 SOP，准备进行保守解释。"}
            yield {
                "type": "context",
                "stage": "context",
                "message": "当前表单没有本地 SOP 证据，将使用保守解释。",
                "sourceChunks": [chunk.model_dump() for chunk in related_sop_chunks],
                "crossFormRules": [rule.model_dump() for rule in cross_form_rules],
                "relatedFormRecords": [record.model_dump() for record in related_form_records],
                "historicalFormRecords": [record.model_dump() for record in historical_form_records],
            }
            response = yield from self._stream_without_sop_evidence(
                payload,
                query,
                cross_form_rules=cross_form_rules,
                related_form_records=related_form_records,
                historical_form_records=historical_form_records,
                related_sop_chunks=related_sop_chunks,
            )
            yield {"type": "done", "response": response.model_dump()}
            return

        source_chunks: list[SourceChunk] = []
        retrieval_provider = "local"
        if self.ragflow_client.enabled:
            try:
                ragflow_chunks = self.ragflow_client.retrieve(query)
                ragflow_chunks = _rerank_source_chunks(
                    ragflow_chunks,
                    payload.selectedText,
                    payload.fieldName,
                )
                if _ragflow_chunks_are_supported(ragflow_chunks, payload):
                    source_chunks = ragflow_chunks
                    retrieval_provider = "ragflow"
            except RuntimeError:
                source_chunks = []

        if not source_chunks:
            results = retrieve_chunks(
                self.get_chunks(payload.formId),
                selected_text=payload.selectedText,
                field_name=payload.fieldName,
                form_name=f"{payload.formName} {query}",
                workflow_node=payload.workflowNode,
            )
            if is_confident(results, payload.selectedText, payload.fieldName):
                source_chunks = [
                    SourceChunk(
                        id=result.chunk.id,
                        title=result.chunk.title,
                        source=result.chunk.source,
                        score=result.score,
                        content=_compact_content(result.chunk),
                        formId=payload.formId,
                    )
                    for result in results
                ]
                retrieval_provider = "local"

        if not source_chunks:
            yield {"type": "status", "stage": "retrieval", "message": "未检索到足够可信的当前表单 SOP 片段。"}
            yield {
                "type": "context",
                "stage": "retrieval",
                "message": "当前没有可引用的当前表单 SOP 片段。",
                "sourceChunks": [chunk.model_dump() for chunk in related_sop_chunks],
                "crossFormRules": [rule.model_dump() for rule in cross_form_rules],
                "relatedFormRecords": [record.model_dump() for record in related_form_records],
                "historicalFormRecords": [record.model_dump() for record in historical_form_records],
            }
            response = yield from self._stream_without_sop_evidence(
                payload,
                query,
                cross_form_rules=cross_form_rules,
                related_form_records=related_form_records,
                historical_form_records=historical_form_records,
                related_sop_chunks=related_sop_chunks,
            )
            yield {"type": "done", "response": response.model_dump()}
            return

        source_chunks = _focus_source_chunks(
            source_chunks,
            payload.selectedText,
            payload.fieldName,
        )
        response_source_chunks = _merge_source_chunks(source_chunks, related_sop_chunks)
        yield {
            "type": "context",
            "stage": "retrieval",
            "message": "已完成当前表单 SOP 检索。",
            "sourceChunks": [chunk.model_dump() for chunk in response_source_chunks],
            "crossFormRules": [rule.model_dump() for rule in cross_form_rules],
            "relatedFormRecords": [record.model_dump() for record in related_form_records],
            "historicalFormRecords": [record.model_dump() for record in historical_form_records],
        }
        response = yield from self._stream_with_chunks(
            payload,
            query,
            source_chunks=source_chunks,
            retrieval_provider=retrieval_provider,
            cross_form_rules=cross_form_rules,
            related_form_records=related_form_records,
            historical_form_records=historical_form_records,
            related_sop_chunks=related_sop_chunks,
        )
        yield {"type": "done", "response": response.model_dump()}

    def _prepare_assist_context(
        self,
        payload: AssistRequest,
    ) -> tuple[
        str,
        str,
        list[CrossFormRule],
        list[RelatedFormRecord],
        list[HistoricalFormRecord],
        list[SourceChunk],
    ]:
        query = build_assist_query(payload)
        current_sop_markdown = self._read_sop_markdown(payload.formId)
        config = self.sop_configs.get(payload.formId)
        if config and config.relation_enabled:
            cross_form_rules, related_form_records = build_cross_form_context_from_sop(
                payload,
                sop_markdown=current_sop_markdown,
                source_form_id=payload.formId,
            )
        else:
            cross_form_rules, related_form_records = [], []
        historical_form_records = load_historical_form_records(payload)
        related_sop_chunks = self._retrieve_related_sop_chunks(
            payload,
            cross_form_rules,
            current_sop_markdown=current_sop_markdown,
        )
        return (
            query,
            current_sop_markdown,
            cross_form_rules,
            related_form_records,
            historical_form_records,
            related_sop_chunks,
        )

    def _stream_with_chunks(
        self,
        payload: AssistRequest,
        query: str,
        *,
        source_chunks: list[SourceChunk],
        retrieval_provider: str,
        cross_form_rules: list[CrossFormRule],
        related_form_records: list[RelatedFormRecord],
        historical_form_records: list[HistoricalFormRecord],
        related_sop_chunks: list[SourceChunk],
    ) -> Iterator[dict[str, object]]:
        yield {"type": "status", "stage": "generation", "message": "正在流式生成填写建议。"}
        if not self.llm_client.enabled:
            return self._assist_with_chunks(
                payload=payload,
                query=query,
                source_chunks=source_chunks,
                retrieval_provider=retrieval_provider,
                cross_form_rules=cross_form_rules,
                related_form_records=related_form_records,
                historical_form_records=historical_form_records,
                related_sop_chunks=related_sop_chunks,
                llm_result_override=None,
            )
            return

        user_prompt = build_llm_user_prompt(
            payload=payload,
            query=query,
            chunks=source_chunks,
            cross_form_context=format_cross_form_context(cross_form_rules, related_form_records),
            historical_form_context=format_historical_form_context(historical_form_records),
            related_sop_chunks=related_sop_chunks,
        )
        accumulated = ""
        emitted_preview_lengths = {"fillLogic": 0, "warnings": 0}
        try:
            for delta in self.llm_client.stream_json_or_text(ASSIST_SYSTEM_PROMPT, user_prompt):
                accumulated += delta
                yield from _build_stream_preview_events(accumulated, emitted_preview_lengths)
            llm_result = parse_json_or_text_content(accumulated)
        except RuntimeError:
            llm_result = None

        return self._assist_with_chunks(
            payload=payload,
            query=query,
            source_chunks=source_chunks,
            retrieval_provider=retrieval_provider,
            cross_form_rules=cross_form_rules,
            related_form_records=related_form_records,
            historical_form_records=historical_form_records,
            related_sop_chunks=related_sop_chunks,
            llm_result_override=llm_result,
        )

    def _stream_without_sop_evidence(
        self,
        payload: AssistRequest,
        query: str,
        *,
        cross_form_rules: list[CrossFormRule],
        related_form_records: list[RelatedFormRecord],
        historical_form_records: list[HistoricalFormRecord],
        related_sop_chunks: list[SourceChunk],
    ) -> Iterator[dict[str, object]]:
        yield {"type": "status", "stage": "generation", "message": "正在流式生成参考解释。"}
        if not self.llm_client.enabled:
            return self._assist_without_sop_evidence(
                payload,
                query,
                cross_form_rules=cross_form_rules,
                related_form_records=related_form_records,
                historical_form_records=historical_form_records,
                related_sop_chunks=related_sop_chunks,
                llm_result_override=None,
            )
            return

        has_related_sop_evidence = bool(related_sop_chunks)
        if has_related_sop_evidence:
            system_prompt = ASSIST_SYSTEM_PROMPT
            user_prompt = build_llm_user_prompt(
                payload=payload,
                query=query,
                chunks=[],
                cross_form_context=format_cross_form_context(cross_form_rules, related_form_records),
                historical_form_context=format_historical_form_context(historical_form_records),
                related_sop_chunks=related_sop_chunks,
            )
        else:
            system_prompt = DIRECT_ASSIST_SYSTEM_PROMPT
            user_prompt = build_direct_llm_user_prompt(
                payload=payload,
                query=query,
                cross_form_context=format_cross_form_context(cross_form_rules, related_form_records),
                historical_form_context=format_historical_form_context(historical_form_records),
                related_sop_chunks=related_sop_chunks,
            )
        accumulated = ""
        emitted_preview_lengths = {"fillLogic": 0, "warnings": 0}
        try:
            for delta in self.llm_client.stream_json_or_text(system_prompt, user_prompt):
                accumulated += delta
                yield from _build_stream_preview_events(accumulated, emitted_preview_lengths)
            llm_result = parse_json_or_text_content(accumulated)
        except RuntimeError:
            llm_result = None

        return self._assist_without_sop_evidence(
            payload,
            query,
            cross_form_rules=cross_form_rules,
            related_form_records=related_form_records,
            historical_form_records=historical_form_records,
            related_sop_chunks=related_sop_chunks,
            llm_result_override=llm_result,
        )

    def _assist_with_local_retrieval(
        self,
        payload: AssistRequest,
        query: str,
        *,
        cross_form_rules: list[CrossFormRule],
        related_form_records: list[RelatedFormRecord],
        historical_form_records: list[HistoricalFormRecord],
        related_sop_chunks: list[SourceChunk],
    ) -> AssistResponse:
        results = retrieve_chunks(
            self.get_chunks(payload.formId),
            selected_text=payload.selectedText,
            field_name=payload.fieldName,
            form_name=f"{payload.formName} {query}",
            workflow_node=payload.workflowNode,
        )

        if not is_confident(results, payload.selectedText, payload.fieldName):
            return self._assist_without_sop_evidence(
                payload,
                query,
                cross_form_rules=cross_form_rules,
                related_form_records=related_form_records,
                historical_form_records=historical_form_records,
                related_sop_chunks=related_sop_chunks,
            )

        source_chunks = [
            SourceChunk(
                id=result.chunk.id,
                title=result.chunk.title,
                source=result.chunk.source,
                score=result.score,
                content=_compact_content(result.chunk),
                formId=payload.formId,
            )
            for result in results
        ]
        return self._assist_with_chunks(
            payload=payload,
            query=query,
            source_chunks=source_chunks,
            retrieval_provider="local",
            cross_form_rules=cross_form_rules,
            related_form_records=related_form_records,
            historical_form_records=historical_form_records,
            related_sop_chunks=related_sop_chunks,
        )

    def _assist_with_chunks(
        self,
        *,
        payload: AssistRequest,
        query: str,
        source_chunks: list[SourceChunk],
        retrieval_provider: str,
        cross_form_rules: list[CrossFormRule],
        related_form_records: list[RelatedFormRecord],
        historical_form_records: list[HistoricalFormRecord],
        related_sop_chunks: list[SourceChunk],
        llm_result_override: object = _UNSET_LLM_RESULT,
    ) -> AssistResponse:
        source_chunks = _focus_source_chunks(
            source_chunks,
            payload.selectedText,
            payload.fieldName,
        )
        response_source_chunks = _merge_source_chunks(source_chunks, related_sop_chunks)
        llm_result = (
            self._generate_with_llm(
                payload,
                query,
                source_chunks,
                cross_form_rules=cross_form_rules,
                related_form_records=related_form_records,
                historical_form_records=historical_form_records,
                related_sop_chunks=related_sop_chunks,
            )
            if llm_result_override is _UNSET_LLM_RESULT
            else llm_result_override
        )
        if llm_result:
            if isinstance(llm_result, str):
                fill_logic = _compact_llm_text(llm_result)
                warnings = [
                    "LLM 未按结构化 JSON 返回，后端已保留原始文本作为解释内容，请结合下方 SOP 来源人工判断。"
                ]
                return AssistResponse(
                    fillLogic=fill_logic,
                    warnings=warnings,
                    sourceChunks=response_source_chunks,
                    crossFormRules=cross_form_rules,
                    relatedFormRecords=related_form_records,
                    historicalFormRecords=historical_form_records,
                    confidence=_confidence_from_scores([chunk.score for chunk in response_source_chunks]),
                    answer=_compose_answer(fill_logic, warnings),
                    query=query,
                    retrievalProvider=retrieval_provider,
                    generationProvider="llm_text",
                )
            fill_logic = _as_text(llm_result.get("fillLogic")) or UNKNOWN_FALLBACK
            warnings = _as_list(llm_result.get("warnings")) or [UNKNOWN_FALLBACK]
            confidence = _as_confidence(llm_result.get("confidence"), source_chunks)
            return AssistResponse(
                fillLogic=fill_logic,
                warnings=warnings,
                sourceChunks=response_source_chunks,
                crossFormRules=cross_form_rules,
                relatedFormRecords=related_form_records,
                historicalFormRecords=historical_form_records,
                confidence=_as_confidence(llm_result.get("confidence"), response_source_chunks),
                answer=_compose_answer(fill_logic, warnings),
                query=query,
                retrievalProvider=retrieval_provider,
                generationProvider="llm",
            )

        primary_content = source_chunks[0].content if source_chunks else ""
        synthetic_chunk = SopChunk(
            id=source_chunks[0].id if source_chunks else "",
            title=source_chunks[0].title if source_chunks else "",
            source=source_chunks[0].source if source_chunks else retrieval_provider,
            level=3,
            content=primary_content,
            keywords=set(),
        )
        fill_logic = _extract_fill_logic(synthetic_chunk)
        warnings = _extract_warnings(synthetic_chunk)

        return AssistResponse(
            fillLogic=fill_logic,
            warnings=warnings,
            sourceChunks=response_source_chunks,
            crossFormRules=cross_form_rules,
            relatedFormRecords=related_form_records,
            historicalFormRecords=historical_form_records,
            confidence=_confidence_from_scores([chunk.score for chunk in response_source_chunks]),
            answer=_compose_answer(fill_logic, warnings),
            query=query,
            retrievalProvider=retrieval_provider,
            generationProvider="rule",
        )

    def _generate_with_llm(
        self,
        payload: AssistRequest,
        query: str,
        source_chunks: list[SourceChunk],
        *,
        cross_form_rules: list[CrossFormRule],
        related_form_records: list[RelatedFormRecord],
        historical_form_records: list[HistoricalFormRecord],
        related_sop_chunks: list[SourceChunk],
    ) -> dict | None:
        if not self.llm_client.enabled:
            return None
        cross_form_context = format_cross_form_context(cross_form_rules, related_form_records)
        user_prompt = build_llm_user_prompt(
            payload=payload,
            query=query,
            chunks=source_chunks,
            cross_form_context=cross_form_context,
            historical_form_context=format_historical_form_context(historical_form_records),
            related_sop_chunks=related_sop_chunks,
        )
        try:
            return self.llm_client.generate_json_or_text(ASSIST_SYSTEM_PROMPT, user_prompt)
        except RuntimeError:
            return None

    def _assist_without_sop_evidence(
        self,
        payload: AssistRequest,
        query: str,
        *,
        cross_form_rules: list[CrossFormRule],
        related_form_records: list[RelatedFormRecord],
        historical_form_records: list[HistoricalFormRecord],
        related_sop_chunks: list[SourceChunk],
        llm_result_override: object = _UNSET_LLM_RESULT,
    ) -> AssistResponse:
        has_related_sop_evidence = bool(related_sop_chunks)
        if llm_result_override is _UNSET_LLM_RESULT:
            if has_related_sop_evidence:
                llm_result = self._generate_with_llm(
                    payload,
                    query,
                    [],
                    cross_form_rules=cross_form_rules,
                    related_form_records=related_form_records,
                    historical_form_records=historical_form_records,
                    related_sop_chunks=related_sop_chunks,
                )
            else:
                llm_result = self._generate_direct_with_llm(
                    payload,
                    query,
                    cross_form_rules=cross_form_rules,
                    related_form_records=related_form_records,
                    historical_form_records=historical_form_records,
                    related_sop_chunks=related_sop_chunks,
                )
        else:
            llm_result = llm_result_override
        if llm_result:
            if isinstance(llm_result, str):
                fill_logic = _compact_llm_text(llm_result)
                warnings = [
                    "LLM 未按结构化 JSON 返回，后端已保留原始文本作为解释内容，请人工判断是否可采纳。"
                ]
                return AssistResponse(
                    fillLogic=fill_logic,
                    warnings=warnings,
                    sourceChunks=[],
                    crossFormRules=cross_form_rules,
                    relatedFormRecords=related_form_records,
                    historicalFormRecords=historical_form_records,
                    confidence=0.25,
                    answer=_compose_answer(fill_logic, warnings),
                    query=query,
                    retrievalProvider="local",
                    generationProvider="llm_related_text" if has_related_sop_evidence else "llm_direct_text",
                )
            fill_logic = _as_text(llm_result.get("fillLogic")) or UNKNOWN_FALLBACK
            warnings = _as_list(llm_result.get("warnings")) or [UNKNOWN_FALLBACK]
            if not has_related_sop_evidence:
                warnings = _ensure_direct_llm_disclaimer(warnings)
            confidence = (
                _as_confidence(llm_result.get("confidence"), related_sop_chunks)
                if has_related_sop_evidence
                else _as_direct_confidence(llm_result.get("confidence"))
            )
            return AssistResponse(
                fillLogic=fill_logic,
                warnings=warnings,
                sourceChunks=[],
                crossFormRules=cross_form_rules,
                relatedFormRecords=related_form_records,
                historicalFormRecords=historical_form_records,
                confidence=confidence,
                answer=_compose_answer(fill_logic, warnings),
                query=query,
                retrievalProvider="local",
                generationProvider="llm_related" if has_related_sop_evidence else "llm_direct",
            )

        return AssistResponse(
            fillLogic=UNKNOWN_FALLBACK,
            warnings=[_direct_llm_unavailable_message(self.llm_client.enabled), UNKNOWN_FALLBACK],
            sourceChunks=[],
            crossFormRules=cross_form_rules,
            relatedFormRecords=related_form_records,
            historicalFormRecords=historical_form_records,
            confidence=0.0,
            answer=UNKNOWN_FALLBACK,
            query=query,
            retrievalProvider="local",
            generationProvider="llm_direct_failed" if self.llm_client.enabled else "rule",
        )

    def _generate_direct_with_llm(
        self,
        payload: AssistRequest,
        query: str,
        *,
        cross_form_rules: list[CrossFormRule],
        related_form_records: list[RelatedFormRecord],
        historical_form_records: list[HistoricalFormRecord],
        related_sop_chunks: list[SourceChunk],
    ) -> dict | None:
        if not self.llm_client.enabled:
            return None
        cross_form_context = format_cross_form_context(cross_form_rules, related_form_records)
        user_prompt = build_direct_llm_user_prompt(
            payload=payload,
            query=query,
            cross_form_context=cross_form_context,
            historical_form_context=format_historical_form_context(historical_form_records),
            related_sop_chunks=related_sop_chunks,
        )
        try:
            return self.llm_client.generate_json_or_text(DIRECT_ASSIST_SYSTEM_PROMPT, user_prompt)
        except RuntimeError:
            return None


def _target_queries_by_rule(markdown: str, *, source_form_id: str) -> dict[tuple[str, str], tuple[str, ...]]:
    queries: dict[tuple[str, str], tuple[str, ...]] = {}
    for relation in parse_cross_form_rules(markdown, source_form_id=source_form_id):
        for rule in relation.rules:
            if rule.target_query:
                queries[(relation.relation_id, rule.rule_id)] = tuple(
                    item.strip()
                    for item in re.split(r"[，,；;\n]+", rule.target_query)
                    if item.strip()
                )
    return queries


def _build_stream_preview_events(
    accumulated: str,
    emitted_lengths: dict[str, int],
) -> Iterator[dict[str, object]]:
    """Expose natural-language field previews instead of raw JSON tokens."""
    for section in ("fillLogic", "warnings"):
        current = _extract_partial_json_preview(accumulated, section)
        previous_length = emitted_lengths.get(section, 0)
        if len(current) <= previous_length:
            continue
        emitted_lengths[section] = len(current)
        yield {
            "type": "preview",
            "section": section,
            "text": current[previous_length:],
        }


def _extract_partial_json_preview(content: str, section: str) -> str:
    if section == "fillLogic":
        match = re.search(
            r'"fillLogic"\s*:\s*"(?P<value>(?:\\.|[^"\\])*)',
            content,
            re.DOTALL,
        )
        return _decode_json_string_fragment(match.group("value")) if match else ""

    match = re.search(r'"warnings"\s*:\s*\[(?P<body>.*)', content, re.DOTALL)
    if not match:
        return ""
    values: list[str] = []
    for item in re.finditer(r'"((?:\\.|[^"\\])*)"', match.group("body"), re.DOTALL):
        value = _decode_json_string_fragment(item.group(1))
        if value:
            values.append(value)
    return "\n".join(f"• {value}" for value in values)


def _decode_json_string_fragment(value: str) -> str:
    try:
        decoded = json.loads(f'"{value}"')
        return decoded if isinstance(decoded, str) else ""
    except json.JSONDecodeError:
        return (
            value.replace(r"\"", '"')
            .replace(r"\n", "\n")
            .replace(r"\r", "\r")
            .replace(r"\t", "\t")
        )


def _retrieve_related_results(
    target_chunks: list[SopChunk],
    *,
    payload: AssistRequest,
    rule: CrossFormRule,
    configured_queries: tuple[str, ...],
) -> list[RetrievalResult]:
    candidates: dict[str, tuple[RetrievalResult, int]] = {}
    query_terms = _related_short_queries(payload, rule, configured_queries)
    preferred_terms = set(configured_queries[:6])
    quantity_intent = "数量" in payload.fieldName or "数量" in payload.selectedText
    for index, term in enumerate(query_terms):
        results = retrieve_chunks(
            target_chunks,
            selected_text=term,
            field_name=term,
            form_name=rule.targetFormName,
            workflow_node=payload.workflowNode,
            top_k=2,
        )
        for result in results:
            priority = _related_chunk_priority(
                result.chunk,
                term=term,
                preferred_terms=preferred_terms,
                quantity_intent=quantity_intent,
                query_index=index,
            )
            previous = candidates.get(result.chunk.id)
            if previous is None or (priority, result.score) > (previous[1], previous[0].score):
                candidates[result.chunk.id] = (result, priority)
    ranked = sorted(
        candidates.values(),
        key=lambda item: (item[1], item[0].score),
        reverse=True,
    )
    return [result for result, _priority in ranked[:2]]


def _related_short_queries(
    payload: AssistRequest,
    rule: CrossFormRule,
    configured_queries: tuple[str, ...],
) -> list[str]:
    terms: list[str] = []
    terms.extend(_extract_field_like_terms(configured_queries))
    terms.extend(_extract_field_like_terms([rule.rule, rule.relationReason]))
    terms.extend([payload.fieldName, payload.selectedText])
    deduped: list[str] = []
    for term in terms:
        normalized = term.strip(" 。；;，,、")
        if not normalized or normalized in deduped:
            continue
        deduped.append(normalized)
    return deduped[:10]


def _extract_field_like_terms(values: tuple[str, ...] | list[str]) -> list[str]:
    terms: list[str] = []
    for value in values:
        for term in re.split(r"[，,；;、。\s]+", value):
            normalized = term.strip()
            if 2 <= len(normalized) <= 18:
                terms.append(normalized)
    return terms


def _related_chunk_priority(
    chunk: SopChunk,
    *,
    term: str,
    preferred_terms: set[str],
    quantity_intent: bool,
    query_index: int,
) -> int:
    normalized_title = re.sub(r"^\d+(?:\.\d+)*\s+", "", chunk.title).strip()
    priority = max(0, 20 - query_index)
    if normalized_title == term:
        priority += 80
    elif term in normalized_title:
        priority += 45
    if term in preferred_terms:
        priority += 20
    if quantity_intent and "数量" in normalized_title:
        priority += 30
    if normalized_title in {"客户名称", "客户编码", "选择客户"} and quantity_intent:
        priority -= 40
    if chunk.title.startswith("4."):
        priority += 10
    if chunk.title == "4. 字段填写规范":
        priority -= 100
    return priority


def _merge_source_chunks(primary: list[SourceChunk], related: list[SourceChunk]) -> list[SourceChunk]:
    merged: list[SourceChunk] = []
    seen: set[str] = set()
    for chunk in [*primary, *related]:
        if chunk.id in seen:
            continue
        seen.add(chunk.id)
        merged.append(chunk)
    return merged


def _extract_fill_logic(chunk: SopChunk) -> str:
    section = _extract_named_section(chunk.content, "填写逻辑")
    if section:
        return section

    lines = _meaningful_lines(chunk.content)
    return "；".join(lines[:2]) if lines else UNKNOWN_FALLBACK


def _extract_warnings(chunk: SopChunk) -> list[str]:
    section = _extract_named_section(chunk.content, "注意事项")
    if section:
        return _split_bullets(section)

    lines = [
        line
        for line in _meaningful_lines(chunk.content)
        if "应" in line or "需" in line or "不应" in line or "建议" in line or "检查" in line
    ]
    return lines[:3] or [UNKNOWN_FALLBACK]


def _extract_named_section(content: str, name: str) -> str:
    pattern = re.compile(
        rf"{re.escape(name)}[：:]\s*\n(?P<body>.*?)(?=\n\S+?[：:]\s*\n|\Z)",
        re.DOTALL,
    )
    match = pattern.search(content)
    if not match:
        return ""
    body = match.group("body").strip()
    return "\n".join(_split_bullets(body))


def _split_bullets(text: str) -> list[str]:
    items: list[str] = []
    for line in text.splitlines():
        normalized = line.strip().lstrip("-").strip()
        if normalized:
            items.append(normalized)
    return items


def _meaningful_lines(content: str) -> list[str]:
    lines: list[str] = []
    for line in content.splitlines():
        normalized = line.strip().lstrip("#").lstrip("-").strip()
        if normalized and normalized not in {"填写逻辑：", "注意事项："}:
            lines.append(normalized)
    return lines


def _compact_content(chunk: SopChunk, max_chars: int = 420) -> str:
    text = "\n".join(_meaningful_lines(chunk.content))
    if len(text) <= max_chars:
        return text
    return text[: max_chars - 3].rstrip() + "..."


def _ragflow_chunks_are_supported(chunks: list[SourceChunk], payload: AssistRequest) -> bool:
    if not chunks:
        return False

    evidence_text = "\n".join(
        f"{chunk.title}\n{chunk.source}\n{chunk.content}"
        for chunk in chunks[:3]
    )
    if not _looks_like_contract_sop_evidence(evidence_text):
        return False

    selected_text = payload.selectedText.strip()
    field_name = payload.fieldName.strip()

    if field_name and field_name in evidence_text:
        return True
    if selected_text and selected_text not in _GENERIC_RAGFLOW_TERMS and selected_text in evidence_text:
        return True

    query_terms = build_query_terms(
        selected_text=selected_text,
        field_name=field_name,
        form_name=payload.formName,
        workflow_node=payload.workflowNode,
    )
    evidence_hits = {
        term for term in query_terms
        if term not in _GENERIC_RAGFLOW_TERMS and term in evidence_text
    }
    return len(evidence_hits) >= 2


def _looks_like_contract_sop_evidence(text: str) -> bool:
    sop_markers = {
        "contract-management-sop",
        "合同管理 SOP",
        "字段填写规范",
        "填写逻辑",
        "注意事项",
        "审批规则",
        "异常场景处理",
    }
    return any(marker in text for marker in sop_markers)


def _confidence_from_scores(scores: list[float]) -> float:
    if not scores:
        return 0.0
    best = scores[0]
    if best <= 1:
        return round(min(0.95, max(0.4, best)), 2)
    return round(min(0.95, 0.45 + best / 35), 2)


def _rerank_source_chunks(
    chunks: list[SourceChunk],
    selected_text: str,
    field_name: str,
) -> list[SourceChunk]:
    terms = {term.strip() for term in [selected_text, field_name] if term.strip()}
    if not terms:
        return chunks

    def rank(chunk: SourceChunk) -> tuple[int, float]:
        haystack = f"{chunk.title}\n{chunk.content}"
        field_hits = sum(1 for term in terms if term in haystack)
        section_bonus = 1 if "## 4. 字段填写规范" in haystack or "### 4." in haystack else 0
        fill_logic_bonus = 1 if "填写逻辑" in haystack else 0
        direct_rule_bonus = 0
        for term in terms:
            if re.search(rf"^\s*-\s*{re.escape(term)}", chunk.content, re.MULTILINE):
                direct_rule_bonus = 4
                break
        warning_bonus = 1 if "注意事项" in haystack else 0
        return (field_hits * 3 + direct_rule_bonus + section_bonus + fill_logic_bonus + warning_bonus, chunk.score)

    return sorted(chunks, key=rank, reverse=True)


def _focus_source_chunks(
    chunks: list[SourceChunk],
    selected_text: str,
    field_name: str,
) -> list[SourceChunk]:
    focused_chunks: list[SourceChunk] = []
    for chunk in chunks:
        focused_content = _extract_relevant_markdown_section(
            chunk.content,
            selected_text,
            field_name,
        )
        if focused_content and focused_content != chunk.content:
            focused_chunks.append(chunk.model_copy(update={"content": focused_content}))
        else:
            focused_chunks.append(chunk)
    return focused_chunks


def _extract_relevant_markdown_section(
    content: str,
    selected_text: str,
    field_name: str,
) -> str:
    terms = [term.strip() for term in [field_name, selected_text] if term.strip()]
    if not terms:
        return content

    lines = content.splitlines()
    heading_indexes: list[tuple[int, int, str]] = []
    for index, line in enumerate(lines):
        match = re.match(r"^(#{2,6})\s+(.+)$", line.strip())
        if match:
            heading_indexes.append((index, len(match.group(1)), match.group(2)))

    for heading_pos, (start_index, level, heading_text) in enumerate(heading_indexes):
        if not any(term in heading_text for term in terms):
            continue
        end_index = len(lines)
        for next_start, next_level, _ in heading_indexes[heading_pos + 1:]:
            if next_level <= level:
                end_index = next_start
                break
        section = "\n".join(lines[start_index:end_index]).strip()
        if "填写逻辑" in section or "注意事项" in section:
            return section

    first_matching_line = _find_first_matching_line(lines, terms)
    if first_matching_line is not None:
        end_index = len(lines)
        for heading_index, _, _ in heading_indexes:
            if heading_index > first_matching_line:
                end_index = heading_index
                break
        section = "\n".join(lines[:end_index]).strip()
        if section:
            return section

    return content


def _find_first_matching_line(lines: list[str], terms: list[str]) -> int | None:
    for index, line in enumerate(lines):
        if any(term in line for term in terms):
            return index
    return None


def _as_text(value: object) -> str:
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, list):
        return "\n".join(str(item).strip() for item in value if str(item).strip())
    return ""


def _compact_llm_text(text: str, max_chars: int = 360) -> str:
    normalized = re.sub(r"\s+", " ", text).strip()
    if len(normalized) <= max_chars:
        return normalized
    return normalized[: max_chars - 3].rstrip() + "..."


def _as_list(value: object) -> list[str]:
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    if isinstance(value, str) and value.strip():
        return [value.strip()]
    return []


def _as_confidence(value: object, chunks: list[SourceChunk]) -> float:
    try:
        confidence = float(value)
    except (TypeError, ValueError):
        confidence = _confidence_from_scores([chunk.score for chunk in chunks])
    return round(min(1.0, max(0.0, confidence)), 2)


def _as_direct_confidence(value: object) -> float:
    try:
        confidence = float(value)
    except (TypeError, ValueError):
        confidence = 0.35
    return round(min(0.5, max(0.0, confidence)), 2)


def _ensure_direct_llm_disclaimer(warnings: list[str]) -> list[str]:
    disclaimer = "未在 SOP 中检索到明确依据，该建议由 LLM 基于通用业务经验生成，请以合同正文、公司制度或流程负责人确认为准。"
    if not any("未在 SOP" in warning or "未检索到" in warning for warning in warnings):
        return [disclaimer, *warnings]
    return warnings


def _direct_llm_unavailable_message(llm_enabled: bool) -> str:
    if llm_enabled:
        return "未在 SOP 中检索到明确依据，并且 LLM 直接解释调用失败，本次只能返回兜底话术。"
    return "未在 SOP 中检索到明确依据，并且后端未启用 LLM，本次只能返回兜底话术。"


def _compose_answer(fill_logic: str, warnings: list[str]) -> str:
    warning_text = "；".join(warnings)
    return f"填写逻辑：{fill_logic}\n注意事项：{warning_text}"


_GENERIC_RAGFLOW_TERMS = {
    "填写",
    "填报",
    "表单",
    "字段",
    "规则",
    "注意事项",
    "限制条件",
    "当前字段",
    "流程节点",
}
