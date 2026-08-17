#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ocr.py — 知识沉淀 Skill 的「图片转文字」环节 (P1)

后端：RapidOCR（PP-OCRv6 模型的 ONNX 版，中文识别同 PaddleOCR 源，无需 PaddlePaddle）
依赖：rapidocr + onnxruntime（用户本地已装，零新增）

三种用法：
  1) 直接 OCR 图片：      python ocr.py img1.jpg img2.png
  2) OCR 整个目录：       python ocr.py --dir ./extracted/images
  3) 接受抓取结果并回填： python ocr.py --extract ./extract.json
     —— 读 extract.py 的 JSON，OCR 其中的 images，把图片文字以
        「【图片 N 文字】」标记按出现顺序回填到正文，输出 merged_content。

输出：utf-8 JSON，结构见 main() 末尾。

说明（决策规则，见 SKILL.md STEP 3）：
  - 含图表/版式复杂的图片 → 优先用视觉能力直接读图（agent 的 Read），质量更高；
  - 纯文字截图 / 扫描件 / 批量 → 用本脚本的 RapidOCR 本地后端。
"""

import sys
import os
import json
import argparse
import logging

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

# 抑制 RapidOCR 的 INFO 日志，避免污染 stdout 的 JSON
logging.getLogger().setLevel(logging.WARNING)

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".tif", ".tiff"}


def get_engine():
    """加载 RapidOCR 引擎（单例）。不可用返回 None。"""
    try:
        from rapidocr import RapidOCR
        # Global.log_level=ERROR 关闭 RapidOCR 的 INFO 日志，避免污染 stdout
        return RapidOCR(params={"Global.log_level": "ERROR"})
    except Exception as e:
        return None


def ocr_image(engine, path):
    """OCR 单张图，返回 {path, text, lines, scores, error?}。"""
    out = {"path": str(path), "text": "", "lines": [], "scores": []}
    try:
        res = engine(str(path))
        txts = list(res.txts or [])
        scores = list(res.scores or [])
        out["lines"] = txts
        out["scores"] = scores
        out["text"] = "\n".join(t for t in txts if t and t.strip())
        return out
    except Exception as e:
        out["error"] = str(e)
        return out


def ocr_many(engine, paths):
    results = []
    for p in paths:
        if not os.path.isfile(p):
            results.append({"path": str(p), "text": "", "lines": [], "scores": [], "error": "文件不存在"})
            continue
        results.append(ocr_image(engine, p))
    return results


def collect_images_from_dir(d):
    imgs = []
    for name in sorted(os.listdir(d)):
        if os.path.splitext(name)[1].lower() in IMAGE_EXTS:
            imgs.append(os.path.join(d, name))
    return imgs


def fill_back(extract_result, ocr_results):
    """把 OCR 文字按图片出现顺序回填到正文，用【图片 N 文字】标记。"""
    content = extract_result.get("content", "")
    blocks = []
    for i, ocr in enumerate(ocr_results, start=1):
        if ocr.get("text"):
            blocks.append(f"\n\n【图片 {i} 文字】\n{ocr['text']}")
    merged = content.rstrip() + "".join(blocks)
    return merged


def main():
    ap = argparse.ArgumentParser(description="知识沉淀 Skill 图片转文字模块（RapidOCR）")
    ap.add_argument("images", nargs="*", help="图片路径（可多个）")
    ap.add_argument("--dir", help="OCR 目录下所有图片")
    ap.add_argument("--extract", help="接受 extract.py 输出的 JSON 文件，OCR 图片并回填正文")
    args = ap.parse_args()

    if args.extract:
        # 模式 3：接受抓取结果
        if not os.path.isfile(args.extract):
            print(json.dumps({"ok": False, "error": f"extract 文件不存在: {args.extract}"}, ensure_ascii=False, indent=2))
            return
        with open(args.extract, "r", encoding="utf-8") as f:
            extract_result = json.load(f)
        engine = get_engine()
        if engine is None:
            print(json.dumps({
                "ok": False,
                "error": "RapidOCR 不可用，请改用视觉能力直接读图（见 SKILL.md STEP 3）",
                "extract": extract_result,
            }, ensure_ascii=False, indent=2))
            return
        img_paths = [im.get("local_path") for im in extract_result.get("images", []) if im.get("local_path")]
        ocr_results = ocr_many(engine, img_paths) if img_paths else []
        merged = fill_back(extract_result, ocr_results)
        print(json.dumps({
            "ok": True,
            "title": extract_result.get("title", ""),
            "content": extract_result.get("content", ""),
            "ocr_images": ocr_results,
            "merged_content": merged,
        }, ensure_ascii=False, indent=2))
        return

    # 模式 1 / 2：直接 OCR 图片
    paths = list(args.images)
    if args.dir:
        paths += collect_images_from_dir(args.dir)
    if not paths:
        print(json.dumps({"ok": False, "error": "未提供图片：请传图片路径、--dir 或 --extract"}, ensure_ascii=False, indent=2))
        return

    engine = get_engine()
    if engine is None:
        print(json.dumps({
            "ok": False,
            "error": "RapidOCR 不可用，请改用视觉能力直接读图（见 SKILL.md STEP 3）",
            "images": paths,
        }, ensure_ascii=False, indent=2))
        return

    results = ocr_many(engine, paths)
    print(json.dumps({"ok": True, "results": results}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
