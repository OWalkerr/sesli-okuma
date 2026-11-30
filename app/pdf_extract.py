"""PDF'den okunabilir metin çıkarma: üst/alt bilgi, sayfa no, tire birleştirme, bölümler, OCR."""
from __future__ import annotations

import re
import shutil
from collections import Counter
from dataclasses import dataclass, field

import pymupdf

from .text_norm import clean_unicode

HEADER_ZONE = 0.09  # sayfanın üst/alt %9'u
_digits = re.compile(r"\d+")
_page_no = re.compile(r"^\s*[-–—]?\s*(sayfa|page|s\.)?\s*\d{1,4}\s*(/\s*\d+)?\s*[-–—]?\s*$", re.I)
_roman = re.compile(r"^\s*[ivxlcdm]{1,6}\s*$", re.I)


@dataclass
class Paragraph:
    text: str
    page: int  # 0 tabanlı
    size: float = 0.0
    bold: bool = False


@dataclass
class Chapter:
    title: str
    start_page: int
    paragraphs: list[str] = field(default_factory=list)
    pages: list[int] = field(default_factory=list)  # her paragrafın sayfası


def has_tesseract() -> bool:
    return shutil.which("tesseract") is not None


def _line_key(text: str) -> str:
    return _digits.sub("#", text.strip().lower())


def _page_lines(page, ocr_lang: str | None):
    """Sayfanın satırlarını (y0, y1, metin, punto, kalın, blok_no) olarak döndür."""
    tp = None
    raw = page.get_text("text").strip()
    if len(raw) < 20 and ocr_lang and has_tesseract():
        try:
            tp = page.get_textpage_ocr(language=ocr_lang, dpi=300, full=True)
        except Exception:
            tp = None
    d = page.get_text("dict", textpage=tp, sort=False)
    lines = []
    for bno, b in enumerate(d.get("blocks", [])):
        if b.get("type") != 0:
            continue
        for ln in b.get("lines", []):
            spans = [s for s in ln.get("spans", []) if s.get("text", "").strip()]
            if not spans:
                continue
            if abs(ln.get("dir", (1, 0))[1]) > 0.5:  # dikey yazı (kenar notu) atla
                continue
            text = "".join(s["text"] for s in ln["spans"])
            size = max(s["size"] for s in spans)
            bold = all((s.get("flags", 0) & 16) or "bold" in s.get("font", "").lower() for s in spans)
            x0, y0, x1, y1 = ln["bbox"]
            lines.append((y0, y1, clean_unicode(text), round(size, 1), bool(bold), bno))
    return lines


def _join_lines(lines: list[str]) -> str:
    """Satırları birleştir; satır sonu tirelemesini (kelime-\nbölme) düzelt."""
    out = ""
    for ln in lines:
        ln = ln.strip()
        if not ln:
            continue
        if not out:
            out = ln
        elif re.search(r"[A-Za-zÇĞİÖŞÜçğıöşü]-$", out) and re.match(r"[a-zçğıöşü]", ln):
            out = out[:-1] + ln  # tireleme
        else:
            out = out + " " + ln
    return re.sub(r"\s+", " ", out).strip()


def extract(path: str, ocr_lang: str | None = "tur+eng") -> dict:
    doc = pymupdf.open(path)
    n = doc.page_count
    pages = []
    for i in range(n):
        page = doc[i]
        h = page.rect.height or 1
        pages.append((h, _page_lines(page, ocr_lang)))

    # --- tekrar eden üst/alt bilgi tespiti
    zone_counts: Counter = Counter()
    for h, lines in pages:
        seen = set()
        for y0, y1, text, *_ in lines:
            if y1 < h * HEADER_ZONE or y0 > h * (1 - HEADER_ZONE):
                seen.add(_line_key(text))
        zone_counts.update(seen)
    min_rep = max(3, int(n * 0.3))
    repeated = {k for k, c in zone_counts.items() if c >= min_rep}

    # --- gövde punto ölçüsü
    size_counter: Counter = Counter()
    for _, lines in pages:
        for _, _, text, size, *_ in lines:
            size_counter[size] += len(text)
    body_size = size_counter.most_common(1)[0][0] if size_counter else 10.0

    # --- paragraflar
    paragraphs: list[Paragraph] = []
    for pno, (h, lines) in enumerate(pages):
        kept = []
        for y0, y1, text, size, bold, bno in lines:
            in_zone = y1 < h * HEADER_ZONE or y0 > h * (1 - HEADER_ZONE)
            if in_zone and (_line_key(text) in repeated or _page_no.match(text) or _roman.match(text)):
                continue
            if _page_no.match(text) and in_zone:
                continue
            kept.append((y0, y1, text, size, bold, bno))
        # bloklara ve dikey boşluğa göre paragraf oluştur
        cur, cur_meta, prev = [], None, None
        for y0, y1, text, size, bold, bno in kept:
            new_par = prev is None or bno != prev[5] or (y0 - prev[1]) > max(size, prev[3]) * 0.9 \
                or abs(size - prev[3]) > 1.0
            if new_par and cur:
                paragraphs.append(Paragraph(_join_lines(cur), pno, *cur_meta))
                cur = []
            if not cur:
                cur_meta = (size, bold)
            cur.append(text)
            prev = (y0, y1, text, size, bold, bno)
        if cur:
            paragraphs.append(Paragraph(_join_lines(cur), pno, *cur_meta))

    # sayfa sonunda bölünmüş paragrafları birleştir (küçük harfle devam ediyorsa)
    merged: list[Paragraph] = []
    for p in paragraphs:
        if not p.text:
            continue
        if merged and p.page == merged[-1].page + 1 and abs(p.size - merged[-1].size) < 0.6 \
                and not re.search(r"[.!?:…\"”»]$", merged[-1].text) and re.match(r"[a-zçğıöşü(,;]", p.text):
            prev = merged[-1]
            if re.search(r"[A-Za-zÇĞİÖŞÜçğıöşü]-$", prev.text):
                prev.text = prev.text[:-1] + p.text
            else:
                prev.text += " " + p.text
            continue
        merged.append(p)

    chapters = _build_chapters(doc, merged, body_size)
    meta = doc.metadata or {}
    title = (meta.get("title") or "").strip()
    doc.close()
    return {
        "title": title,
        "page_count": n,
        "chapters": [
            {"title": c.title, "start_page": c.start_page, "paragraphs": c.paragraphs, "pages": c.pages}
            for c in chapters if c.paragraphs
        ],
    }


def _build_chapters(doc, paragraphs: list[Paragraph], body_size: float) -> list[Chapter]:
    toc = [t for t in doc.get_toc(simple=True) if t[2] >= 1]
    if toc:
        top = min(t[0] for t in toc)
        levels = [t for t in toc if t[0] <= top + 1] if len(toc) < 40 else [t for t in toc if t[0] == top]
        starts = sorted({(t[2] - 1, t[1].strip()) for t in levels})
        chapters = []
        if starts and starts[0][0] > 0:
            chapters.append(Chapter("Giriş", 0))
        for pg, title in starts:
            chapters.append(Chapter(title or f"Sayfa {pg + 1}", pg))
        for p in paragraphs:
            ch = chapters[0]
            for c in chapters:
                if c.start_page <= p.page:
                    ch = c
            # bölüm başlığını paragraf olarak tekrar okumamak için
            if p.text.strip().lower() == ch.title.lower() and not ch.paragraphs:
                continue
            ch.paragraphs.append(p.text)
            ch.pages.append(p.page)
        return chapters

    # İçindekiler yoksa: büyük punto / kısa kalın satırları başlık say
    chapters: list[Chapter] = []
    for p in paragraphs:
        is_heading = len(p.text) < 90 and (p.size >= body_size * 1.35 or (p.bold and p.size >= body_size * 1.15)) \
            and not p.text.endswith((".", ","))
        if is_heading:
            chapters.append(Chapter(p.text, p.page))
            continue
        if not chapters:
            chapters.append(Chapter("Başlangıç", p.page))
        chapters[-1].paragraphs.append(p.text)
        chapters[-1].pages.append(p.page)
    chapters = [c for c in chapters if c.paragraphs]
    # hiç başlık bulunamadıysa 10 sayfalık bölümler
    if len(chapters) <= 1 and paragraphs and doc.page_count > 15:
        chapters = []
        for p in paragraphs:
            idx = p.page // 10
            while len(chapters) <= idx:
                s = len(chapters) * 10
                chapters.append(Chapter(f"Sayfa {s + 1}–{min(s + 10, doc.page_count)}", s))
            chapters[idx].paragraphs.append(p.text)
            chapters[idx].pages.append(p.page)
    return chapters
