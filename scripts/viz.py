#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
viz.py — 知识沉淀 Skill 的「可视化生成」环节 (P3 修订版)

把知识沉淀 JSON 转成 **纯 HTML/CSS 可视化片段**（不用 mermaid、不生成图片、
不占内存）。输出的 HTML 片段直接内嵌到 assets/template.html 的对应区块即可，
CSS 类名与 template.html 对齐（.mm-* 思维导图、.flow-* 流程图、.bars 柱状图）。

用法：
    python viz.py <知识沉淀.json>
    python viz.py <知识沉淀.json> --all   # 无 suggestion 时按内容兜底

输出：utf-8 JSON，visualizations 数组，每项含 {index, type, topic, html, caption}。
"""

import sys
import os
import json
import argparse
import html as _html

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def _e(text):
    """HTML 转义，避免概念名里的 < > & 破坏结构。"""
    if text is None:
        return ""
    return _html.escape(str(text).replace("\n", " ").strip())


def _short(text, n=24):
    if text is None:
        return ""
    t = str(text).replace("\n", " ").strip()
    return t if len(t) <= n else t[: n - 1] + "…"


# ---------------- 四种类型的 HTML 片段生成 ----------------

def build_mindmap(data):
    """思维导图：根节点 + 分支概念卡片（.mm 结构）。"""
    fw = data.get("knowledge_framework") or {}
    concepts = fw.get("core_concepts") or []
    topic = (data.get("visualization_suggestions") or [{}])[0].get("topic") \
        or _short(data.get("title", "核心主题"))
    branches = []
    for c in concepts:
        name = _short(c.get("name", ""), 16)
        exp = _short(c.get("explanation", ""), 28)
        branches.append(
            f'<div class="mm-branch"><div class="mm-card">'
            f'<div class="mm-name">{_e(name)}</div>'
            f'<div class="mm-exp">{_e(exp)}</div></div></div>'
        )
    return (
        f'<div class="mindmap"><div class="mm-root">{_e(topic)}</div>'
        f'<div class="mm-branches">{"".join(branches)}</div></div>'
    )


def build_flowchart(data):
    """流程图：步骤卡片 + 箭头（.flow 结构）。"""
    guide = data.get("practical_guide") or {}
    steps = guide.get("steps") or []
    parts = []
    for i, s in enumerate(steps):
        action = _short(s.get("action", f"步骤{i+1}"), 16)
        parts.append(
            f'<div class="flow-step"><span class="fs-no">{i+1}</span>{_e(action)}</div>'
        )
        if i < len(steps) - 1:
            parts.append('<div class="flow-arrow">→</div>')
    return f'<div class="flow">{"".join(parts)}</div>'


def build_graph(data):
    """关系图：中心主题 + 概念卡（标注 relation）。复用 .mm 结构。"""
    fw = data.get("knowledge_framework") or {}
    concepts = fw.get("core_concepts") or []
    topic = _short(data.get("title", "核心主题"), 16)
    branches = []
    for c in concepts:
        name = _short(c.get("name", ""), 16)
        rel = _short(c.get("relation", ""), 24)
        branches.append(
            f'<div class="mm-branch"><div class="mm-card">'
            f'<div class="mm-name">{_e(name)}</div>'
            f'<div class="mm-exp">{_e(rel)}</div></div></div>'
        )
    return (
        f'<div class="mindmap"><div class="mm-root">{_e(topic)}</div>'
        f'<div class="mm-branches">{"".join(branches)}</div></div>'
    )


def build_chart(data):
    """柱状图：横向条形（.bars 结构），数值需可转 float。"""
    kd = data.get("key_data") or []
    rows = []
    maxv = 0
    for item in kd:
        try:
            maxv = max(maxv, float(item.get("value", 0)))
        except (ValueError, TypeError):
            pass
    for item in kd:
        label = _short(item.get("label", ""), 12)
        try:
            v = float(item.get("value", 0))
            pct = int(v / maxv * 100) if maxv > 0 else 0
            rows.append(
                f'<div class="bar-row"><span class="bar-label">{_e(label)}</span>'
                f'<div class="bar-track"><div class="bar-fill" style="width:{pct}%"></div></div>'
                f'<span class="bar-val">{_e(str(item.get("value", v)))}</span></div>'
            )
        except (ValueError, TypeError):
            continue
    if not rows:
        return None
    return f'<div class="bars">{"".join(rows)}</div>'


BUILDERS = {
    "mindmap": build_mindmap,
    "flowchart": build_flowchart,
    "graph": build_graph,
    "chart": build_chart,
}


def main():
    ap = argparse.ArgumentParser(description="知识沉淀 Skill 可视化生成器（纯 HTML）")
    ap.add_argument("input", help="知识沉淀 JSON 文件")
    ap.add_argument("--all", action="store_true", help="无 suggestion 时按内容兜底生成")
    args = ap.parse_args()

    if not os.path.isfile(args.input):
        print(json.dumps({"ok": False, "error": f"文件不存在: {args.input}"}, ensure_ascii=False, indent=2))
        return
    with open(args.input, "r", encoding="utf-8") as f:
        data = json.load(f)

    suggestions = data.get("visualization_suggestions") or []
    visuals = []
    for sug in suggestions:
        t = sug.get("type", "mindmap")
        builder = BUILDERS.get(t)
        if builder is None:
            continue
        fragment = builder(data)
        if fragment is None:
            continue
        visuals.append({
            "index": sug.get("index", len(visuals) + 1),
            "type": t,
            "topic": sug.get("topic", ""),
            "html": fragment,
            "caption": sug.get("topic", ""),
        })

    if not visuals and args.all:
        fw = data.get("knowledge_framework") or {}
        if fw.get("core_concepts"):
            visuals.append({"index": 1, "type": "mindmap", "topic": "知识框架",
                            "html": build_mindmap(data), "caption": "知识框架"})
        elif (data.get("practical_guide") or {}).get("steps"):
            visuals.append({"index": 1, "type": "flowchart", "topic": "实操步骤",
                            "html": build_flowchart(data), "caption": "实操步骤"})

    print(json.dumps({"ok": True, "visualizations": visuals}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
