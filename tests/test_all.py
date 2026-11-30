import os
import time

os.environ["SESLI_TEST_ENGINE"] = "1"

import pytest  # noqa: E402

from app import pdf_extract  # noqa: E402
from app.text_norm import detect_lang, make_chunks, normalize_for_speech, split_sentences, tr_number  # noqa: E402

from .make_sample import make  # noqa: E402


@pytest.fixture(scope="module")
def sample(tmp_path_factory):
    p = tmp_path_factory.mktemp("pdf") / "ornek.pdf"
    make(str(p))
    return str(p)


def test_numbers():
    assert tr_number(1923) == "bin dokuz yüz yirmi üç"
    assert tr_number(100) == "yüz"
    assert tr_number(2_000_001) == "iki milyon bir"
    assert tr_number(1001) == "bin bir"


def test_normalize():
    t = normalize_for_speech("Dr. Ahmet 3. kez aradı, %25 indirim vb. şeyler.", "tr", spell_numbers=True)
    assert t == "Doktor Ahmet üçüncü kez aradı, yüzde yirmi beş indirim ve benzeri şeyler."
    assert "1923" in normalize_for_speech("1923 yılı", "tr", spell_numbers=False)


def test_sentences():
    s = split_sentences("Dr. Ahmet geldi. 3. kez aradı. Sonra gitti! Ne? Evet.")
    assert s == ["Dr. Ahmet geldi.", "3. kez aradı.", "Sonra gitti!", "Ne?", "Evet."]
    ch = make_chunks(["a" * 100] * 10, max_chars=250)
    assert all(len(c) <= 250 for c in ch) and len(ch) == 5


def test_lang():
    assert detect_lang("Akşam olduğunda köye geri döndüler.") == "tr"
    assert detect_lang("The old man said this is an English sentence.") == "en"


def test_extract(sample):
    d = pdf_extract.extract(sample)
    assert [c["title"] for c in d["chapters"]] == ["Birinci Bölüm: Yolculuk", "İkinci Bölüm: Dönüş"]
    text = " ".join(p for c in d["chapters"] for p in c["paragraphs"])
    assert "KÜÇÜK BİR KİTAP" not in text  # üst bilgi atıldı
    assert "karşısındaki" in text  # tireleme birleştirildi
    assert "fark etmemeli" in text  # sayfa arası paragraf birleştirildi


def test_server_flow(sample):
    from fastapi.testclient import TestClient

    from app.server import app

    c = TestClient(app)
    eng = c.get("/api/engines").json()["engines"]
    assert {e["name"] for e in eng} >= {"edge", "piper", "tone"}
    with open(sample, "rb") as f:
        r = c.post("/api/books", files={"file": ("ornek.pdf", f, "application/pdf")})
    assert r.status_code == 200, r.text
    bid = r.json()["id"]
    book = c.get(f"/api/books/{bid}").json()
    assert book["title"] == "Küçük Bir Kitap"
    langs = [k["lang"] for ch in book["chapters"] for k in ch["chunks"]]
    assert "en" in langs and "tr" in langs
    q = {"engine": "tone", "voice_tr": "tone-tr", "voice_en": "tone-en"}
    a = c.get(f"/api/books/{bid}/audio/0/0", params=q)
    assert a.status_code == 200 and a.headers["content-type"] == "audio/mpeg" and len(a.content) > 500
    job = c.post(f"/api/books/{bid}/export", json={**q, "single_file": True}).json()["job"]
    for _ in range(50):
        j = c.get(f"/api/jobs/{job}").json()
        if j["status"] != "running":
            break
        time.sleep(0.1)
    assert j["status"] == "done", j
    mp3 = c.get(f"/api/exports/{bid}/{j['files'][0]}")
    assert mp3.status_code == 200 and len(mp3.content) > 2000
    assert c.get(f"/api/exports/{bid}/..%2F..%2Fbook.json").status_code == 404
    assert c.delete(f"/api/books/{bid}").status_code == 200
