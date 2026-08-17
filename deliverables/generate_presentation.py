from __future__ import annotations

from pathlib import Path
from textwrap import wrap

from PIL import Image, ImageDraw, ImageFont
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Inches, Pt


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "deliverables"
ASSETS = OUT / "assets"
OUT.mkdir(parents=True, exist_ok=True)
ASSETS.mkdir(parents=True, exist_ok=True)

FONT = "C:/Windows/Fonts/NotoSansSC-VF.ttf"
FONT_BOLD = "C:/Windows/Fonts/Dengb.ttf"
FONT_SERIF = "C:/Windows/Fonts/simsun.ttc"

NAVY = RGBColor(28, 43, 58)
INK = RGBColor(47, 58, 70)
MUTED = RGBColor(105, 119, 133)
TEAL = RGBColor(35, 131, 112)
MINT = RGBColor(229, 246, 240)
BLUE = RGBColor(59, 117, 178)
SKY = RGBColor(230, 241, 251)
AMBER = RGBColor(231, 166, 64)
PALE_AMBER = RGBColor(255, 246, 224)
RED = RGBColor(189, 79, 79)
PALE_RED = RGBColor(253, 237, 237)
WHITE = RGBColor(255, 255, 255)
LINE = RGBColor(214, 224, 231)


def pil_font(size: int, bold: bool = False):
    try:
        return ImageFont.truetype(FONT_BOLD if bold else FONT, size)
    except OSError:
        return ImageFont.truetype(FONT_SERIF, size)


def draw_round_box(draw, xy, fill, outline, radius=22, width=3):
    draw.rounded_rectangle(xy, radius=radius, fill=fill, outline=outline, width=width)


def draw_arrow(draw, start, end, fill, width=8):
    draw.line([start, end], fill=fill, width=width)
    x1, y1 = start
    x2, y2 = end
    if x2 >= x1:
        points = [(x2, y2), (x2 - 22, y2 - 14), (x2 - 22, y2 + 14)]
    else:
        points = [(x2, y2), (x2 + 22, y2 - 14), (x2 + 22, y2 + 14)]
    draw.polygon(points, fill=fill)


def make_architecture_png():
    width, height = 1800, 980
    image = Image.new("RGB", (width, height), "#F8FBFC")
    draw = ImageDraw.Draw(image)
    title = pil_font(54, True)
    heading = pil_font(31, True)
    body = pil_font(24)
    small = pil_font(21)

    draw.text((80, 52), "AI 知识推演：整体技术架构", font=title, fill="#1C2B3A")
    draw.text((82, 125), "真实简道云页面与本地 Web Demo 共用同一条后端智能帮助链路", font=body, fill="#697785")

    boxes = [
        (80, 260, 410, 500, "#E6F1FB", "#3B75B2", "入口层", ["简道云浏览器插件", "本地 Web Demo", "划词 / 上下文采集"]),
        (500, 260, 830, 500, "#E5F6F0", "#238370", "理解层", ["formId 隔离", "字段与流程节点", "语义 Query 构造"]),
        (920, 220, 1290, 540, "#FFF6E0", "#E7A640", "知识层", ["当前表单 SOP", "BM25 风格检索", "历史填写案例", "一跳联动规则"]),
        (1380, 260, 1720, 500, "#FDEDED", "#BD4F4F", "生成层", ["阿里百炼 LLM", "结构化 JSON", "SSE 流式预览"]),
    ]
    for x1, y1, x2, y2, fill, outline, label, lines in boxes:
        draw_round_box(draw, (x1, y1, x2, y2), fill, outline)
        draw.text((x1 + 24, y1 + 24), label, font=heading, fill=outline)
        for index, line in enumerate(lines):
            draw.text((x1 + 28, y1 + 94 + index * 46), line, font=body, fill="#2F3A46")
    for start, end in [((410, 380), (500, 380)), ((830, 380), (920, 380)), ((1290, 380), (1380, 380))]:
        draw_arrow(draw, start, end, "#8CA4B5")

    draw_round_box(draw, (310, 660, 1490, 870), "#FFFFFF", "#D6E0E7")
    draw.text((350, 695), "输出与治理", font=heading, fill="#1C2B3A")
    outputs = [
        ("填写逻辑 / 注意事项", "#238370"),
        ("历史案例参考", "#3B75B2"),
        ("SOP 来源追溯", "#E7A640"),
        ("无依据保守回答", "#BD4F4F"),
    ]
    for index, (label, color) in enumerate(outputs):
        x = 350 + index * 270
        draw.ellipse((x, 780, x + 24, 804), fill=color)
        draw.text((x + 38, 772), label, font=small, fill="#2F3A46")
    image.save(ASSETS / "architecture.png")


def make_flow_png():
    width, height = 1800, 1050
    image = Image.new("RGB", (width, height), "#FFFFFF")
    draw = ImageDraw.Draw(image)
    title = pil_font(54, True)
    heading = pil_font(30, True)
    body = pil_font(23)
    draw.text((80, 48), "划词到智能提示：端到端流程", font=title, fill="#1C2B3A")
    draw.text((82, 120), "重点是把孤立文本还原为可检索、可解释的业务上下文", font=body, fill="#697785")

    steps = [
        ("01", "用户划词", "字段名、说明文字或普通页面文本", "#E6F1FB", "#3B75B2"),
        ("02", "上下文采集", "formId、表单名、字段名、流程节点、已填数据", "#E5F6F0", "#238370"),
        ("03", "SOP 检索", "只检索当前表单 SOP，避免跨表误召回", "#FFF6E0", "#E7A640"),
        ("04", "案例与联动", "历史填写案例 + 一跳联动规则 + 目标 SOP 片段", "#F5EEF9", "#8C5AA8"),
        ("05", "LLM 生成", "结构化 JSON，SSE 逐步展示自然语言预览", "#FDEDED", "#BD4F4F"),
        ("06", "卡片呈现", "填写逻辑、注意事项、案例、来源和置信度", "#EEF5F1", "#4C8A65"),
    ]
    x_positions = [80, 365, 650, 935, 1220, 1505]
    for index, (number, label, detail, fill, outline) in enumerate(steps):
        x = x_positions[index]
        draw_round_box(draw, (x, 310, x + 220, 710), fill, outline, radius=26)
        draw.ellipse((x + 70, 350, x + 150, 430), fill=outline)
        draw.text((x + 91, 366), number, font=heading, fill="#FFFFFF")
        draw.text((x + 24, 470), label, font=heading, fill="#1C2B3A")
        for line_index, line in enumerate(wrap(detail, 11)):
            draw.text((x + 24, 540 + line_index * 38), line, font=body, fill="#4C5966")
        if index < len(steps) - 1:
            draw_arrow(draw, (x + 230, 510), (x_positions[index + 1] - 12, 510), "#A8B8C2", width=7)
    draw.text((80, 820), "兜底原则：没有可信 SOP 证据时，不把弱相关片段包装成制度依据，而是明确标注 LLM 通用解释或“暂无明确规定”。", font=body, fill="#BD4F4F")
    image.save(ASSETS / "assist_flow.png")


def make_relation_png():
    width, height = 1800, 980
    image = Image.new("RGB", (width, height), "#F8FBFC")
    draw = ImageDraw.Draw(image)
    title = pil_font(54, True)
    heading = pil_font(29, True)
    body = pil_font(22)
    draw.text((80, 48), "表单联动与历史案例：一跳增强", font=title, fill="#1C2B3A")
    draw.text((82, 120), "联动规则沉淀在当前表单 SOP 中，历史案例作为补充参考送入 LLM", font=body, fill="#697785")

    draw_round_box(draw, (100, 300, 570, 690), "#E5F6F0", "#238370")
    draw.text((140, 345), "当前表单", font=heading, fill="#238370")
    draw.text((140, 405), "报价单 / 销售订单 / 销售出库", font=body, fill="#2F3A46")
    for i, text in enumerate(["当前字段与划词内容", "当前表单 SOP 片段", "当前表单历史填写案例"]):
        draw_round_box(draw, (140, 480 + i * 62, 530, 530 + i * 62), "#FFFFFF", "#B8DCCF", radius=14, width=2)
        draw.text((164, 492 + i * 62), text, font=body, fill="#2F3A46")

    draw_round_box(draw, (720, 300, 1080, 690), "#FFF6E0", "#E7A640")
    draw.text((770, 345), "formRelations", font=heading, fill="#B47718")
    for i, text in enumerate(["触发字段", "关联表单", "联动规则", "匹配历史记录"]):
        draw.text((770, 430 + i * 52), "• " + text, font=body, fill="#4E5964")

    draw_round_box(draw, (1230, 300, 1700, 690), "#FDEDED", "#BD4F4F")
    draw.text((1270, 345), "LLM 智能提示", font=heading, fill="#BD4F4F")
    for i, text in enumerate(["当前 SOP 依据", "一跳联动规则", "目标 SOP 强相关片段", "历史案例参考"]):
        draw.rounded_rectangle((1270, 430 + i * 52, 1660, 468 + i * 52), radius=14, fill="#FFFFFF", outline="#E6BABA", width=2)
        draw.text((1290, 438 + i * 52), text, font=body, fill="#2F3A46")
    draw_arrow(draw, (570, 495), (720, 495), "#A8B8C2", width=8)
    draw_arrow(draw, (1080, 495), (1230, 495), "#A8B8C2", width=8)
    draw.text((100, 820), "边界：当前版本只做一跳联动，不递归检索目标表单的联动规则，控制上下文规模和延迟。", font=body, fill="#BD4F4F")
    image.save(ASSETS / "relation_history.png")


def add_textbox(slide, text, x, y, w, h, size=20, color=INK, bold=False, align=PP_ALIGN.LEFT, font="Noto Sans SC"):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.clear()
    tf.word_wrap = True
    tf.margin_left = Inches(0.06)
    tf.margin_right = Inches(0.06)
    tf.margin_top = Inches(0.03)
    tf.margin_bottom = Inches(0.03)
    p = tf.paragraphs[0]
    p.alignment = align
    run = p.add_run()
    run.text = text
    run.font.name = font
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color
    return box


def add_bullets(slide, items, x, y, w, h, size=19, color=INK, bullet_color=TEAL):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.clear()
    tf.word_wrap = True
    tf.margin_left = Inches(0.05)
    for idx, item in enumerate(items):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.text = f"• {item}"
        p.level = 0
        p.font.name = "Noto Sans SC"
        p.font.size = Pt(size)
        p.font.color.rgb = color
        p.space_after = Pt(10)
    return box


def add_header(slide, title, kicker=None):
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = WHITE
    if kicker:
        add_textbox(slide, kicker.upper(), 0.65, 0.32, 4.5, 0.25, 10, TEAL, True)
    add_textbox(slide, title, 0.65, 0.62, 11.5, 0.55, 27, NAVY, True)
    line = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.65), Inches(1.32), Inches(12.05), Inches(0.025))
    line.fill.solid()
    line.fill.fore_color.rgb = MINT
    line.line.fill.background()


def add_footer(slide, number):
    add_textbox(slide, "AI 知识推演 · 流程表单填写帮助 Demo", 0.65, 7.18, 7.0, 0.2, 8.5, MUTED)
    add_textbox(slide, f"{number:02d}", 12.1, 7.15, 0.5, 0.25, 9, MUTED, True, PP_ALIGN.RIGHT)


def add_card(slide, x, y, w, h, title, lines, fill=SKY, accent=BLUE):
    shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill
    shape.line.color.rgb = accent
    shape.line.width = Pt(1.2)
    add_textbox(slide, title, x + 0.18, y + 0.16, w - 0.36, 0.3, 17, accent, True)
    add_bullets(slide, lines, x + 0.16, y + 0.58, w - 0.32, h - 0.7, 14.5, INK)


def add_image_placeholder(slide, x, y, w, h, title, detail):
    shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    shape.fill.solid()
    shape.fill.fore_color.rgb = RGBColor(247, 249, 251)
    shape.line.color.rgb = RGBColor(155, 169, 180)
    shape.line.width = Pt(1.4)
    add_textbox(slide, "SCREENSHOT PLACEHOLDER", x + 0.25, y + h / 2 - 0.35, w - 0.5, 0.28, 11, MUTED, True, PP_ALIGN.CENTER, "Arial")
    add_textbox(slide, title, x + 0.35, y + h / 2 + 0.1, w - 0.7, 0.35, 17, NAVY, True, PP_ALIGN.CENTER)
    add_textbox(slide, detail, x + 0.45, y + h / 2 + 0.52, w - 0.9, 0.5, 12, MUTED, False, PP_ALIGN.CENTER)


def add_diagram_box(slide, x, y, w, h, title, body, fill, accent):
    shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill
    shape.line.color.rgb = accent
    shape.line.width = Pt(1.4)
    add_textbox(slide, title, x + 0.15, y + 0.15, w - 0.3, 0.35, 15, accent, True, PP_ALIGN.CENTER)
    add_textbox(slide, body, x + 0.18, y + 0.62, w - 0.36, h - 0.75, 12.5, INK, False, PP_ALIGN.CENTER)


def arrow_shape(slide, x, y, w, h, color=LINE):
    shape = slide.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(x), Inches(y), Inches(w), Inches(h))
    shape.fill.solid()
    shape.fill.fore_color.rgb = color
    shape.line.fill.background()


def build_ppt():
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    # 1 Cover
    slide = prs.slides.add_slide(blank)
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = NAVY
    add_textbox(slide, "AI 知识推演", 0.8, 1.25, 7.3, 0.8, 39, WHITE, True)
    add_textbox(slide, "流程表单填写帮助 Demo", 0.84, 2.15, 8.5, 0.65, 28, RGBColor(194, 237, 224), True)
    add_textbox(slide, "基于简道云真实表单、SOP 检索与 LLM 生成的伴随式填写帮助", 0.86, 3.05, 7.5, 0.55, 17, RGBColor(222, 231, 237))
    add_card(slide, 8.7, 1.2, 3.5, 1.25, "核心闭环", ["划词 → 上下文 → SOP → LLM → 卡片"], MINT, TEAL)
    add_card(slide, 8.7, 2.75, 3.5, 1.25, "当前形态", ["本地 Web Demo + Edge/Chrome 插件"], SKY, BLUE)
    add_card(slide, 8.7, 4.3, 3.5, 1.25, "项目状态", ["Demo 闭环完成，具备演示与交付条件"], PALE_AMBER, AMBER)
    add_textbox(slide, "项目汇报", 0.86, 6.65, 2, 0.3, 11, RGBColor(194, 237, 224), True)
    add_textbox(slide, "2026.08", 10.8, 6.65, 1.8, 0.3, 11, RGBColor(194, 237, 224), False, PP_ALIGN.RIGHT)

    # 2 Agenda
    slide = prs.slides.add_slide(blank)
    add_header(slide, "汇报目录", "01 / 目录")
    agenda = [
        ("01", "背景与目标", "为什么要做表单填写帮助"),
        ("02", "产品与技术方案", "从划词到结构化智能提示"),
        ("03", "关键能力实现", "SOP、RAG、联动、历史案例、插件"),
        ("04", "验证与演示", "测试结果和截图替换位置"),
        ("05", "结论与展望", "当前完成度和下一步方向"),
    ]
    for i, (num, title, detail) in enumerate(agenda):
        y = 1.75 + i * 0.9
        add_textbox(slide, num, 1.0, y, 0.55, 0.35, 18, TEAL, True)
        add_textbox(slide, title, 1.8, y - 0.02, 3.0, 0.35, 19, NAVY, True)
        add_textbox(slide, detail, 5.2, y, 5.7, 0.3, 15, MUTED)
        line = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(1.8), Inches(y + 0.48), Inches(9.8), Inches(0.012))
        line.fill.solid()
        line.fill.fore_color.rgb = LINE
        line.line.fill.background()
    add_footer(slide, 2)

    # 3 Background
    slide = prs.slides.add_slide(blank)
    add_header(slide, "为什么需要伴随式填写帮助？", "02 / 背景与目标")
    add_card(slide, 0.75, 1.75, 3.7, 2.1, "用户痛点", ["字段背后对应业务制度", "规则分散在 SOP、合同和经验中", "用户需要频繁离开表单查资料"], PALE_RED, RED)
    add_card(slide, 4.8, 1.75, 3.7, 2.1, "产品设想", ["不离开当前表单", "划选不理解的字段或说明", "即时获得可解释、可追溯建议"], MINT, TEAL)
    add_card(slide, 8.85, 1.75, 3.7, 2.1, "项目目标", ["验证前后端 Demo 闭环", "验证 N 表单 : N SOP 扩展", "验证真实简道云插件接入"], SKY, BLUE)
    add_textbox(slide, "核心问题：如何把一段孤立的划词内容，恢复为“当前表单 + 当前字段 + 当前业务上下文”下的问题？", 1.0, 4.65, 11.2, 0.55, 23, NAVY, True, PP_ALIGN.CENTER)
    add_textbox(slide, "本项目的答案是：上下文采集 + 当前表单 SOP 隔离检索 + LLM 结构化生成 + 来源追溯。", 1.1, 5.45, 11, 0.45, 17, TEAL, False, PP_ALIGN.CENTER)
    add_footer(slide, 3)

    # 4 Concept
    slide = prs.slides.add_slide(blank)
    add_header(slide, "产品形态：从“划词翻译”走向业务 Agent", "03 / 产品方案")
    add_diagram_box(slide, 0.8, 2.0, 2.3, 1.4, "用户动作", "在简道云表单中划选字段或说明文字", SKY, BLUE)
    arrow_shape(slide, 3.2, 2.45, 0.65, 0.35)
    add_diagram_box(slide, 4.0, 2.0, 2.3, 1.4, "上下文理解", "识别 formId、字段、流程节点和可见数据", MINT, TEAL)
    arrow_shape(slide, 6.4, 2.45, 0.65, 0.35)
    add_diagram_box(slide, 7.2, 2.0, 2.3, 1.4, "知识推演", "检索 SOP、案例和一跳联动规则", PALE_AMBER, AMBER)
    arrow_shape(slide, 9.6, 2.45, 0.65, 0.35)
    add_diagram_box(slide, 10.4, 2.0, 2.3, 1.4, "智能反馈", "生成填写逻辑、注意事项与来源", PALE_RED, RED)
    add_textbox(slide, "为什么可以称为 Agent Demo？", 0.9, 4.35, 3.4, 0.35, 20, NAVY, True)
    add_bullets(slide, ["能够感知用户当前所处的业务环境", "能够自主选择当前表单知识和历史案例", "能够调用检索、LLM、SOP 原文等工具", "能够根据证据强弱选择回答或保守兜底"], 1.0, 4.85, 5.3, 1.65, 16, INK)
    add_textbox(slide, "当前仍属于 Demo 阶段：自主规划、权限判断和多步骤业务执行能力有待增强。", 7.0, 4.75, 5.1, 0.75, 19, RED, True, PP_ALIGN.CENTER)
    add_footer(slide, 4)

    # 5 Architecture
    slide = prs.slides.add_slide(blank)
    add_header(slide, "整体技术架构", "04 / 技术方案")
    slide.shapes.add_picture(str(ASSETS / "architecture.png"), Inches(0.8), Inches(1.65), width=Inches(11.75), height=Inches(5.25))
    add_footer(slide, 5)

    # 6 Flow
    slide = prs.slides.add_slide(blank)
    add_header(slide, "端到端业务链路", "05 / 核心链路")
    slide.shapes.add_picture(str(ASSETS / "assist_flow.png"), Inches(0.8), Inches(1.55), width=Inches(11.75), height=Inches(5.55))
    add_footer(slide, 6)

    # 7 SOP and RAG
    slide = prs.slides.add_slide(blank)
    add_header(slide, "SOP 与本地 RAG：先隔离，再检索", "06 / 关键能力")
    add_card(slide, 0.75, 1.75, 3.65, 3.6, "1. formId 隔离", ["每张表单拥有独立 SOP", "只检索当前表单语料", "避免同名字段跨表误召回"], SKY, BLUE)
    add_card(slide, 4.85, 1.75, 3.65, 3.6, "2. BM25 风格召回", ["Markdown 按标题切片", "字段名、划词内容和别名打分", "弱相关结果进入保守兜底"], MINT, TEAL)
    add_card(slide, 8.95, 1.75, 3.65, 3.6, "3. 来源可追溯", ["返回 source、title、chunkId、formId", "点击来源跳转 SOP 原文", "不把历史案例伪装成制度依据"], PALE_AMBER, AMBER)
    add_textbox(slide, "当前默认链路使用本地 RAG；RAGFlow 保留为可选外部检索能力，默认关闭。", 1.0, 6.1, 11.2, 0.45, 17, MUTED, False, PP_ALIGN.CENTER)
    add_footer(slide, 7)

    # 8 Relations and history
    slide = prs.slides.add_slide(blank)
    add_header(slide, "表单联动与历史填写案例", "07 / 关键能力")
    slide.shapes.add_picture(str(ASSETS / "relation_history.png"), Inches(0.8), Inches(1.55), width=Inches(11.75), height=Inches(5.45))
    add_footer(slide, 8)

    # 9 Plugin
    slide = prs.slides.add_slide(blank)
    add_header(slide, "真实简道云浏览器插件", "08 / 真实场景")
    add_image_placeholder(slide, 0.75, 1.7, 6.7, 4.75, "请替换为真实简道云插件截图", "建议截图：报价单或销售订单页面中划词后出现 AI 按钮和智能提示卡片")
    add_card(slide, 7.8, 1.75, 4.45, 1.45, "截图建议 1", ["展示真实表单字段和 AI 按钮位置"], SKY, BLUE)
    add_card(slide, 7.8, 3.45, 4.45, 1.45, "截图建议 2", ["展示历史填写案例和表单联动区域"], MINT, TEAL)
    add_card(slide, 7.8, 5.15, 4.45, 1.15, "截图建议 3", ["展示点击“来源出处”跳转 SOP 原文"], PALE_AMBER, AMBER)
    add_footer(slide, 9)

    # 10 Card content
    slide = prs.slides.add_slide(blank)
    add_header(slide, "智能提示卡片展示什么？", "09 / 输出设计")
    rows = [
        ("填写逻辑", "回答当前字段应该如何理解和填写", MINT, TEAL),
        ("注意事项", "展示边界、校验点和风险提醒", PALE_RED, RED),
        ("历史填写案例", "提供同表单历史记录作为参考样例", SKY, BLUE),
        ("表单联动", "展示关联表单规则和目标 SOP 强相关片段", PALE_AMBER, AMBER),
        ("来源出处", "支持跳转到 SOP 原文 chunk", RGBColor(240, 235, 248), RGBColor(140, 90, 168)),
        ("置信度 / 生成方式", "帮助用户判断证据强弱和回答来源", RGBColor(241, 244, 246), MUTED),
    ]
    for i, (label, detail, fill, accent) in enumerate(rows):
        y = 1.65 + i * 0.78
        shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.95), Inches(y), Inches(2.35), Inches(0.5))
        shape.fill.solid()
        shape.fill.fore_color.rgb = fill
        shape.line.color.rgb = accent
        add_textbox(slide, label, 1.1, y + 0.1, 2.05, 0.25, 15, accent, True, PP_ALIGN.CENTER)
        add_textbox(slide, detail, 3.7, y + 0.08, 7.7, 0.3, 16, INK)
    add_textbox(slide, "设计原则：SOP 是制度依据，历史案例是经验参考，LLM 直答必须明确标注不确定性。", 1.0, 6.45, 11.2, 0.4, 18, NAVY, True, PP_ALIGN.CENTER)
    add_footer(slide, 10)

    # 11 Validation
    slide = prs.slides.add_slide(blank)
    add_header(slide, "验证结果与交付状态", "10 / 验证")
    add_card(slide, 0.75, 1.7, 3.7, 2.0, "功能验证", ["7 张表单均有独立 SOP 和历史案例", "同步接口与 SSE 接口均返回案例", "插件与 Web Demo 均展示案例区域"], MINT, TEAL)
    add_card(slide, 4.8, 1.7, 3.7, 2.0, "自动化验证", ["历史案例专项测试通过", "原有测试集通过", "韧性测试、SSE 测试通过"], SKY, BLUE)
    add_card(slide, 8.85, 1.7, 3.7, 2.0, "构建验证", ["后端 compileall 通过", "前端 npm run build 通过", "插件脚本语法检查通过"], PALE_AMBER, AMBER)
    add_textbox(slide, "交付判断", 0.95, 4.55, 2.0, 0.35, 20, NAVY, True)
    add_textbox(slide, "项目已经完成 Demo 级闭环，具备本地 Web 演示、真实简道云插件演示和项目汇报条件。", 2.95, 4.53, 8.9, 0.55, 22, TEAL, True)
    add_textbox(slide, "仍需生产化补齐：真实历史数据接口、权限控制、数据脱敏、插件配置、监控和更稳健的页面元数据识别。", 1.0, 5.65, 11.1, 0.55, 18, RED, False, PP_ALIGN.CENTER)
    add_footer(slide, 11)

    # 12 Conclusion
    slide = prs.slides.add_slide(blank)
    add_header(slide, "项目结论与下一步", "11 / 总结")
    add_card(slide, 0.85, 1.8, 3.75, 3.0, "已经完成", ["划词交互入口", "N 表单 : N SOP", "本地 RAG + LLM", "一跳表单联动", "历史案例展示", "来源追溯与 SSE"], MINT, TEAL)
    add_card(slide, 4.8, 1.8, 3.75, 3.0, "主要结论", ["SOP 比通用术语库更贴合表单填写", "formId 是多表单隔离的核心", "案例能增强解释，但不能替代制度", "Agent 化重点在上下文、工具和权限"], SKY, BLUE)
    add_card(slide, 8.75, 1.8, 3.75, 3.0, "下一步", ["接入真实历史提交接口", "增加权限和数据脱敏", "增强 Agent 自主规划", "补充真实页面截图和演示材料"], PALE_AMBER, AMBER)
    add_textbox(slide, "一句话总结：让用户留在表单页面，也能获得有依据、有上下文、可追溯的填写帮助。", 1.0, 5.75, 11.2, 0.65, 25, NAVY, True, PP_ALIGN.CENTER)
    add_footer(slide, 12)

    ppt_path = OUT / "AI知识推演_流程表单填写帮助Demo_项目汇报.pptx"
    prs.save(ppt_path)
    return ppt_path


if __name__ == "__main__":
    make_architecture_png()
    make_flow_png()
    make_relation_png()
    ppt = build_ppt()
    print(ppt)
