"""Metin temizleme, cümle bölme, dil tespiti ve seslendirme için normalleştirme."""
from __future__ import annotations

import re
import unicodedata

# ---------------------------------------------------------------- dil tespiti
TR_CHARS = set("çğıöşüÇĞİÖŞÜ")
TR_WORDS = set(
    "ve bir bu da de için ile çok daha gibi ama ne olan olarak kadar sonra en "
    "değil var yok ben sen o biz siz onlar şey her mi mı mu mü ki ya hem çünkü "
    "ancak fakat veya ise diye bile göre üzerinde içinde arasında".split()
)
EN_WORDS = set(
    "the and of to a in is that it for on was with as are be this by not at "
    "from or have an they which you were but his her their has had will would "
    "there been what when who can more one all".split()
)
_word_re = re.compile(r"[A-Za-zÇĞİÖŞÜçğıöşüâîûÂÎÛ']+")


def detect_lang(text: str, default: str = "tr") -> str:
    """Basit ve hızlı TR/EN tespiti (harf ve sık kelime sayımı)."""
    words = [w.lower() for w in _word_re.findall(text)]
    if not words:
        return default
    tr = sum(1 for c in text if c in TR_CHARS) * 1.5
    tr += sum(2 for w in words if w in TR_WORDS)
    en = sum(2 for w in words if w in EN_WORDS)
    if tr == en:
        return default
    return "tr" if tr > en else "en"


# ---------------------------------------------------------------- cümle bölme
ABBREV = {
    # kısaltma (küçük harf, nokta dahil) -> açılım (None: açma, sadece bölme)
    "vb.": "ve benzeri", "vs.": "vesaire", "vd.": "ve diğerleri",
    "bkz.": "bakınız", "örn.": "örneğin", "yy.": "yüzyıl", "sf.": "sayfa",
    "dr.": "Doktor", "prof.": "Profesör", "doç.": "Doçent", "av.": "Avukat",
    "yrd.": "Yardımcı", "müh.": "Mühendis", "st.": None, "mr.": None,
    "mrs.": None, "ms.": None, "e.g.": None, "i.e.": None, "etc.": None,
    "vol.": None, "no.": None, "fig.": None, "ch.": None, "s.": None,
}
_abbrev_tokens = sorted(ABBREV, key=len, reverse=True)
_sent_end = re.compile(r'([.!?…]+["”’»)\]]*)\s+(?=["“‘«(\[]?[A-ZÇĞİÖŞÜ0-9])')


def split_sentences(text: str) -> list[str]:
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return []
    out, start = [], 0
    for m in _sent_end.finditer(text):
        end = m.end(1)
        before = text[start:end]
        last = before.rsplit(" ", 1)[-1].lower()
        if last in ABBREV or re.fullmatch(r"[a-zçğıöşü]\.", last) or re.fullmatch(r"\d+\.", last):
            # kısaltma / tek harf / "3." sırası: cümle sonu sayma
            continue
        out.append(before.strip())
        start = m.end()
    rest = text[start:].strip()
    if rest:
        out.append(rest)
    return out


def make_chunks(sentences: list[str], max_chars: int = 400) -> list[str]:
    """Cümleleri ~max_chars uzunluğunda parçalara topla (çok uzun cümleyi virgülden böl)."""
    chunks, cur = [], ""
    for s in sentences:
        pieces = [s]
        if len(s) > max_chars * 1.5:
            pieces = [p.strip() for p in re.split(r"(?<=[,;:])\s+", s) if p.strip()]
        for p in pieces:
            if cur and len(cur) + 1 + len(p) > max_chars:
                chunks.append(cur)
                cur = p
            else:
                cur = f"{cur} {p}" if cur else p
    if cur:
        chunks.append(cur)
    return chunks


# ---------------------------------------------------------------- normalleştirme
_ONES = ["", "bir", "iki", "üç", "dört", "beş", "altı", "yedi", "sekiz", "dokuz"]
_TENS = ["", "on", "yirmi", "otuz", "kırk", "elli", "altmış", "yetmiş", "seksen", "doksan"]
_SCALES = [(10**12, "trilyon"), (10**9, "milyar"), (10**6, "milyon"), (1000, "bin")]


def tr_number(n: int) -> str:
    """Tam sayıyı Türkçe yazıya çevir (ör. 1923 -> bin dokuz yüz yirmi üç)."""
    if n == 0:
        return "sıfır"
    if n < 0:
        return "eksi " + tr_number(-n)
    parts = []
    for value, name in _SCALES:
        q, n = divmod(n, value)
        if q:
            parts.append(name if (q == 1 and value == 1000) else f"{tr_number(q)} {name}")
    h, n = divmod(n, 100)
    if h:
        parts.append("yüz" if h == 1 else f"{_ONES[h]} yüz")
    t, o = divmod(n, 10)
    if t:
        parts.append(_TENS[t])
    if o:
        parts.append(_ONES[o])
    return " ".join(parts)


def _ordinal(word: str) -> str:
    last_vowel = next((c for c in reversed(word) if c in "aeıioöuü"), "e")
    suffix = {"a": "ıncı", "ı": "ıncı", "e": "inci", "i": "inci",
              "o": "uncu", "u": "uncu", "ö": "üncü", "ü": "üncü"}[last_vowel]
    if word.endswith(tuple("aeıioöuü")):
        suffix = suffix[1:]
    return word + suffix


def normalize_for_speech(text: str, lang: str = "tr", spell_numbers: bool = False) -> str:
    """Kısaltmaları açar; istenirse sayıları Türkçe okunuşa çevirir (Piper için)."""
    def repl_abbrev(m):
        tok = m.group(0)
        exp = ABBREV.get(tok.lower())
        return exp if exp else tok

    if lang == "tr":
        pattern = r"(?<![\wçğıöşü])(" + "|".join(re.escape(a) for a in _abbrev_tokens if ABBREV[a]) + r")"
        text = re.sub(pattern, repl_abbrev, text, flags=re.IGNORECASE)
        if spell_numbers:
            # "3. bölüm" -> "üçüncü bölüm"
            text = re.sub(r"\b(\d{1,4})\.(?=\s+[a-zçğıöşü])",
                          lambda m: _ordinal(tr_number(int(m.group(1)))), text)
            # %25 -> yüzde yirmi beş
            text = re.sub(r"%\s?(\d+)", lambda m: "yüzde " + tr_number(int(m.group(1))), text)
            # 3,5 -> üç virgül beş
            text = re.sub(r"\b(\d+),(\d+)\b",
                          lambda m: f"{tr_number(int(m.group(1)))} virgül {tr_number(int(m.group(2)))}", text)
            # 1.250.000 -> 1250000
            text = re.sub(r"\b\d{1,3}(?:\.\d{3})+\b", lambda m: m.group(0).replace(".", ""), text)
            text = re.sub(r"\b\d{1,15}\b", lambda m: tr_number(int(m.group(0))), text)
    # okunmayacak süs karakterleri
    text = re.sub(r"[•▪■□◆◇►▶※†‡§¶]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def clean_unicode(text: str) -> str:
    text = unicodedata.normalize("NFC", text)
    text = text.replace("­", "")  # yumuşak tire
    for a, b in {"ﬁ": "fi", "ﬂ": "fl", "ﬀ": "ff", "ﬃ": "ffi", "ﬄ": "ffl", " ": " "}.items():
        text = text.replace(a, b)
    return text
