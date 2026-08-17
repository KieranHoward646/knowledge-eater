# 可视化生成规范

> 用途：SKILL.md STEP 6 调用。把「知识沉淀」里的 1~3 处内容做成可视化。
> 配套脚本：`scripts/viz.py`（把知识沉淀 JSON 转成纯 HTML/CSS 片段）。

---

## 一、核心铁律（务必遵守）

1. **禁止 mermaid、禁止任何图片生成代码、禁止引入图表库**——一律用**纯 HTML + CSS** 手写/生成可视化。
2. 理由：纯 HTML/CSS 零依赖、零网络、零内存开销、样式完全可控、天然贴合「浅色暖色毛玻璃」风格、响应式最稳。
3. 可视化就是普通 HTML 元素（div/span/flex + CSS 边框/背景），不是图片，不是 SVG，不是 JS 渲染。

## 二、生成方式

优先用 `viz.py` 把内容转成 HTML 片段，直接内嵌到 HTML 对应区块：

```bash
python scripts/viz.py <知识沉淀.json>     # 按 visualization_suggestions 生成
python scripts/viz.py <知识沉淀.json> --all
```

输出 `visualizations[].html` 就是可直接内嵌的 HTML 片段（类名与 `assets/template.html` 的 CSS 对齐）。若结构特殊、脚本表达不了，就照下面的模板**手写 HTML**。

## 三、四种类型的 HTML/CSS 模板

### 1. mindmap 思维导图（概念体系）

```html
<div class="mindmap">
  <div class="mm-root">核心主题</div>
  <div class="mm-branches">
    <div class="mm-branch">
      <div class="mm-card">
        <div class="mm-name">概念名</div>
        <div class="mm-exp">一句话解释</div>
      </div>
    </div>
    <!-- 更多 .mm-branch ... -->
  </div>
</div>
```

```css
.mindmap { text-align: center; margin: 22px 0 6px; }
.mm-root {
  display: inline-block;
  background: linear-gradient(135deg, #F08A4B, #FF7A5C);
  color: #fff; font-weight: 600;
  padding: 10px 26px; border-radius: 999px; font-size: 15px;
}
.mm-branches { display: flex; flex-wrap: wrap; justify-content: center; gap: 12px; margin-top: 22px; }
.mm-branch { flex: 1 1 150px; max-width: 210px; position: relative; padding-top: 14px; }
.mm-branch::before { content: ""; position: absolute; top: 0; left: 50%; width: 2px; height: 14px; background: #F08A4B; }
.mm-branch::after { content: ""; position: absolute; top: 10px; left: 50%; transform: translateX(-50%); width: 8px; height: 8px; border-radius: 50%; background: #FF7A5C; }
.mm-card { background: rgba(255,255,255,0.55); border: 1px solid rgba(255,255,255,0.7); border-radius: 12px; padding: 12px 14px; height: 100%; }
.mm-name { font-weight: 600; font-size: 14px; color: #4A3728; }
.mm-exp { font-size: 12px; color: #8A7565; margin-top: 4px; line-height: 1.5; }
```

### 2. flowchart 流程图（步骤流程）

```html
<div class="flow">
  <div class="flow-step"><span class="fs-no">1</span>步骤一</div>
  <div class="flow-arrow">→</div>
  <div class="flow-step"><span class="fs-no">2</span>步骤二</div>
  <!-- ... -->
</div>
```

```css
.flow { display: flex; align-items: center; justify-content: center; flex-wrap: wrap; gap: 8px; margin: 22px 0 6px; }
.flow-step {
  display: flex; align-items: center; gap: 7px;
  background: rgba(255,255,255,0.55);
  border: 1px solid rgba(240,138,75,0.35);
  border-radius: 10px; padding: 10px 14px;
  font-size: 13px; font-weight: 500; color: #4A3728;
}
.fs-no { width: 20px; height: 20px; border-radius: 50%; background: #FFD89B; color: #4A3728; font-size: 12px; font-weight: 600; display: flex; align-items: center; justify-content: center; }
.flow-arrow { color: #F08A4B; font-size: 18px; font-weight: 600; }
```

### 3. graph 关系图

结构同 mindmap（中心主题 + 概念卡），只是卡片里放「概念名 + 关系说明」：

```html
<div class="mm-branch">
  <div class="mm-card">
    <div class="mm-name">概念名</div>
    <div class="mm-exp">与中心/其它概念的关系</div>
  </div>
</div>
```

### 4. chart 柱状图（数据对比）

```html
<div class="bars">
  <div class="bar-row">
    <span class="bar-label">标签</span>
    <div class="bar-track"><div class="bar-fill" style="width:70%"></div></div>
    <span class="bar-val">70</span>
  </div>
  <!-- ... -->
</div>
```

```css
.bars { display: flex; flex-direction: column; gap: 10px; margin: 22px 0 6px; }
.bar-row { display: flex; align-items: center; gap: 12px; }
.bar-label { flex: 0 0 90px; font-size: 13px; color: #4A3728; text-align: right; }
.bar-track { flex: 1; height: 16px; background: rgba(255,255,255,0.5); border-radius: 8px; overflow: hidden; }
.bar-fill { height: 100%; background: linear-gradient(90deg, #F08A4B, #FF7A5C); border-radius: 8px; }
.bar-val { flex: 0 0 40px; font-size: 13px; color: #4A3728; }
```

## 四、暖色配色（与 HTML 主题一致）

| 元素 | 色值 |
|---|---|
| 根节点/强调 | 暖橙→珊瑚渐变 `#F08A4B → #FF7A5C` |
| 卡片填充 | `rgba(255,255,255,0.55)` |
| 卡片边框 | `rgba(255,255,255,0.7)` / `rgba(240,138,75,0.35)` |
| 连线/箭头/序号底 | `#F08A4B` / `#FF7A5C` / `#FFD89B` |
| 文字 | 暖棕 `#4A3728`，次要 `#8A7565` |

## 五、质量要求（硬性）

1. **1~3 处**，宁少勿滥；每处配一句**图注**（caption）。
2. 图与内容强相关，是「画出来确实更清楚」的内容，不是装饰。
3. 节点文字**精简**（viz.py 已自动截断 16~28 字）。
4. 响应式：`.mm-branches` / `.flow` 用 `flex-wrap: wrap`，手机竖屏自动换行不溢出。
5. 浅底深字（`#4A3728` 在暖米白底上），保证可读。

## 六、示例

`examples/sample-knowledge.json` → `viz.py` 产出两处纯 HTML 片段：
1. mindmap「问题层级决定成就」——根节点 + 4 个概念卡片。
2. flowchart「站在重要问题旁的四个步骤」——4 个步骤卡 + 箭头。

完整成品见 `assets/template.html`（图① 图② 已内嵌）。
