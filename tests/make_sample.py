"""Test için üst/alt bilgili, tireli, iki bölümlü Türkçe bir PDF üretir."""
import sys

import pymupdf

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"


def make(path):
    doc = pymupdf.open()
    toc = []
    texts = {
        0: ("Birinci Bölüm: Yolculuk",
            ["Ali sabah erkenden kalktı. Pencereden dışarı baktığında karşı-",
             "sındaki dağların karla kaplandığını gördü. Dr. Ahmet ona 3. kez",
             "telefon etmişti; vb. işler yüzünden geç kalmıştı.",
             "",
             "Yolculuk 1923 yılında başlamıştı ve %25 oranında tamamlanmıştı. Bu",
             "paragraf bir sonraki sayfada devam ediyor ve okuyucu bunu fark"]),
        1: (None,
            ["etmemeli, çünkü cümle kesintisiz okunmalı.",
             "",
             "The old man said: this is an English sentence for testing the voice."]),
        2: ("İkinci Bölüm: Dönüş",
            ["Akşam olduğunda köye geri döndüler. Herkes çok yorgundu ama mutluydu."]),
    }
    for i in range(3):
        page = doc.new_page()
        page.insert_font(fontname="dv", fontfile=FONT)
        page.insert_text((72, 40), "KÜÇÜK BİR KİTAP", fontname="dv", fontsize=9)
        page.insert_text((290, 815), str(i + 1), fontname="dv", fontsize=9)
        title, lines = texts[i]
        y = 110
        if title:
            page.insert_text((72, y), title, fontname="dv", fontsize=20)
            toc.append([1, title, i + 1])
            y += 50
        for ln in lines:
            if ln:
                page.insert_text((72, y), ln, fontname="dv", fontsize=12)
            y += 17 if ln else 14
    doc.set_toc(toc)
    doc.set_metadata({"title": "Küçük Bir Kitap"})
    doc.save(path)


if __name__ == "__main__":
    make(sys.argv[1] if len(sys.argv) > 1 else "ornek.pdf")
