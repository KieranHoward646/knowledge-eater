---
name: knowledge-eater
description: >-
  知识吞噬者。把公众号链接、网页链接或本地文件（txt/md/html/docx/pdf）
  抓取正文与图片，图片转文字（OCR），LLM 总结为结构化「知识沉淀」（核心要点 / 知识框架 / 实操指南 + 应用场景），
  输出浅色暖色毛玻璃 HTML 卡片（内嵌思维导图 / 流程图等 1~3 处纯 HTML 可视化）。
  触发词：知识沉淀、知识总结、总结这篇文章、把链接做成知识卡片、整理成知识、
  沉淀一下、做成知识卡片、提炼知识、知识吞噬。
---

# 知识吞噬者 Knowledge Eater

把任意链接或文件，变成一份可复用、可分享的「知识沉淀」暖色毛玻璃 HTML 卡片。

## 目标链路（五步）

```
输入(链接/文件) → 抓取+识图(正文+图片+OCR) → 总结沉淀(要点/框架/实操+场景) → 可视化 → 渲染(暖色毛玻璃 HTML)
```

## 工作流

### STEP 0 — 首次使用：指定产出存储位置（仅首次）
- 检查用户级配置 `~/.workbuddy/knowledge-eater.json` 是否存在：
  - **不存在（首次使用）**：向用户提问，让用户指定知识沉淀产出的**存储根目录**（绝对路径）。
    用 AskUserQuestion 提供默认候选（如「桌面/知识沉淀」「文档/知识沉淀」），用户也可填自定义路径。
    把结果写入 `~/.workbuddy/knowledge-eater.json`，格式 `{"output_dir": "<绝对路径>"}`。
  - **已存在**：读取 `output_dir`，跳过提问。
- 后续所有产出统一存到 `output_dir`：HTML 存 `<output_dir>/<标题>.html`，图片等素材存 `<output_dir>/assets/`。

### STEP 1 — 识别输入
- 判断输入是 **URL**（http/https，含 `mp.weixin.qq.com` 公众号）还是 **本地文件**（txt/md/html/docx/pdf）。
- 本地文件先确认路径存在；不存在则让用户补全。

### STEP 2 — 抓取 + 识图（一步完成）
调用 `scripts/extract.py --ocr`，一条命令完成正文提取、图片并发下载、OCR 识别与回填：

```bash
python scripts/extract.py "<链接或文件路径>" -o ./extracted --ocr
```

- 输出 JSON：`title`、`platform`、`content`（正文）、`images`（图片清单）、
  `merged_content`（正文 + OCR 文字按序回填，含 `【图片 N 文字】` 标记）。
- 内部优化（v1.1）：RapidOCR 模型只加载一次；图片**并发下载 + 并发 OCR**（8 线程，约 2x 提速）。
- 含图表 / 版式复杂的图片 → 改用视觉能力直接读图（Read 工具），能懂图表语义，质量更高。
- 若 `ok=false` 或 `content` 为空 → WebFetch 重试该链接；仍失败 → 请用户粘贴原文文本。

### STEP 3 — 总结成「知识沉淀 + 应用场景」（一次调用）
按 `references/summarize-prompt.md`，**一次 LLM 调用**把正文总结成完整 JSON：

- `one_line_summary` 一句话总结、`key_points` 核心要点（3~6 条）、
  `knowledge_framework` 知识框架（概念 + 关系）、`practical_guide` 实操指南、
  `key_data` 关键数据（可选）、`visualization_suggestions` 可视化建议（1~3 处，喂给 STEP 4）、
  `application_scenarios` 应用场景（3~5 个，已并入，无需二次调用）。

质量红线：忠于原文不编造、拒绝空话套话、要点给结论不给流水账、实操要可执行动作、场景要具体到人。

### STEP 4 — 可视化
从「知识沉淀」挑 **1~3 处**做可视化，按 `references/visualization-guide.md`：

1. **禁止 mermaid / 图片生成代码 / 图表库**，一律用纯 HTML + CSS 做可视化。
2. 用 `python scripts/viz.py <知识沉淀.json>` 把内容转成纯 HTML 片段（mindmap / flowchart / graph / chart），直接内嵌。
3. 脚本表达不了的特殊结构，照 guide 第三节模板手写 HTML。

每个可视化配一句图注，与内容强相关，非装饰。

### STEP 5 — 渲染 HTML
套用 `assets/template.html` 的暖色毛玻璃规范（见 `references/html-template.md`）：
- **浅色暖色**：米白渐变底 + 暖橙/珊瑚强调色，深棕文字。
- **毛玻璃**：`background: rgba(255,255,255,0.55)` + `backdrop-filter: blur(18px)`。
- **居中排版**：`max-width: 860px; margin: 0 auto`。
- **响应式**：手机竖屏单列、电脑横屏放宽，`@media` 断点 + `clamp()` 字号。
- 可视化是纯 HTML/CSS 内嵌片段，零依赖、零图片生成、不占内存、离线可开。
- **产出落盘**：HTML 存到 STEP 0 配置的 `output_dir`（`<output_dir>/<标题>.html`），图片等素材存 `<output_dir>/assets/`。
- 完成后用 present_files 预览，并保留原文链接与出处。

## 实现状态
- [x] v1.0 全链路：抓取 / OCR / 总结 / 可视化 / HTML 模板 / 端到端联调
- [x] v1.1 优化：summarize+scene 合并为一次 LLM 调用；`extract.py --ocr` 一步完成（并发下载 + 并发 OCR + 模型常驻，约 2x 提速）
- [x] v1.2 功能：首次使用引导——询问并持久化知识沉淀的存储位置（`~/.workbuddy/knowledge-eater.json`）

## 边界
- 仅用于个人学习研究，不绕过付费墙，HTML 保留出处。
- 抓取失败要降级，不编造内容；图片文字标注「建议核对」。
