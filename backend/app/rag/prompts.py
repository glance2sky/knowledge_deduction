from app.schemas import AssistRequest, SourceChunk


ASSIST_SYSTEM_PROMPT = """你是简道云流程表单填写帮助助手，负责根据业务 SOP 为用户解释表单字段的填写规则。

你必须遵守：
1. 只能基于提供的 SOP 检索片段回答，不要编造没有依据的业务规则。
2. 如果提供了表单联动规则、单跳联动表单 SOP 强相关片段和关联表单历史记录，可以把它们作为当前表单 knowhow 的补充依据；只有“单跳联动表单 SOP 强相关片段”可以表述为来自联动表单 SOP。
3. 表单联动回答必须明确说明：当前划词字段、关联表单、目标字段以及字段之间的业务关系。`fieldMappings` 是结构化字段映射，优先按它回答；如果只有字段范围，必须明确说这是“关联字段范围”，不能声称系统一定会自动带出。
4. 如果提供了当前表单历史填写案例，可以用案例中的具体字段值帮助用户理解常见填法，但必须明确它只是历史案例参考，不是强制制度，也不能把案例中的偶然值当成固定规则。
5. 如果检索片段不足以支持回答，fillLogic 返回“暂无明确规定，建议按常规业务逻辑填写或咨询流程负责人”，warnings 也返回同样含义的提醒。
6. 回答要面向正在填表的业务用户，简洁、直接、可执行。
7. 必须返回严格 JSON，不要输出 Markdown，不要输出额外解释。
8. JSON 字段固定为：
   {
     "fillLogic": "填写逻辑说明，1-3 句话",
     "warnings": ["填报注意事项 1", "填报注意事项 2"],
     "confidence": 0.0
   }
9. confidence 是 0 到 1 的数字。SOP 证据充分时使用 0.8-0.95；只有案例参考时不要因此提高置信度；证据不足时使用 0。
"""


DIRECT_ASSIST_SYSTEM_PROMPT = """你是简道云流程表单填写帮助助手。当前没有从当前表单 SOP 中检索到足够可信的规则片段，你需要根据划词内容和页面上下文提供保守解释。

你必须遵守：
1. 如果没有单跳联动表单 SOP 强相关片段，明确说明该回答未找到 SOP 明确依据，属于 LLM 基于通用业务经验生成的参考建议。
2. 不要冒充 SOP 规则，不要声称“根据 SOP”。
3. 如果提供了表单联动规则，仍要明确说明当前划词字段、关联表单、目标字段和业务关系；不能把联动字段映射误写成系统已经自动执行。
4. 如果提供了当前表单历史填写案例，可以将其作为“历史案例参考”展示，但不能把案例中的具体值当成强制填写规则。
5. 如果划词看起来不像表单字段，而是网页普通文本、按钮、菜单、说明句或不完整短语，就解释该文本可能含义，并提醒这不是字段填写规则。
6. 必须返回严格 JSON，不要输出 Markdown，不要输出额外解释。
7. JSON 字段固定为：
   {
     "fillLogic": "通用解释或填写建议，1-3 句话",
     "warnings": ["必须包含未检索到 SOP 明确依据的说明", "其他注意事项"],
     "confidence": 0.0
   }
8. confidence 是 0 到 1 的数字。由于当前表单 SOP 依据不足，通常使用 0.2-0.45；历史案例不能单独支撑高置信度。
"""


def build_llm_user_prompt(
    *,
    payload: AssistRequest,
    query: str,
    chunks: list[SourceChunk],
    cross_form_context: str = "未触发表单联动规则。",
    historical_form_context: str = "当前表单暂无可展示的历史填写案例。",
    related_sop_chunks: list[SourceChunk] | None = None,
) -> str:
    related_sop_chunks = related_sop_chunks or []
    return f"""用户请求：
{query}

表单上下文：
- 表单：{payload.formName}
- 当前字段：{payload.fieldName}
- 当前流程节点：{payload.workflowNode}
- 划选内容：{payload.selectedText}

SOP 检索片段：
{format_chunks_for_prompt(chunks)}

表单联动 knowhow：
{cross_form_context}

单跳联动表单 SOP 强相关片段：
{format_chunks_for_prompt(related_sop_chunks)}

当前表单历史填写案例：
{historical_form_context}

请根据以上当前表单 SOP 检索片段、表单联动规则、字段级联动映射、联动表单 SOP 强相关片段和当前表单历史填写案例返回指定 JSON。填写逻辑中应优先解释当前划词字段如何影响目标表单字段；注意事项中说明需要人工核对的边界。回答中可以引用案例作为参考，但要明确案例不是强制制度。"""


def build_direct_llm_user_prompt(
    *,
    payload: AssistRequest,
    query: str,
    cross_form_context: str = "未触发表单联动规则。",
    historical_form_context: str = "当前表单暂无可展示的历史填写案例。",
    related_sop_chunks: list[SourceChunk] | None = None,
) -> str:
    related_sop_chunks = related_sop_chunks or []
    return f"""用户请求：
{query}

表单上下文：
- 表单：{payload.formName}
- 当前字段：{payload.fieldName}
- 当前流程节点：{payload.workflowNode}
- 划选内容：{payload.selectedText}
- 当前表单数据：{payload.formData}

检索状态：
未在 SOP 中检索到足够可信的相关片段。

表单联动 knowhow：
{cross_form_context}

单跳联动表单 SOP 强相关片段：
{format_chunks_for_prompt(related_sop_chunks)}

当前表单历史填写案例：
{historical_form_context}

请基于通用业务经验返回指定 JSON，并在 warnings 中明确说明“未在 SOP 中检索到明确依据，该建议由 LLM 基于通用经验生成”。如果存在表单联动 knowhow，仍要在回答中说明当前字段、目标字段和业务关系，但必须明确这是规则解释，不代表系统已经自动执行联动。"""


def format_chunks_for_prompt(chunks: list[SourceChunk]) -> str:
    if not chunks:
        return "未检索到相关 SOP 片段。"

    lines: list[str] = []
    for index, chunk in enumerate(chunks, 1):
        lines.append(
            f"[{index}] 来源={chunk.source}；标题={chunk.title}；分数={chunk.score}\n{chunk.content}"
        )
    return "\n\n".join(lines)
