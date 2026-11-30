"""Yerel web sunucusu: http://127.0.0.1:8765"""
from __future__ import annotations

import os
import tempfile
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import library
from .pdf_extract import has_tesseract
from .tts import list_engines

app = FastAPI(title="Sesli Okuma")
STATIC = Path(__file__).parent / "static"


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get("/api/engines")
def engines():
    out = []
    for e in list_engines():
        ok, note = e.available()
        out.append({"name": e.name, "label": e.label, "offline": e.offline, "available": ok, "note": note,
                    "voices": [v.__dict__ for v in e.voices()]})
    return {"engines": out, "ocr": has_tesseract()}


@app.get("/api/books")
def books():
    return library.list_books()


@app.post("/api/books")
async def upload(file: UploadFile = File(...), ocr_lang: str = Form("tur+eng")):
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(400, "Sadece PDF yükleyebilirsiniz")
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
        while chunk := await file.read(1 << 20):
            tmp.write(chunk)
    try:
        book = library.import_pdf(tmp.name, file.filename, ocr_lang=ocr_lang)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(400, f"PDF okunamadı: {e}")
    finally:
        os.unlink(tmp.name)
    if not book["chapters"]:
        library.delete_book(book["id"])
        raise HTTPException(400, "PDF'de okunabilir metin bulunamadı. Taranmış bir PDF ise Tesseract OCR kurun.")
    return {"id": book["id"]}


def _book(book_id):
    try:
        return library.load_book(book_id)
    except FileNotFoundError:
        raise HTTPException(404, "Kitap bulunamadı")


@app.get("/api/books/{book_id}")
def get_book(book_id: str):
    return _book(book_id)


@app.delete("/api/books/{book_id}")
def del_book(book_id: str):
    _book(book_id)
    library.delete_book(book_id)
    return {"ok": True}


@app.get("/api/books/{book_id}/pdf")
def get_pdf(book_id: str):
    _book(book_id)
    return FileResponse(library.BOOKS / book_id / "source.pdf", media_type="application/pdf")


class Progress(BaseModel):
    chapter: int
    chunk: int


@app.put("/api/books/{book_id}/progress")
def set_progress(book_id: str, p: Progress):
    b = _book(book_id)
    b["progress"] = p.model_dump()
    library.save_book(b)
    return {"ok": True}


class ChunkEdit(BaseModel):
    text: str


@app.put("/api/books/{book_id}/chunks/{ci}/{ki}")
def edit_chunk(book_id: str, ci: int, ki: int, body: ChunkEdit):
    """Yanlış çıkarılmış bir metin parçasını elle düzelt (boş metin = parçayı atla)."""
    b = _book(book_id)
    try:
        b["chapters"][ci]["chunks"][ki]["text"] = body.text.strip()
    except IndexError:
        raise HTTPException(404, "Parça yok")
    library.save_book(b)
    return {"ok": True}


@app.get("/api/books/{book_id}/audio/{ci}/{ki}")
def audio(book_id: str, ci: int, ki: int, engine: str = "edge", voice_tr: str = "tr-TR-EmelNeural",
          voice_en: str = "en-US-AndrewMultilingualNeural", mode: str = "auto", rate: float = 1.0):
    b = _book(book_id)
    try:
        c = b["chapters"][ci]["chunks"][ki]
    except IndexError:
        raise HTTPException(404, "Parça yok")
    if not c["text"]:
        return Response(status_code=204)
    voice = library.pick_voice(engine, c["lang"], voice_tr, voice_en, mode)
    try:
        mp3 = library.synth_chunk(c["text"], c["lang"], engine, voice, max(0.5, min(rate, 2.0)))
    except Exception as e:  # noqa: BLE001
        raise HTTPException(502, f"Seslendirme hatası ({engine}): {e}")
    return Response(mp3, media_type="audio/mpeg", headers={"Cache-Control": "max-age=86400"})


class ExportReq(BaseModel):
    chapters: list[int] | None = None
    engine: str = "edge"
    voice_tr: str = "tr-TR-EmelNeural"
    voice_en: str = "en-US-AndrewMultilingualNeural"
    mode: str = "auto"
    rate: float = 1.0
    single_file: bool = True


@app.post("/api/books/{book_id}/export")
def export(book_id: str, req: ExportReq):
    _book(book_id)
    opts = req.model_dump()
    chapters = opts.pop("chapters")
    return {"job": library.start_export(book_id, chapters, opts)}


@app.get("/api/jobs/{job_id}")
def job(job_id: str):
    j = library.JOBS.get(job_id)
    if not j:
        raise HTTPException(404, "İş bulunamadı")
    return j


@app.get("/api/exports/{book_id}/{name}")
def download(book_id: str, name: str):
    _book(book_id)
    p = (library.EXPORTS / book_id / name).resolve()
    if p.parent != (library.EXPORTS / book_id).resolve() or not p.exists():
        raise HTTPException(404)
    return FileResponse(p, media_type="audio/mpeg", filename=name)


def main():
    import uvicorn
    import webbrowser
    port = int(os.environ.get("SESLI_PORT", "8765"))
    if not os.environ.get("SESLI_NO_BROWSER"):
        import threading
        threading.Timer(1.5, lambda: webbrowser.open(f"http://127.0.0.1:{port}")).start()
    uvicorn.run(app, host="127.0.0.1", port=port)


if __name__ == "__main__":
    main()
