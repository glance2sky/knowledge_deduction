from dataclasses import dataclass
import math
import re

from app.rag.loader import SopChunk, extract_keywords


UNKNOWN_FALLBACK = "暂无明确规定，建议按常规业务逻辑填写或咨询流程负责人"

FIELD_ALIASES: dict[str, set[str]] = {
    "合同名称": {"合同名称", "年度", "项目", "服务名称", "合同类型", "归档", "检索"},
    "合同编号": {"合同编号", "编号", "归档系统", "合同台账", "唯一编号"},
    "合同类型": {"合同类型", "采购合同", "销售合同", "服务合同", "框架协议", "交易实质"},
    "甲方名称": {"甲方名称", "甲方", "签约主体", "法人", "组织名称", "营业执照"},
    "乙方名称": {"乙方名称", "乙方", "供应商", "客户", "签约主体", "发票抬头", "主数据"},
    "合同金额": {"合同金额", "金额", "总金额", "币种", "含税", "付款计划"},
    "币种": {"币种", "人民币", "CNY", "外币", "汇率", "结算币种", "付款币种"},
    "签订日期": {"签订日期", "签署日期", "签署页", "签署完成日期", "归档"},
    "生效日期": {"生效日期", "生效条款", "签字盖章", "审批", "验收", "指定日期"},
    "付款方式": {"付款方式", "付款条款", "一次性付款", "分期付款", "预付款", "尾款"},
    "付款计划": {"付款计划", "付款节点", "付款比例", "预计日期", "验收节点"},
    "发票信息": {"发票信息", "开票", "发票", "发票抬头", "纳税人识别号", "开票类型"},
    "归属部门": {"归属部门", "主责部门", "业务实际负责部门", "流程负责人"},
    "备注说明": {"备注说明", "补充说明", "业务背景", "供应商准入", "预算预占", "特殊付款", "风险说明"},
    "报销事由": {"报销事由", "事由", "报销原因", "业务目的", "费用背景", "必要性"},
    "费用类型": {"费用类型", "差旅费", "交通费", "招待费", "办公费", "培训费", "费用科目"},
    "费用金额": {"费用金额", "金额", "报销金额", "含税金额", "发票金额", "合计金额"},
    "发生日期": {"发生日期", "消费日期", "费用发生日期", "出差日期", "发票日期"},
    "所属项目": {"所属项目", "项目", "项目编号", "成本中心", "预算项目"},
    "发票类型": {"发票类型", "增值税专用发票", "普通发票", "电子发票", "票据类型"},
    "发票号码": {"发票号码", "发票号", "票据号码", "发票代码", "电子票号"},
    "收款账户": {"收款账户", "银行卡", "开户行", "银行账号", "员工账户", "对公账户"},
    "附件说明": {"附件说明", "附件", "凭证", "发票附件", "行程单", "审批截图", "验收单"},
    "选择客户": {"选择客户", "客户", "客户主数据", "客户名称", "客户编码", "客户分类", "价格等级", "联系人"},
    "报价日期": {"报价日期", "报价", "日期", "当前日期"},
    "报价单编号": {"报价单编号", "报价单", "编号", "追溯"},
    "销售负责人": {"销售负责人", "负责人", "销售人员", "客户负责人"},
    "销售归属部门": {"销售归属部门", "归属部门", "销售部门", "业绩归属"},
    "出库仓库": {"出库仓库", "仓库", "库存", "可用库存", "发货仓库"},
    "产品需求明细": {"产品需求明细", "产品", "产品明细", "销售数量", "销售单价", "税率", "库存"},
    "销售数量": {"销售数量", "数量", "下单数量", "报价需求数量", "可用库存"},
    "销售单价": {"销售单价", "含税", "价格等级", "标准价", "成本价"},
    "整单折扣率": {"整单折扣率", "折扣率", "折扣", "优惠", "销售订单金额"},
    "报价毛利率": {"报价毛利率", "毛利率", "产品成本", "35%", "特殊审批"},
    "销售订单名称": {"销售订单名称", "订单名称", "客户订单", "项目", "产品类别"},
    "订单签订日期": {"订单签订日期", "签订日期", "合同", "正式签订"},
    "订单交付日期": {"订单交付日期", "交付日期", "承诺交付", "计划交付"},
    "销售订单编号": {"销售订单编号", "订单编号", "销售订单", "追溯"},
    "销售产品明细": {"销售产品明细", "产品明细", "销售数量", "销售单价", "金额", "成本"},
    "订单毛利率": {"订单毛利率", "毛利率", "订单金额", "产品成本", "35%"},
    "合同附件上传": {"合同附件上传", "合同附件", "附件", "合同", "确认函"},
    "送货地址": {"送货地址", "收货地址", "客户", "交付"},
    "送货计划": {"送货计划", "送货批次", "计划送货日期", "交付日期"},
    "结算期限": {"结算期限", "账期", "付款期限", "客户信用"},
    "收款计划": {"收款计划", "收款比例", "收款金额", "收款方式", "计划收款日期"},
    "选择销售订单": {"选择销售订单", "销售订单", "源数据", "订单编号", "客户"},
    "产品出库标签": {"产品出库标签", "出库标签", "实际出库", "计划出库", "库存冻结"},
    "本次出库数量": {"本次出库数量", "出库数量", "待出库数量", "可用库存"},
    "出库仓位": {"出库仓位", "仓位", "库存台账", "仓库"},
    "出库数量校验": {"出库数量校验", "数量校验", "销售数量", "待出库数量"},
    "库存数量校验": {"库存数量校验", "库存", "可用库存", "库存不足"},
    "产品出库确认": {"产品出库确认", "出库确认", "实际出库", "确认"},
    "出库时间": {"出库时间", "实际出库时间", "订单确认"},
    "出库员": {"出库员", "仓库人员", "操作记录"},
    "客户收货确认": {"客户收货确认", "收货确认", "客户确认", "收货"},
    "退货原因": {"退货原因", "退货", "质量问题", "客户取消", "发错货"},
    "退货仓库": {"退货仓库", "退货", "入库仓库", "仓位"},
    "退货产品明细": {"退货产品明细", "退货数量", "可退货数量", "入库仓位"},
    "已出库-退货数量": {"已出库-退货数量", "已出库", "退货数量", "实际入库"},
    "未出库-退货数量": {"未出库-退货数量", "未出库", "退货数量", "取消数量"},
    "换货原因": {"换货原因", "换货", "质量问题", "型号错误", "客户更换"},
    "换货仓库": {"换货仓库", "换货", "仓库", "库存"},
    "换货产品明细": {"换货产品明细", "换货产品", "换货数量", "入库仓位", "出库仓位"},
    "已出库-可退换数量": {"已出库-可退换数量", "可退换数量", "已出库", "换货数量"},
    "换货数量": {"换货数量", "数量", "可退换数量", "数量校验"},
    "入库仓位": {"入库仓位", "入库", "仓位", "退回产品"},
    "换货数量校验": {"换货数量校验", "换货数量", "可退换数量", "校验"},
    "经办人": {"经办人", "处理人员", "后续跟进"},
}

NODE_ALIASES: dict[str, set[str]] = {
    "合同发起": {"合同发起", "发起人", "字段完整", "格式正确"},
    "法务审核": {"法务审核", "法务", "合同主体", "付款条款", "发票条款", "风险条款"},
    "财务审核": {"财务审核", "财务", "预算", "付款计划", "发票信息", "税务"},
    "领导审批": {"领导审批", "领导", "合同风险", "金额合理性", "审批链"},
    "报销提交": {"报销提交", "提交人", "费用完整", "票据齐全"},
    "部门审核": {"部门审核", "直属领导", "业务真实性", "费用合理性"},
    "财务复核": {"财务复核", "财务", "发票合规", "预算", "报销金额"},
    "出纳付款": {"出纳付款", "付款", "收款账户", "付款信息"},
}

STOP_TERMS = {"合同管理", "费用报销"}


@dataclass(frozen=True)
class RetrievalResult:
    chunk: SopChunk
    score: float


@dataclass(frozen=True)
class Bm25Stats:
    document_frequency: dict[str, int]
    document_lengths: dict[str, int]
    average_document_length: float
    total_documents: int


def retrieve_chunks(
    chunks: list[SopChunk],
    *,
    selected_text: str,
    field_name: str,
    form_name: str,
    workflow_node: str,
    top_k: int = 3,
) -> list[RetrievalResult]:
    query_terms = build_query_terms(selected_text, field_name, form_name, workflow_node)
    stats = build_bm25_stats(chunks, query_terms)
    results: list[RetrievalResult] = []

    for chunk in chunks:
        score = score_chunk(chunk, query_terms, selected_text, field_name, workflow_node, stats)
        if score > 0:
            results.append(RetrievalResult(chunk=chunk, score=round(score, 4)))

    results.sort(
        key=lambda item: (
            _field_title_rank(item.chunk, selected_text, field_name),
            item.score,
        ),
        reverse=True,
    )
    return results[:top_k]


def build_query_terms(
    selected_text: str,
    field_name: str,
    form_name: str,
    workflow_node: str,
) -> set[str]:
    raw = f"{selected_text} {field_name} {form_name} {workflow_node}"
    terms = extract_keywords(raw) - STOP_TERMS

    for key, aliases in FIELD_ALIASES.items():
        if key in selected_text or key in field_name or selected_text in aliases or field_name in aliases:
            terms.update(aliases)

    if selected_text in {"开票", "发票", "发票抬头"} or field_name in {"发票信息", "发票抬头"}:
        terms.update(FIELD_ALIASES["发票信息"])
    if selected_text in {"票据", "发票", "电子票"} or field_name in {"发票类型", "发票号码"}:
        terms.update(FIELD_ALIASES["发票类型"])
        terms.update(FIELD_ALIASES["发票号码"])

    for key, aliases in NODE_ALIASES.items():
        if key in workflow_node:
            terms.update(aliases)

    return {term.strip() for term in terms if len(term.strip()) >= 2}


def score_chunk(
    chunk: SopChunk,
    query_terms: set[str],
    selected_text: str,
    field_name: str,
    workflow_node: str,
    stats: Bm25Stats,
) -> float:
    if not query_terms:
        return 0

    title = chunk.title
    content = chunk.content
    haystack = f"{title}\n{content}"

    score = bm25_score(chunk, query_terms, stats)
    for term in query_terms:
        if term in title:
            score += 2.0
        elif term in chunk.keywords:
            score += 0.8
        elif term in haystack:
            score += 0.3

    if selected_text and selected_text in title:
        score += 10.0
    elif selected_text and selected_text in haystack:
        score += 2.0

    if field_name and field_name in title:
        score += 8.0
    elif field_name and field_name in haystack:
        score += 2.0

    if workflow_node and workflow_node in title:
        score += 2.5
    elif workflow_node and workflow_node in haystack:
        score += 1.0

    if re.search(r"字段填写规范|审批规则|异常场景处理", haystack):
        score += 0.5

    return score


def build_bm25_stats(chunks: list[SopChunk], query_terms: set[str]) -> Bm25Stats:
    document_frequency = {term: 0 for term in query_terms}
    document_lengths: dict[str, int] = {}

    for chunk in chunks:
        terms = extract_keywords(f"{chunk.title}\n{chunk.content}")
        document_lengths[chunk.id] = max(1, len(terms))
        haystack = f"{chunk.title}\n{chunk.content}"
        for term in query_terms:
            if term in terms or term in haystack:
                document_frequency[term] += 1

    average_length = (
        sum(document_lengths.values()) / len(document_lengths)
        if document_lengths
        else 1.0
    )
    return Bm25Stats(
        document_frequency=document_frequency,
        document_lengths=document_lengths,
        average_document_length=max(1.0, average_length),
        total_documents=len(chunks),
    )


def bm25_score(chunk: SopChunk, query_terms: set[str], stats: Bm25Stats) -> float:
    k1 = 1.5
    b = 0.75
    score = 0.0
    document_length = stats.document_lengths.get(chunk.id, 1)

    for term in query_terms:
        frequency = term_frequency(chunk, term)
        if frequency <= 0:
            continue
        document_frequency = stats.document_frequency.get(term, 0)
        idf = math.log(1 + (stats.total_documents - document_frequency + 0.5) / (document_frequency + 0.5))
        denominator = frequency + k1 * (1 - b + b * document_length / stats.average_document_length)
        score += idf * (frequency * (k1 + 1)) / denominator

    return score


def term_frequency(chunk: SopChunk, term: str) -> float:
    title_hits = chunk.title.count(term)
    content_hits = chunk.content.count(term)
    keyword_hit = 1 if term in chunk.keywords else 0
    return title_hits * 3.0 + content_hits + keyword_hit * 0.5


def _field_title_rank(chunk: SopChunk, selected_text: str, field_name: str) -> int:
    normalized_title = re.sub(r"^\d+(?:\.\d+)*\s+", "", chunk.title).strip()
    if selected_text and normalized_title == selected_text:
        return 4
    if field_name and normalized_title == field_name:
        return 4
    if selected_text and selected_text in chunk.title:
        return 2
    if field_name and field_name in chunk.title:
        return 2
    if chunk.title.startswith("4."):
        return 1
    return 0


def is_confident(results: list[RetrievalResult], selected_text: str, field_name: str) -> bool:
    if not results:
        return False
    if _is_unknown_intent(selected_text, field_name):
        return False
    best = results[0]
    text = f"{best.chunk.title}\n{best.chunk.content}"

    known_field_hit = any(
        field in selected_text or field in field_name or field in text
        for field in FIELD_ALIASES
    )
    direct_hit = bool(selected_text and selected_text in text) or bool(field_name and field_name in text)
    alias_hit = any(term in text for term in build_query_terms(selected_text, field_name, "", ""))

    if direct_hit and best.score >= 6.0:
        return True
    return best.score >= 6.0 and known_field_hit and alias_hit


def _is_unknown_intent(selected_text: str, field_name: str) -> bool:
    text = f"{selected_text} {field_name}"
    unknown_patterns = {
        "未明确规定事项",
        "未明确规定",
        "无明确规定",
        "未知事项",
        "其他事项",
    }
    return any(pattern in text for pattern in unknown_patterns)
