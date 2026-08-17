from dataclasses import dataclass
from pathlib import Path
import re


HEADING_RE = re.compile(r"^(#{2,4})\s+(.+?)\s*$")


@dataclass(frozen=True)
class SopChunk:
    id: str
    title: str
    source: str
    level: int
    content: str
    keywords: set[str]


def load_sop_chunks(sop_path: Path) -> list[SopChunk]:
    text = sop_path.read_text(encoding="utf-8")
    return split_markdown_by_headings(text, sop_path.name)


def split_markdown_by_headings(markdown: str, source: str) -> list[SopChunk]:
    lines = markdown.splitlines()
    chunks: list[SopChunk] = []
    current_title = ""
    current_level = 0
    current_lines: list[str] = []
    section_index = 0

    def flush() -> None:
        nonlocal section_index, current_lines, current_title, current_level
        content = "\n".join(current_lines).strip()
        if not current_title or not content:
            current_lines = []
            return
        section_index += 1
        chunks.append(
            SopChunk(
                id=f"{source}#chunk-{section_index:03d}",
                title=current_title,
                source=source,
                level=current_level,
                content=content,
                keywords=extract_keywords(f"{current_title}\n{content}"),
            )
        )
        current_lines = []

    for line in lines:
        match = HEADING_RE.match(line)
        if match:
            flush()
            current_level = len(match.group(1))
            current_title = match.group(2).strip()
            current_lines = [line]
        elif current_title:
            current_lines.append(line)

    flush()
    return chunks


def extract_keywords(text: str) -> set[str]:
    cleaned = re.sub(r"[#：:，,。；;、（）()\[\]【】\-*`\"'“”\s]+", " ", text)
    terms = {term for term in cleaned.split(" ") if len(term) >= 2}

    # Chinese business fields are often short and are better matched as phrases.
    phrase_candidates = [
        "合同名称",
        "合同编号",
        "合同类型",
        "甲方名称",
        "乙方名称",
        "合同金额",
        "币种",
        "签订日期",
        "生效日期",
        "付款方式",
        "付款计划",
        "发票信息",
        "发票抬头",
        "开票",
        "归属部门",
        "备注说明",
        "采购合同",
        "销售合同",
        "服务合同",
        "框架协议",
        "签约主体",
        "供应商",
        "客户",
        "营业执照",
        "归档",
        "预算",
        "主责部门",
        "合同发起",
        "法务审核",
        "财务审核",
        "领导审批",
        "无明确约定",
        "无法判断",
        "选择客户",
        "报价日期",
        "报价单编号",
        "销售负责人",
        "销售归属部门",
        "出库仓库",
        "产品需求明细",
        "销售数量",
        "销售单价",
        "整单折扣率",
        "报价毛利率",
        "销售订单名称",
        "订单签订日期",
        "订单交付日期",
        "销售订单编号",
        "销售产品明细",
        "订单毛利率",
        "合同附件上传",
        "送货地址",
        "送货计划",
        "结算期限",
        "收款计划",
        "选择销售订单",
        "产品出库标签",
        "本次出库数量",
        "出库仓位",
        "出库数量校验",
        "库存数量校验",
        "产品出库确认",
        "出库时间",
        "出库员",
        "客户收货确认",
        "退货原因",
        "退货仓库",
        "退货产品明细",
        "已出库-退货数量",
        "未出库-退货数量",
        "换货原因",
        "换货仓库",
        "换货产品明细",
        "已出库-可退换数量",
        "换货数量",
        "入库仓位",
        "换货数量校验",
        "经办人",
    ]
    for phrase in phrase_candidates:
        if phrase in text:
            terms.add(phrase)

    return terms
