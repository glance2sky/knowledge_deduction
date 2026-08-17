# 项目汇报交付物

本目录包含“AI 知识推演-流程表单填写帮助 Demo”的项目汇报材料。

## 文件说明

- `AI知识推演_流程表单填写帮助Demo_项目汇报.pptx`：12 页项目汇报文件。
- `assets/architecture.png`：整体技术架构信息图。
- `assets/assist_flow.png`：划词到智能提示的端到端流程图。
- `assets/relation_history.png`：表单联动与历史填写案例关系图。
- `generate_presentation.py`：PPT 和信息图的可复现生成脚本。

## 重新生成

在项目根目录执行：

```powershell
python deliverables\generate_presentation.py
```

运行前需要安装：

```powershell
pip install python-pptx Pillow
```

## 替换真实截图

当前 PPT 第 9 页“真实简道云浏览器插件”只保留了截图占位框，暂未嵌入真实简道云页面截图。

后续建议补充以下截图：

1. 报价单或销售订单填写页面；
2. 划词后出现 AI 按钮和智能提示卡片；
3. 智能卡片中的历史案例、表单联动和来源出处；
4. 点击来源出处后跳转到 SOP 原文的页面。

替换截图后，可直接在 PowerPoint 中覆盖占位框，也可以修改 `generate_presentation.py` 中第 9 页的 `add_image_placeholder(...)`，改为 `slide.shapes.add_picture(...)` 后重新生成。

## 说明

信息图采用本地 Pillow 绘制，便于在没有外部设计软件的环境中稳定复现。PPT 内容基于当前项目文档和已实现的 Demo 能力整理，生产化能力边界已在“验证结果与交付状态”页说明。
