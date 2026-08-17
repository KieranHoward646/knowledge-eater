# 暖色毛玻璃 HTML 模板规范

> 用途：SKILL.md STEP 7 调用。把「知识沉淀 + 可视化」装进浅色暖色毛玻璃 HTML 卡片。
> 基准模板：`assets/template.html`（已用示例数据填充，打开即是成品效果）。

---

## 一、色彩系统（浅色 + 暖色）

| 用途 | CSS 变量 | 色值 |
|---|---|---|
| 页面背景 | 渐变 | `#FFF8F0 → #FFEFE0 → #FFF3E6`（暖米白渐变） |
| 毛玻璃卡片 | `--glass` | `rgba(255,255,255,0.55)` + `blur(18px)` |
| 卡片边框 | `--glass-border` | `rgba(255,255,255,0.6)` |
| 正文文字 | `--ink` | `#4A3728`（暖棕，浅底深字） |
| 次要文字 | `--ink-soft` | `#8A7565` |
| 主强调 | `--accent` | `#F08A4B`（暖橙） |
| 次强调 | `--coral` | `#FF7A5C`（珊瑚） |
| 辅助色 | `--cream` / `--peach` | `#FFD89B` / `#FFB4A2` |

## 二、毛玻璃实现（核心）

```css
.glass {
  background: rgba(255, 255, 255, 0.55);
  backdrop-filter: blur(18px) saturate(140%);
  -webkit-backdrop-filter: blur(18px) saturate(140%);
  border: 1px solid rgba(255, 255, 255, 0.6);
  border-radius: 20px;
  box-shadow: 0 8px 32px rgba(240, 138, 75, 0.10);
}
```

## 三、页面结构（从上到下）

| 区块 | 内容来源（JSON 字段） | 可视化 |
|---|---|---|
| Hero（居中） | badge + `title` + `meta` + `one_line_summary` | — |
| 核心要点 | `key_points`（数字圆点列表） | — |
| 知识框架 | `core_concepts` + `overview` | 可视化① mindmap/graph |
| 实操指南 | `practical_guide.steps`（act/det/cau） | 可视化② flowchart |
| 关键数据（可选） | `key_data` | 可视化③ chart |
| 应用场景（置底） | `application_scenarios`（scenario/target/usage/steps） | — |
| Footer | 原文出处 + 版权说明 | — |

## 四、布局与响应式

- **居中排版**：`.container { max-width: 860px; margin: 0 auto; }`
- **字号自适应**：标题 `clamp(22px, 4.2vw, 30px)`，正文 16px。
- **手机竖屏**（`@media (max-width: 640px)`）：卡片内边距缩小、字号 14px、概念网格转单列。
- **电脑横屏**：概念网格 `repeat(auto-fit, minmax(220px, 1fr))` 多列排布。
- 可视化 `.mm-branches` / `.flow` 用 `flex-wrap: wrap`，手机竖屏自动换行不溢出。

## 五、可视化嵌入（纯 HTML/CSS）

1. 用 `scripts/viz.py` 生成纯 HTML 片段，或按 `visualization-guide.md` 第三节模板手写。
2. 直接把片段内嵌到对应区块（`.mindmap` / `.flow` / `.bars`），配一句 `caption` 图注。
3. **零 JS、零图片、零外部依赖**——不占内存、离线可开、不引入 mermaid 或任何图表库。

## 六、数据填充规则（agent 复用）

- 以 `assets/template.html` 为骨架，按 JSON 字段替换正文：
  - `{{title}}` → hero 的 `<h1>`
  - `key_points[]` → 遍历生成 `<li><span class="num">i</span><span class="txt">...</span></li>`
  - `core_concepts[]` → 遍历生成 `.concept` 卡片
  - `practical_guide.steps[]` → 遍历生成 `.steps li`
  - `application_scenarios[]` → 遍历生成 `.scene`
- 可视化 HTML 片段由 `scripts/viz.py` 生成，直接内嵌到对应区块。
- `key_data` 为空时，直接省略「关键数据」区块。

## 七、质量要求

1. **浅底深字**：任何文字都要在浅色背景上可读（`#4A3728`），禁止深色背景。
2. **不能只有文字**：至少内嵌 1 处可视化（有图有真相）。
3. **手机/电脑都要好看**：改动后两个断点都检查一遍。
4. **保留出处**：Footer 必须写原文来源与链接，尊重版权。
