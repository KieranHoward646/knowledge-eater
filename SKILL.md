---
name: knowledge-eater
description: >-
  知识吞噬者。把公众号链接、网页链接或本地文件（txt/md/html/docx/pdf）
  抓取正文与图片，图片转文字（OCR），LLM 总结为结构化「知识沉淀」（核心要点 / 知识框架 / 实操指南），
  附应用场景与用法，输出浅色暖色毛玻璃 HTML 卡片（内嵌思维导图 / 流程图等 1~3 处纯 HTML 可视化）。
  触发词：知识沉淀、知识总结、总结这篇文章、把链接做成知识卡片、整理成知识、
  沉淀一下、做成知识卡片、提炼知识、知识吞噬。
---

# 知识吞噬者 Knowledge Eater

把任意链接或文件，变成一份可复用、可分享的「知识沉淀」暖色毛玻璃 HTML 卡片。

## 目标链路（五步）

```
输入(链接/文件) → 抓取(正文+图片) → 图片转文字 → 总结沉淀(要点/框架/实操) → 渲染(暖色毛玻璃 HTML + 可视化)
```

## 工作流

### STEP 1 — 识别输入
- 判断输入是 **URL**（http/https，含 `mp.weixin.qq.com` 公众号）还是 **本地文件**（txt/md/html/docx/pdf）。
- 本地文件先确认路径存在；不存在则让用户补全。

### STEP 2 — 抓取正文 + 图片（P0 已实现）
调用 `scripts/extract.py`，一条命令完成正文提取与图片落地：

```bash
python scripts/extract.py "<链接或文件路径>" -o ./extracted
```

- 输出 JSON：`title`（标题）、`platform`（wechat/web/txt/md/html/docx/pdf）、
  `content`（纯文本正文）、`images`（图片清单，含 `local_path`）。
- 若 `ok=false` 或 `content` 为空：
  1. 公众号/网页 → 用 WebFetch 重试该链接；
  2. 仍失败 → 请用户粘贴原文文本。

### STEP 3 — 图片转文字（OCR）
决策规则（二选一）：
- **含图表 / 版式复杂的图片** → 用视觉能力直接读图（agent 的 Read 工具），能懂图表语义，质量更高。
- **纯文字截图 / 扫描件 / 批量** → 用本地 **RapidOCR**（PP-OCRv6 模型，中文识别同 PaddleOCR 源，零新增依赖）：

  ```bash
  # 直接 OCR 图片 / 目录
  python scripts/ocr.py img1.png img2.jpg
  python scripts/ocr.py --dir ./extracted/images
  # 推荐：接受抓取结果，OCR 图片并按出现顺序回填正文
  python scripts/ocr.py --extract ./extract.json
  ```

- `--extract` 模式输出 `merged_content`：正文 + 每张图的文字以 `【图片 N 文字】` 标记回填；无文字的图自动跳过。
- 回填文字建议标注「来自图片，建议核对」。

### STEP 4 — 总结成「知识沉淀」
按 `references/summarize-prompt.md` 的 Prompt，把正文（含 OCR 回填文字）总结成**结构化 JSON**：

- `one_line_summary` 一句话总结、`key_points` 核心要点（3~6 条）、
  `knowledge_framework` 知识框架（概念 + 关系）、`practical_guide` 实操指南、
  `key_data` 关键数据（可选）、`visualization_suggestions` 可视化建议（1~3 处，喂给 STEP 6）。

质量红线：忠于原文不编造、拒绝空话套话、要点给结论不给流水账、实操要可执行动作。

### STEP 5 — 应用场景（置底）
按 `references/scene-prompt.md`，基于上面的知识沉淀生成 3~5 个应用场景
（`application_scenarios`），每个含「谁 + 什么情境 + 2~4 个具体步骤」，放在文档最后。

### STEP 6 — 可视化
从「知识沉淀」挑 **1~3 处**做可视化，按 `references/visualization-guide.md`：

1. **禁止 mermaid / 图片生成代码 / 图表库**，一律用纯 HTML + CSS 做可视化。
2. 用 `python scripts/viz.py <知识沉淀.json>` 把内容转成纯 HTML 片段（mindmap / flowchart / graph / chart），直接内嵌。
3. 脚本表达不了的特殊结构，照 guide 第三节模板手写 HTML。

每个可视化配一句图注，与内容强相关，非装饰。

### STEP 7 — 渲染 HTML
套用 `assets/template.html` 的暖色毛玻璃规范（见 `references/html-template.md`）：
- **浅色暖色**：米白渐变底 + 暖橙/珊瑚强调色，深棕文字。
- **毛玻璃**：`background: rgba(255,255,255,0.55)` + `backdrop-filter: blur(18px)`。
- **居中排版**：`max-width: 860px; margin: 0 auto`。
- **响应式**：手机竖屏单列、电脑横屏放宽，`@media` 断点 + `clamp()` 字号。
- 可视化是纯 HTML/CSS 内嵌片段，零依赖、零图片生成、不占内存、离线可开。
- 完成后用 present_files 预览，并保留原文链接与出处。

## 实现状态
- [x] P0 抓取（`scripts/extract.py`：网页/微信/本地 txt/md/html/docx/pdf）
- [x] P1 OCR（`scripts/ocr.py`：RapidOCR 本地后端 + 图片文字回填）
- [x] P2 总结 Prompt（`references/summarize-prompt.md` + `scene-prompt.md`）
- [x] P3 可视化（`scripts/viz.py` + `references/visualization-guide.md`）
- [x] P4 HTML 模板（`assets/template.html` + `references/html-template.md`）
- [ ] P5 端到端联调

## 边界
- 仅用于个人学习研究，不绕过付费墙，HTML 保留出处。
- 抓取失败要降级，不编造内容；图片文字标注「建议核对」。
