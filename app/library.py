"""Kitap kütüphanesi: yüklenen PDF'ler, ayrıştırılmış metin, ses önbelleği, dışa aktarma."""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import threading
import time
import uuid
from pathlib import Path

from . import pdf_extract
from .text_norm import detect_lang, make_chunks, normalize_for_speech, split_sentences
from .tts import get_engine

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
BOOKS = DATA / "books"
CACHE = DATA / "cache"
EXPORTS = DATA / "exports"
for d in (BOOKS, CACHE, EXPORTS):
    d.mkdir(parents=True, exist_ok=True)

_book_locks: dict[str, threading.Lock] = {}


def _safe_name(s: str) -> str:
    s = re.sub(r"[^\w\s.-]", "", s, flags=re.UNICODE).strip()
    return re.sub(r"\s+", "_", s)[:80] or "kitap"


def import_pdf(src_path: str, filename: str, ocr_lang: str = "tur+eng", max_chars: int = 300) -> dict:
    book_id = uuid.uuid4().hex[:12]
    bdir = BOOKS / book_id
    bdir.mkdir(parents=True)
    shutil.copy(src_path, bdir / "source.pdf")
    data = pdf_extract.extract(str(bdir / "source.pdf"), ocr_lang=ocr_lang)
    chapters = []
    for ch in data["chapters"]:
        chunks = []
        for par, page in zip(ch["paragraphs"], ch["pages"]):
            for c in make_chunks(split_sentences(par), max_chars=max_chars):
                chunks.append({"text": c, "page": page, "lang": detect_lang(c)})
            if chunks:
                chunks[-1]["par_end"] = True
        if chunks:
            chapters.append({"title": ch["title"], "start_page": ch["start_page"], "chunks": chunks})
    all_text = " ".join(c["text"] for ch in chapters for c in ch["chunks"][:30])
    book = {
        "id": book_id,
        "title": data["title"] or Path(filename).stem,
        "filename": filename,
        "page_count": data["page_count"],
        "main_lang": detect_lang(all_text),
        "created": time.time(),
        "chapters": chapters,
        "progress": {"chapter": 0, "chunk": 0},
    }
    save_book(book)
    return book


def save_book(book: dict):
    path = BOOKS / book["id"] / "book.json"
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(book, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)


def load_book(book_id: str) -> dict:
    if not re.fullmatch(r"[0-9a-f]{12}", book_id):
        raise FileNotFoundError(book_id)
    return json.loads((BOOKS / book_id / "book.json").read_text(encoding="utf-8"))


def list_books() -> list[dict]:
    out = []
    for p in BOOKS.glob("*/book.json"):
        try:
            b = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        out.append({"id": b["id"], "title": b["title"], "page_count": b["page_count"],
                    "chapters": len(b["chapters"]), "created": b["created"], "progress": b.get("progress")})
    return sorted(out, key=lambda b: -b["created"])


def delete_book(book_id: str):
    load_book(book_id)
    shutil.rmtree(BOOKS / book_id)


def pick_voice(engine_name: str, lang: str, voice_tr: str, voice_en: str, mode: str) -> str:
    """mode: auto (parça diline göre), tr, en."""
    use = lang if mode == "auto" else mode
    return voice_en if use == "en" else voice_tr


def synth_chunk(text: str, lang: str, engine_name: str, voice_id: str, rate: float) -> bytes:
    engine = get_engine(engine_name)
    voice_lang = next((v.lang for v in engine.voices() if v.id == voice_id), lang)
    spoken = normalize_for_speech(text, voice_lang, spell_numbers=engine.spell_numbers)
    key = hashlib.sha1(f"{engine_name}|{voice_id}|{rate:.2f}|{spoken}".encode()).hexdigest()
    path = CACHE / key[:2] / f"{key}.mp3"
    if path.exists():
        return path.read_bytes()
    audio = engine.synthesize_mp3(spoken, voice_id, rate)
    path.parent.mkdir(exist_ok=True)
    path.write_bytes(audio)
    return audio


# ------------------------------------------------------------------ dışa aktarma işleri
JOBS: dict[str, dict] = {}


def start_export(book_id: str, chapters: list[int] | None, opts: dict) -> str:
    book = load_book(book_id)
    if chapters is None:
        chapters = list(range(len(book["chapters"])))
    job_id = uuid.uuid4().hex[:10]
    total = sum(len(book["chapters"][i]["chunks"]) for i in chapters)
    JOBS[job_id] = {"id": job_id, "book": book_id, "done": 0, "total": total, "status": "running",
                    "files": [], "error": None}
    threading.Thread(target=_run_export, args=(job_id, book, chapters, opts), daemon=True).start()
    return job_id


def _strip_id3(b: bytes) -> bytes:
    if b[:3] == b"ID3" and len(b) > 10:
        size = (b[6] << 21) | (b[7] << 14) | (b[8] << 7) | b[9]
        return b[10 + size:]
    return b


def _run_export(job_id, book, chapters, opts):
    job = JOBS[job_id]
    outdir = EXPORTS / book["id"]
    outdir.mkdir(exist_ok=True)
    single = opts.get("single_file", len(chapters) > 1)
    try:
        full = None
        if single:
            name = f"{_safe_name(book['title'])}.mp3" if len(chapters) > 1 else \
                f"{chapters[0] + 1:02d}_{_safe_name(book['chapters'][chapters[0]]['title'])}.mp3"
            full = open(outdir / name, "wb")
            job["files"].append(name)
        for ci in chapters:
            ch = book["chapters"][ci]
            fh = full
            if not single:
                name = f"{ci + 1:02d}_{_safe_name(ch['title'])}.mp3"
                fh = open(outdir / name, "wb")
                job["files"].append(name)
            for c in ch["chunks"]:
                voice = pick_voice(opts["engine"], c["lang"], opts["voice_tr"], opts["voice_en"], opts["mode"])
                fh.write(_strip_id3(synth_chunk(c["text"], c["lang"], opts["engine"], voice, opts["rate"])))
                job["done"] += 1
            if not single:
                fh.close()
        if full:
            full.close()
        job["status"] = "done"
    except Exception as e:  # noqa: BLE001
        job["status"] = "error"
        job["error"] = str(e)
