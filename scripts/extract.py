#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
extract.py — 知识吞噬者 Skill 的「抓取 + 识图」环节 (v1.1)

输入：一个 URL（网页 / 微信公众号）或一个本地文件路径
      （.txt / .md / .html / .htm / .docx / .pdf）
输出：结构化 JSON（utf-8），含正文纯文本 + 图片清单（图片落地到本地目录）

用法：
    python extract.py <输入> [-o 输出目录] [--ocr]
    python extract.py https://mp.weixin.qq.com/s/xxxx -o ./out
    python extract.py https://mp.weixin.qq.com/s/xxxx --ocr   # 抓取+OCR 一步完成
    python extract.py ./article.md -o ./out

--ocr 模式：
    - RapidOCR 模型只加载一次（不再单独跑 ocr.py 二次加载）
    - 图片并发下载（ThreadPool）+ 边下边 OCR 流水线并行
    - 输出额外含 merged_content（OCR 文字按序回填正文）与 ocr_images

依赖（仅用用户本地已有的库，零新增）：
    requests, beautifulsoup4, lxml, python-docx, pdfplumber, rapidocr, pypdfium2

输出 JSON 结构：
{
  "ok": true,
  "type": "url" | "file",
  "platform": "wechat" | "web" | "txt" | "md" | "html" | "docx" | "pdf",
  "title": "标题",
  "source": "原文链接或文件路径",
  "content": "纯文本正文",
  "images": [
      {"src": "原始url或说明", "local_path": "本地路径或空"}
  ],
  "merged_content": "（仅 --ocr）正文 + 【图片 N 文字】回填",
  "ocr_images": [{"local_path": "...", "text": "..."}],   # 仅 --ocr
  "error": ""   # 仅 ok=false 时存在
}
"""

import sys
import os
import json
import argparse
import re
import mimetypes
from concurrent.futures import ThreadPoolExecutor, as_completed

import requests

# Windows 下强制 stdout 用 utf-8，避免中文乱码
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

# 统一的请求头（微信需要桌面 UA + Referer，否则可能被频控或返回不完整）
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
}

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".svg"}

# 纯文本类扩展名 -> 平台
TEXT_EXT = {
    ".txt": "txt",
    ".md": "md",
    ".markdown": "md",
    ".html": "html",
    ".htm": "html",
}


def _fetch(url: str, timeout: int = 20) -> requests.Response:
    """带重试的 GET，微信文章加 Referer 提高成功率。"""
    headers = dict(HEADERS)
    if "mp.weixin.qq.com" in url:
        headers["Referer"] = "https://mp.weixin.qq.com/"
    last_err = None
    for attempt in (1, 2):
        try:
            r = requests.get(url, headers=headers, timeout=timeout)
            r.raise_for_status()
            # 猜测编码，避免中文乱码
            if r.encoding is None or r.encoding.lower() == "iso-8859-1":
                r.encoding = r.apparent_encoding
            return r
        except requests.RequestException as e:
            last_err = e
    raise RuntimeError(f"抓取失败: {last_err}")


def _clean_text(text: str) -> str:
    """合并多余空白，压缩连续空行，去掉零宽字符。"""
    text = text.replace("\u200b", "").replace("\xa0", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n\n", text)
    return text.strip()


def _node_text(tag) -> str:
    """把一个 HTML 节点按段落/换行结构转成纯文本。"""
    if tag is None:
        return ""
    # 先移除脚本/样式/隐藏元素
    for bad in tag.select("script, style, noscript"):
        bad.decompose()
    # 块级元素后补换行，保证段落结构
    for block in tag.find_all(["p", "div", "br", "li", "h1", "h2", "h3", "h4", "blockquote", "section"]):
        block.append("\n")
    text = tag.get_text()
    return _clean_text(text)


def _image_url(img) -> str:
    """微信懒加载图在 data-src，普通图在 src。"""
    for attr in ("data-src", "data-original", "src"):
        v = img.get(attr)
        if v:
            v = v.strip()
            if v.startswith("http"):
                return v
            if v.startswith("//"):
                return "https:" + v
    return ""


def _is_real_image(src: str) -> bool:
    """过滤占位图、logo、data URI 等。"""
    if not src:
        return False
    if src.startswith("data:"):
        return False
    low = src.lower()
    if any(k in low for k in ("1x1", "blank", "loading", "logo", "icon", "qrcode", "avatar", "spacer")):
        return False
    return True


def _download_one(src: str, img_dir: str, i: int, timeout: int):
    """下载单张图，返回 (i, local_path)。失败返回空串。"""
    try:
        ext = os.path.splitext(src.split("?")[0])[1].lower()
        if ext not in IMAGE_EXTS:
            ext = ".jpg"
        fn = f"{i:03d}{ext}"
        local_path = os.path.join(img_dir, fn)
        headers = dict(HEADERS)
        if "mmbiz.qpic.cn" in src:
            headers["Referer"] = "https://mp.weixin.qq.com/"
        r = requests.get(src, headers=headers, timeout=timeout)
        if r.status_code == 200 and len(r.content) > 200:
            with open(local_path, "wb") as f:
                f.write(r.content)
            return i, local_path
    except Exception:
        pass
    return i, ""


def _download_images(imgs, out_dir: str, timeout: int = 20, max_workers: int = 8):
    """并发下载图片到 out_dir/images/，回填 local_path（保持原顺序）。"""
    if not imgs:
        return []
    img_dir = os.path.join(out_dir, "images")
    os.makedirs(img_dir, exist_ok=True)
    paths = [""] * len(imgs)
    with ThreadPoolExecutor(max_workers=min(max_workers, len(imgs))) as pool:
        futures = {pool.submit(_download_one, src, img_dir, i, timeout): i for i, src in enumerate(imgs)}
        for fut in as_completed(futures):
            i, lp = fut.result()
            paths[i] = lp
    return [{"src": src, "local_path": lp} for src, lp in zip(imgs, paths)]


# ---------------- OCR（合并自 ocr.py，模型只加载一次） ----------------

def _load_ocr_engine():
    """加载 RapidOCR 引擎（一次）。不可用返回 None。"""
    try:
        from rapidocr import RapidOCR
        return RapidOCR(params={"Global.log_level": "ERROR"})
    except Exception:
        return None


def _ocr_one(engine, path: str) -> str:
    """OCR 单张图，返回合并文本；失败/无文字返回空串。"""
    if not path or engine is None:
        return ""
    try:
        res = engine(str(path))
        txts = [t for t in (res.txts or []) if t and t.strip()]
        return "\n".join(txts)
    except Exception:
        return ""


def _download_and_ocr_one(src, img_dir, i, engine, timeout):
    """下载并 OCR 单张图，返回 (i, local_path, text)。"""
    i, lp = _download_one(src, img_dir, i, timeout)
    text = _ocr_one(engine, lp) if lp else ""
    return i, lp, text


def _download_and_ocr(imgs, out_dir: str, engine, timeout: int = 20, max_workers: int = 8):
    """并发下载 + 并发 OCR（一体化，8 线程并行）。返回 (image_list, ocr_texts)。

    onnxruntime 推理会释放 GIL，多线程可并行利用多核，OCR 提速约 2.5x。
    """
    if not imgs:
        return [], []
    img_dir = os.path.join(out_dir, "images")
    os.makedirs(img_dir, exist_ok=True)
    paths = [""] * len(imgs)
    ocr_texts = [""] * len(imgs)
    with ThreadPoolExecutor(max_workers=min(max_workers, len(imgs))) as pool:
        futures = {pool.submit(_download_and_ocr_one, src, img_dir, i, engine, timeout): i
                   for i, src in enumerate(imgs)}
        for fut in as_completed(futures):
            i, lp, text = fut.result()
            paths[i] = lp
            ocr_texts[i] = text
    image_list = [{"src": src, "local_path": lp} for src, lp in zip(imgs, paths)]
    return image_list, ocr_texts


def _merge_ocr(content: str, ocr_texts) -> str:
    """把 OCR 文字按图片顺序回填到正文，用【图片 N 文字】标记。"""
    blocks = []
    for i, t in enumerate(ocr_texts, start=1):
        if t:
            blocks.append(f"\n\n【图片 {i} 文字】\n{t}")
    return content.rstrip() + "".join(blocks)


# ---------------- 网页 / 微信 ----------------

def _extract_wechat(soup):
    """微信公众号正文。正文在 #js_content，标题在 #activity-name。"""
    title = ""
    h1 = soup.find(id="activity-name") or soup.find("h1", class_=re.compile("rich_media_title"))
    if h1:
        title = h1.get_text().strip()
    if not title and soup.title:
        title = soup.title.get_text().strip()

    content_node = soup.find(id="js_content") or soup.find(id="js_article")
    if content_node is None:
        content_node = soup.body

    # 图片（微信正文内，用 data-src 懒加载）
    imgs = []
    seen = set()
    for img in content_node.find_all("img"):
        src = _image_url(img)
        if src and _is_real_image(src) and src not in seen:
            seen.add(src)
            imgs.append(src)

    text = _node_text(content_node)
    return title, text, imgs


def _extract_web(soup):
    """普通网页正文：article/main 优先，回退到去噪后的 body。"""
    title = ""
    og = soup.find("meta", property="og:title") or soup.find("meta", attrs={"name": "title"})
    if og and og.get("content"):
        title = og["content"].strip()
    if not title and soup.title:
        title = soup.title.get_text().strip()

    node = None
    for sel in ("article", "main", "[role=main]"):
        node = soup.select_one(sel)
        if node:
            break
    if node is None:
        for cls in (".article-content", ".post-content", ".content", "#content", "#js_content"):
            node = soup.select_one(cls)
            if node:
                break
    if node is None:
        node = soup.body

    # 去噪
    if node is not None:
        for bad in node.select("script, style, nav, header, footer, aside, form, .ad, .ads, .share, .comment"):
            bad.decompose()

    imgs = []
    seen = set()
    if node is not None:
        for img in node.find_all("img"):
            src = _image_url(img)
            if src and _is_real_image(src) and src not in seen:
                seen.add(src)
                imgs.append(src)

    text = _node_text(node)
    return title, text, imgs


def extract_url(url: str, out_dir: str, engine=None):
    from bs4 import BeautifulSoup

    r = _fetch(url)
    soup = BeautifulSoup(r.text, "lxml")

    if "mp.weixin.qq.com" in url:
        platform = "wechat"
        title, text, imgs = _extract_wechat(soup)
    else:
        platform = "web"
        title, text, imgs = _extract_web(soup)

    if engine is not None and imgs:
        image_list, ocr_texts = _download_and_ocr(imgs, out_dir, engine)
        return {
            "ok": True, "type": "url", "platform": platform,
            "title": title, "source": url, "content": text,
            "images": image_list,
            "ocr_images": [{"local_path": im["local_path"], "text": t}
                           for im, t in zip(image_list, ocr_texts)],
            "merged_content": _merge_ocr(text, ocr_texts),
        }

    image_list = _download_images(imgs, out_dir) if imgs else []
    return {
        "ok": True, "type": "url", "platform": platform,
        "title": title, "source": url, "content": text,
        "images": image_list,
    }


# ---------------- 本地文件 ----------------

def _read_text_file(path: str):
    for enc in ("utf-8", "utf-8-sig", "gbk", "gb18030"):
        try:
            with open(path, "r", encoding=enc) as f:
                return f.read()
        except (UnicodeDecodeError, UnicodeError):
            continue
    # 最后兜底
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        return f.read()


def extract_text_file(path: str, platform: str):
    if platform == "html":
        from bs4 import BeautifulSoup
        raw = _read_text_file(path)
        soup = BeautifulSoup(raw, "lxml")
        return _extract_web(soup)
    text = _read_text_file(path)
    title = os.path.basename(path)
    # md/txt：首行 # 标题优先
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("# "):
            title = line[2:].strip()
            break
        if line:
            title = line[:50]
            break
    return title, text.strip(), []


def extract_docx(path: str, out_dir: str):
    import docx
    from docx.opc.constants import RELATIONSHIP_TYPE as RT

    doc = docx.Document(path)
    parts = []
    for p in doc.paragraphs:
        if p.text.strip():
            parts.append(p.text.strip())
    for table in doc.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells]
            parts.append(" | ".join(cells))
    text = "\n".join(parts)

    title = ""
    if doc.paragraphs and doc.paragraphs[0].text.strip():
        title = doc.paragraphs[0].text.strip()
    if not title:
        title = os.path.basename(path)

    # 提取内嵌图片
    imgs = []
    img_dir = os.path.join(out_dir, "images")
    os.makedirs(img_dir, exist_ok=True)
    for i, rel in enumerate(doc.part.rels.values()):
        if "image" in rel.reltype:
            try:
                data = rel.target_part.blob
                ext = os.path.splitext(rel.target_ref)[1].lower() or ".png"
                if ext not in IMAGE_EXTS:
                    ext = ".png"
                fn = f"doc_{i:03d}{ext}"
                lp = os.path.join(img_dir, fn)
                with open(lp, "wb") as f:
                    f.write(data)
                imgs.append({"src": f"内嵌图片 {i}", "local_path": lp})
            except Exception:
                continue
    return title, text, imgs


def extract_pdf(path: str, out_dir: str):
    import pdfplumber

    pages = []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            t = page.extract_text() or ""
            if t.strip():
                pages.append(t.strip())
    text = "\n\n".join(pages)
    title = os.path.basename(path)

    imgs = []
    # 扫描件：正文无文字时，用 pypdfium2 逐页渲染成图片，供 OCR 环节识别
    if not text.strip():
        try:
            import pypdfium2 as pdfium
            doc = pdfium.PdfDocument(path)
            img_dir = os.path.join(out_dir, "images")
            os.makedirs(img_dir, exist_ok=True)
            for i in range(len(doc)):
                bitmap = doc[i].render(scale=2.0)
                pil = bitmap.to_pil()
                fn = f"pdf_page_{i:03d}.png"
                lp = os.path.join(img_dir, fn)
                pil.save(lp)
                imgs.append({"src": f"PDF 第 {i+1} 页（扫描件）", "local_path": lp})
        except Exception:
            pass
    return title, text, imgs


def extract_file(path: str, out_dir: str, engine=None):
    ext = os.path.splitext(path)[1].lower()
    platform = ""
    image_list = []
    if ext in TEXT_EXT:
        platform = TEXT_EXT[ext]
        if platform == "html":
            title, text, imgs = extract_text_file(path, "html")
            image_list = _download_images(imgs, out_dir) if imgs else []
        else:
            title, text, _ = extract_text_file(path, platform)
    elif ext == ".docx":
        platform = "docx"
        title, text, image_list = extract_docx(path, out_dir)
    elif ext == ".pdf":
        platform = "pdf"
        title, text, image_list = extract_pdf(path, out_dir)
    else:
        return {"ok": False, "error": f"不支持的文件类型: {ext}"}

    result = {"ok": True, "type": "file", "platform": platform, "title": title,
              "source": path, "content": text, "images": image_list}

    if engine is not None and image_list:
        ocr_texts = [_ocr_one(engine, im.get("local_path", "")) for im in image_list]
        result["ocr_images"] = [{"local_path": im.get("local_path", ""), "text": t}
                                for im, t in zip(image_list, ocr_texts)]
        result["merged_content"] = _merge_ocr(text, ocr_texts)
    return result


# ---------------- 入口 ----------------

def main():
    ap = argparse.ArgumentParser(description="知识沉淀 Skill 抓取模块（--ocr 一步完成抓取+识图）")
    ap.add_argument("input", help="URL 或本地文件路径")
    ap.add_argument("-o", "--out-dir", default="./extracted", help="图片输出目录")
    ap.add_argument("--ocr", action="store_true",
                    help="抓取后立即 OCR 图片并回填（RapidOCR 模型加载一次，并发下载+流水线 OCR，输出 merged_content）")
    args = ap.parse_args()

    engine = _load_ocr_engine() if args.ocr else None
    if args.ocr and engine is None:
        print(json.dumps({"ok": False, "error": "RapidOCR 不可用，请改用视觉能力直接读图"},
                         ensure_ascii=False, indent=2))
        return

    try:
        src = args.input.strip()
        if re.match(r"^https?://", src, re.I):
            result = extract_url(src, args.out_dir, engine)
        elif os.path.isfile(src):
            result = extract_file(src, args.out_dir, engine)
        else:
            result = {"ok": False, "error": f"输入既不是 URL 也不是存在的文件: {src}"}
    except Exception as e:
        result = {"ok": False, "error": str(e)}

    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
