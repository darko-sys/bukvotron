# /// script
# requires-python = ">=3.10"
# dependencies = ["fonttools", "pillow", "uharfbuzz", "freetype-py"]
# ///
"""Erzeugt die Beispielbilder beispiel_*.png mit der aktuellen Bukvotron (mit Kerning).

Aufruf:  uv run build_beispiele.py   (nach build_bukvotron.py)
"""
from pathlib import Path

import freetype
import uharfbuzz as hb
from PIL import Image

ORDNER = Path(__file__).resolve().parent / "bukvotron"
TTF = str(ORDNER / "Bukvotron-Regular.ttf")
RAND, BREITE, HOEHE = 40, 1500, 950

# Grundlinie und Schriftgroesse je Zeile
ZEILEN = [(118, 96), (226, 58), (301, 58), (386, 58), (461, 58), (550, 42), (608, 42),
          (685, 33), (735, 33), (785, 33), (848, 21), (909, 38)]

TEXTE = {
    "serbisch": [
        "Српска ћирилица",
        "АБВГДЂЕЖЗИЈКЛЉМ", "НЊОПРСТЋУФХЦЧЏШ", "абвгдђежзијклљм", "нњопрстћуфхцчџш",
        "Љубазни фењерџија чађавог лица", "хоће да ми покаже штос.",
        "Вечерас је небо над Дунавом пуно звезда. Ђорђе и Љубица",
        "седе крај воде. „Чујеш ли жабе?“, пита она.",
        "Он се смеши и из џепа вади топло кестење.",
        "Ноћ је тиха, а сутра их чека дуг пут у Ниш. Још увек има времена.",
        "БЕОГРАД  НОВИ САД  НИШ  ЧАЧАК  ЋУПРИЈА",
    ],
    "russisch": [
        "Русская кириллица",
        "АБВГДЕЁЖЗИЙКЛМНОП", "РСТУФХЦЧШЩЪЫЬЭЮЯ", "абвгдеёжзийклмноп", "рстуфхцчшщъыьэюя",
        "Съешь ещё этих мягких", "французских булок, да выпей же чаю.",
        "Сегодня вечером небо над Волгой полно звёзд. Юля и Фёдор",
        "сидят у реки. «Слышишь лягушек?» — спрашивает она.",
        "Он улыбается и достаёт из кармана горячий пирожок.",
        "Ночь тиха, а завтра их ждёт долгая дорога в Тверь. Время ещё есть.",
        "МОСКВА  ТВЕРЬ  КАЗАНЬ  ЧЕЛЯБИНСК  СЫКТЫВКАР",
    ],
    "mazedonisch": [
        "Македонска кирилица",
        "АБВГДЃЕЖЗЅИЈКЛЉМ", "НЊОПРСТЌУФХЦЧЏШ", "абвгдѓежзѕијклљм", "нњопрстќуфхцчџш",
        "Ѕидарски пејзаж: шугав билмез со чудење", "џвака ќофте и кељ на туѓ цех.",
        "Вечерва небото над Охрид е полно со ѕвезди. Ѓорѓи и Љубица",
        "седат крај езерото. „Гледаш ли ја месечината?“, прашува таа.",
        "Тој се насмевнува и од џебот вади топол ѓеврек.",
        "Ноќта е тивка, а утре нѐ чека долг пат кон Скопје. Сѐ уште има време.",
        "СКОПЈЕ  БИТОЛА  ОХРИД  КУМАНОВО  ЃЕВГЕЛИЈА",
    ],
}

hb_face = hb.Face(hb.Blob.from_file_path(TTF))
hb_font, ft = hb.Font(hb_face), freetype.Face(TTF)


def zeile(bild, y, groesse, text):
    puffer = hb.Buffer()
    puffer.add_str(text)
    puffer.guess_segment_properties()
    hb.shape(hb_font, puffer)
    ft.set_pixel_sizes(0, groesse)
    x, m = RAND, groesse / hb_face.upem
    for info, pos in zip(puffer.glyph_infos, puffer.glyph_positions):
        if info.codepoint == 0:
            raise SystemExit(f"Zeichen fehlt in der Schrift: {text}")
        ft.load_glyph(info.codepoint, freetype.FT_LOAD_RENDER | freetype.FT_LOAD_NO_HINTING)
        b = ft.glyph.bitmap
        if b.width:
            maske = Image.frombytes("L", (b.width, b.rows), bytes(b.buffer), "raw", "L", b.pitch)
            bild.paste(0, (round(x + pos.x_offset * m) + ft.glyph.bitmap_left,
                           round(y - pos.y_offset * m) - ft.glyph.bitmap_top), maske)
        x += pos.x_advance * m
    if x > BREITE - RAND:
        raise SystemExit(f"Zeile zu lang ({x:.0f}): {text}")


for sprache, texte in TEXTE.items():
    bild = Image.new("L", (BREITE, HOEHE), 255)
    for (y, groesse), text in zip(ZEILEN, texte, strict=True):
        zeile(bild, y, groesse, text)
    bild.save(ORDNER / f"beispiel_{sprache}.png")
    print(f"beispiel_{sprache}.png")
