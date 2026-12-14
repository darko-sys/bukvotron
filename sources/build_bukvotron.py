# /// script
# requires-python = ">=3.10"
# dependencies = ["fonttools", "skia-pathops", "pillow", "brotli"]
# ///
"""Baut die eigenstaendige Schrift aus Audiowide (Latein) und unseren kyrillischen Buchstaben.

Aufruf:  uv run build_bukvotron.py
Liest bukvotron/quelle/, schreibt TTF, WOFF2, OFL.txt und vorschau.png nach bukvotron/.
"""
import copy
import os
import tempfile
import unicodedata
from pathlib import Path

from fontTools.otlLib import builder
from fontTools.pens.areaPen import AreaPen
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont, newTable
from fontTools.ttLib.scaleUpem import scale_upem
from fontTools.ttLib.tables import otTables as ot

NAME = "Bukvotron"        # darf nicht "Audiowide" enthalten (Reserved Font Name)
URHEBER = "darko-sys"
WEBSITE = "https://github.com/darko-sys/bukvotron"
VERSION = "1.016"
JAHR = "2026"

ORDNER = Path(__file__).resolve().parent / "bukvotron"
ORIGINAL = ORDNER / "quelle" / "Audiowide-Regular.ttf"

# Die Buchstabenformen kommen aus build_kyrillisch.py, hier auf Basis des Originals (1000 Einheiten/Geviert)
with tempfile.TemporaryDirectory() as tmp:
    klein = TTFont(ORIGINAL)
    scale_upem(klein, 1000)
    pfad = Path(tmp) / "audiowide1000.ttf"
    klein.save(pfad)
    os.environ["KYR_QUELLE"] = str(pfad)
    import build_kyrillisch as bk
    bk.font.close()

font = TTFont(ORIGINAL)
F = font["head"].unitsPerEm / 1000
cmap = dict(font.getBestCmap())
glyf, hmtx = font["glyf"], font["hmtx"]

# Kerning: welchem lateinischen Buchstaben gleicht die rechte bzw. linke Kante?
GLEICH = dict(zip("АВЕКМНОРСТХЅЈІаеорсухѕі", "ABEKMHOPCTXSJIaeopcyxsi"))
KANTE_RECHTS = GLEICH | dict(zip("ГҐЃЌЖЮФгґѓкќжюҒғӨөӘәҮҰ", "TTTKKOOrrrkkkoTrOoOoYY", strict=True))
KANTE_LINKS = GLEICH | dict(zip("ЛЉЄФєюнипкмшыьцњлљџвгчжӨөҮҰҢң", "AAOOennnnnnnnnnnnnnnruxOoYYHn", strict=True))
# Eigene Regeln sind fuer die Spiele-Schrift kraeftiger; hier an die Werte des Originals angeglichen.
ANTEIL = 0.55
VOLL = set("ЬЪЉЊьъљњДЦЩдцщ")


def nummer():
    """№: N mit kleinem, unterstrichenem o."""
    x0, x1, t = 850, 1190, 100
    o = bk.minus(bk.box(x0, 320, x1, bk.H, 130, 130, 130, 130),
                 bk.box(x0 + t, 320 + t, x1 - t, bk.H - t, 35, 35, 35, 35))
    return bk.plus(bk.form("N"), o, bk.box(x0, 140, x1, 140 + t))


def rubel():
    """₽: P, dessen Bogen links ueber den Stamm laeuft, mit zweitem Querstrich."""
    x, unten, r = 130, 270, 178
    bogen = bk.minus(bk.box(x, unten, 750, bk.H, tl=bk.KLEIN, tr=r, br=r),
                     bk.box(x + bk.S, unten + bk.S, 750 - bk.S, bk.H - bk.S, tr=r - bk.S, br=r - bk.S))
    return bk.plus(bk.stamm(x, tl=bk.KLEIN), bogen, bk.box(20, unten, x + bk.S, unten + bk.S),
                   bk.box(20, 90, 500, 190))


def hrywnja():
    """₴: ganzes gespiegeltes S mit zwei durchgehenden Balken, gebaut wie das €."""
    p = bk.trans(bk.form("S"), a=-1)
    p = bk.trans(p, dx=100 - p.bounds[0])
    rechts = p.bounds[2] + 70
    return bk.plus(p, bk.box(30, 378, rechts, 450), bk.box(30, 250, rechts, 322))


def gross_eszett():
    """ẞ: Stamm mit runder Ecke, Schraege, unten der Bauch des В."""
    x, s, r = bk.L, bk.S, bk.GROSS
    dach = bk.minus(bk.box(x, 0, 650, bk.H, tl=r), bk.box(x + s, -5, 655, bk.H - s, tl=r - s))
    schraege = bk.poly((650, bk.H), (650, 590), (485, 405), (325, 405), (490, 590), (490, bk.H))
    bauch = bk.minus(bk.box(325, 0, 725, bk.M1, tr=r, br=r),
                     bk.box(320, s, 725 - s, bk.M0, tr=r - s, br=r - s))
    return bk.plus(dach, schraege, bauch)


def vergleich(zeichen):
    """≤ ≥: vorhandenes Zeichen angehoben, Strich darunter."""
    p = bk.trans(bk.form(zeichen), dy=75)
    x0, y0, x1, _ = p.bounds
    return bk.plus(p, bk.box(x0, y0 - 160, x1, y0 - 50))


def ungleich():
    return bk.plus(bk.form("="), bk.poly((150, 70), (280, 70), (445, 630), (315, 630)))


# ---------- Kasachisch, Tatarisch, Kirgisisch, Mongolisch ----------
def schwa(gross):
    """Ә ә: runder Ring mit durchgehendem Balken. Ein gedrehtes е saehe hier aus wie das а."""
    if gross:
        p, oben, m0, m1, schnitt = bk.form("O"), bk.H, bk.M0, bk.M1, 110
    else:
        p, oben, m0, m1, schnitt = bk.ring(49, 0, 634, bk.X, bk.GROSS), bk.X, bk.XM0, bk.XM1, 40
    x0, _, x1, y1 = p.bounds
    p = bk.minus(p, bk.box(x0 - 5, m1, x0 + bk.S + schnitt, y1 - bk.S))
    return bk.plus(p, bk.box(x0 + bk.S / 2, m0, x1 - bk.S / 2, m1))


def o_balken(gross):
    """Ө ө; der Balken im kleinen ist duenner, damit die Innenraeume offen bleiben."""
    p = bk.form("O" if gross else "o")
    x0, _, x1, _ = p.bounds
    m0, m1 = (bk.M0, bk.M1) if gross else (bk.X / 2 - 48, bk.X / 2 + 48)
    return bk.plus(p, bk.box(x0 + bk.S / 2, m0, x1 - bk.S / 2, m1))


def ge_balken(gross):
    if gross:
        return bk.plus(bk.trans(bk.ge(), dx=20), bk.box(10, bk.M0 - 20, 470, bk.M1 - 30))
    return bk.plus(bk.trans(bk.form("r"), dx=35), bk.box(10, bk.XM0 - 45, 385, bk.XM0 + 60))


def en_fuss(gross):
    p = bk.form("H") if gross else bk.k_en()
    x, rand = p.bounds[2], 90 if gross else 80
    return bk.plus(p, bk.box(x - 60, 0, x + rand, bk.S), (bk.fuss if gross else bk.xfuss)(x + rand - bk.S))


def langes_bein(p, rechts, breite, neigung, tiefe):
    """Қ Җ: das rechte Bein laeuft unter die Grundlinie weiter.

    rechts, breite: Beinende auf der Grundlinie; neigung: waagerecht je senkrecht.
    """
    d = neigung * tiefe
    return bk.plus(p, bk.poly((rechts - breite, 0), (rechts, 0), (rechts + d, -tiefe), (rechts - breite + d, -tiefe)))


def ue(gross, strich=False):
    """Ү ү wie das lateinische Y; Ұ ұ mit Querstrich durch den Stiel."""
    if gross:
        p = bk.form("Y")
        x0, _, x1, _ = p.bounds
        m, breite, y = (x0 + x1) / 2, 235, 95
    else:
        x0, x1, m, breite, y = 45, 655, 350, 215, -95
        r = bk.GROSS
        p = bk.minus(bk.box(x0, 90, x1, bk.X, bl=r, br=r),
                     bk.box(x0 + bk.S, 90 + bk.S, x1 - bk.S, bk.X + 5, bl=r - bk.S, br=r - bk.S))
        p = bk.plus(p, bk.box(m - bk.S / 2, -200, m + bk.S / 2, 150))
    return bk.plus(p, bk.box(m - breite, y, m + breite, y + (95 if gross else 90))) if strich else p


def tenge():
    return bk.plus(bk.box(40, bk.H - 105, 680, bk.H), bk.box(40, bk.H - 295, 680, bk.H - 190),
                   bk.box(360 - bk.S / 2, 0, 360 + bk.S / 2, bk.H - 200))


def bein(p, rechts, breite, neigung, tiefe):
    # Der naechste Buchstabe rueckt ueber das Bein; Paare mit Unterlaengen regelt BEIN_ABSTAND.
    q = langes_bein(p, rechts, breite, neigung, tiefe)
    return q, rechts + 70 - q.bounds[2]


# (links, rechts, Wert): mehr Platz, wo das lange Bein oder der Haken sonst anstoesst
BEIN_ABSTAND = [("Ққ", "ј", 165), ("Ққ", "р)", 105), ("Ққ", "Д", 80), ("Ққ", ",;д", 60),
                ("Җҗ", "ј", 110), ("Җҗ", "р)", 50), ("Җҗ", "Д", 40), ("Җҗ", ",;д", 25), ("Ңң", "ј)", 45)]

WEITERE = {
    "Ә": (schwa(True), 62), "ә": (schwa(False), 49), "Ө": (o_balken(True), 62), "ө": (o_balken(False), 49),
    "Ғ": (ge_balken(True), 20), "ғ": (ge_balken(False), 24), "Ң": (en_fuss(True), 20), "ң": (en_fuss(False), 20),
    "Қ": bein(bk.form("K"), 808, 181, 360 / 350, 170), "қ": bein(bk.k_ka(), 680, 183, 1.037, 145),
    "Җ": bein(bk.sche(), bk.sche().bounds[2], 151, 185 / 286, 170),
    "җ": bein(bk.k_sche(), bk.k_sche().bounds[2], 152.5, 135 / 203, 145),
    "Ү": (ue(True), 30), "ү": (ue(False), 45), "Ұ": (ue(True, True), 30), "ұ": (ue(False, True), 45),
    "Һ": (bk.trans(bk.tsche(), a=-1, d=-1, dx=814, dy=bk.H), 60), "₸": (tenge(), 40),
}

SYMBOLE = WEITERE | {"№": (nummer(), 50), "₽": (rubel(), 45), "₴": (hrywnja(), 30), "ẞ": (gross_eszett(), 36),
           "≤": (vergleich("<"), 50), "≥": (vergleich(">"), 35), "≠": (ungleich(), 67)}

# Betonungszeichen ohne eigene Breite; ohne GPOS landen sie ungefaehr ueber einem Kleinbuchstaben.
MARKE_X, MARKE_Y = -341, 588
for _z, _a in (("\u0301", 1), ("\u0300", -1)):
    _p = bk.trans(bk.strich_akzent(MARKE_Y), a=_a, dx=MARKE_X)
    SYMBOLE[_z] = (_p, -_p.bounds[2])
BETONBAR = "аеёиоуыэюяіїєрѣәөүұАЕИОУЫЭЮЯІЄРӘӨҮҰ"

# Zeichen, die ein vorhandenes Bild unveraendert uebernehmen
GLEICHES_BILD = {"ʼ": "’", "\u2010": "-", "\u2011": "-", "Ț": "Ţ", "ț": "ţ", "һ": "h"}
SCHMAL = "\u202f\u2009"  # schmale Leerzeichen, halbe Wortluecke


def verweisen(z, name):
    cmap[ord(z)] = name
    for t in font["cmap"].tables:
        if t.isUnicode():
            t.cmap[ord(z)] = name


def aufnehmen(z, glyph, masse, ordnung):
    name = f"uni{ord(z):04X}"
    ordnung.append(name)
    glyf.glyphs[name], hmtx.metrics[name] = glyph, masse
    verweisen(z, name)


def zeichnen():
    ordnung = font.getGlyphOrder()[:]
    neu = {}
    for ziel, quelle in bk.KOPIEN.items():
        q = cmap[ord(quelle)]
        neu[ziel] = (copy.deepcopy(glyf[q]), hmtx[q])
    for z, (p, rand) in (bk.NEU | SYMBOLE).items():
        flaeche = AreaPen()
        p.draw(flaeche)
        tt = TTGlyphPen(None)
        p.draw(TransformPen(Cu2QuPen(tt, 1, reverse_direction=flaeche.value > 0), (F, 0, 0, F, 0, 0)))
        g = tt.glyph()
        g.coordinates.toInt()
        g.recalcBounds(glyf)
        neu[z] = (g, (round((p.bounds[2] + rand) * F), g.xMin))
    for z in sorted(neu):
        aufnehmen(z, *neu[z], ordnung)
    for z, (basis, dx) in {"Ș": ("S", 536), "ș": ("s", 350)}.items():
        tt = TTGlyphPen(glyf.glyphs)
        tt.addComponent(basis, (1, 0, 0, 1, 0, 0))
        tt.addComponent("uni0326", (1, 0, 0, 1, dx, 0))
        aufnehmen(z, tt.glyph(), hmtx[basis], ordnung)
    for z in SCHMAL:
        aufnehmen(z, TTGlyphPen(None).glyph(), (hmtx["space"][0] // 2, 0), ordnung)
    for z, q in GLEICHES_BILD.items():
        verweisen(z, cmap[ord(q)])
    font.setGlyphOrder(ordnung)
    glyf.glyphOrder = ordnung
    for z in "Șș":
        glyf[cmap[ord(z)]].recalcBounds(glyf)
    return sorted(neu)


def kerning(zeichen):
    alt = font["kern"].kernTables[0].kernTable
    gpos = font["GPOS"].table

    def gpos_wert(a, b):
        for lookup in gpos.LookupList.Lookup:
            for st in lookup.SubTable:
                if a not in st.Coverage.glyphs:
                    continue
                if st.Format == 1:
                    for r in st.PairSet[st.Coverage.glyphs.index(a)].PairValueRecord:
                        if r.SecondGlyph == b:
                            return r.Value1.XAdvance or 0
                else:
                    k1, k2 = st.ClassDef1.classDefs.get(a, 0), st.ClassDef2.classDefs.get(b, 0)
                    v = st.Class1Record[k1].Class2Record[k2].Value1
                    return getattr(v, "XAdvance", 0) if v else 0
        return 0

    paare = {}
    for a in zeichen:
        for b in zeichen + list(".,"):
            if a in KANTE_RECHTS and (b in KANTE_LINKS or b in ".,"):
                w = gpos_wert(cmap[ord(KANTE_RECHTS[a])], cmap[ord(KANTE_LINKS.get(b, b))])
                if w:
                    paare[cmap[ord(a)], cmap[ord(b)]] = w
    for links, rechts, wert in BEIN_ABSTAND:
        for a in links:
            for b in rechts:
                paare[cmap[ord(a)], cmap[ord(b)]] = round(wert * F)
    for links, rechts, wert in bk.KERNING:
        for a in links:
            for b in rechts:
                if ord(a) < 0x400:
                    continue
                if a in KANTE_RECHTS and (b in KANTE_LINKS or b in ".,"):
                    continue  # hier gilt das Original
                anteil = 1 if a in VOLL else ANTEIL
                paare.setdefault((cmap[ord(a)], cmap[ord(b)]), round(wert * anteil * F))

    wie = {"uni0218": "S", "uni0219": "s"}  # Ș ș bekommen die Abstaende von S s
    latein = list(dict.fromkeys(n for u, n in cmap.items() if u < 0x400 or 0x2010 <= u <= 0x2026))
    for a in latein:
        for b in latein:
            if a in wie or b in wie:
                w = gpos_wert(wie.get(a, a), wie.get(b, b))
                if w:
                    paare[a, b] = w
    alt.update(paare)
    werte = {k: (builder.buildValue({"XAdvance": w}), None) for k, w in paare.items()}
    gpos.LookupList.Lookup.append(builder.buildLookup(builder.buildPairPosGlyphs(werte, font.getReverseGlyphMap())))
    gpos.LookupList.LookupCount = len(gpos.LookupList.Lookup)
    feature = gpos.FeatureList.FeatureRecord[0].Feature
    feature.LookupListIndex.append(gpos.LookupList.LookupCount - 1)
    feature.LookupCount = len(feature.LookupListIndex)
    # Das Original meldet Kerning nur fuer "latn" an
    vorlage = gpos.ScriptList.ScriptRecord[0].Script
    for tag in ("DFLT", "cyrl"):
        r = ot.ScriptRecord()
        r.ScriptTag, r.Script = tag, copy.deepcopy(vorlage)
        r.Script.LangSysRecord, r.Script.LangSysCount = [], 0
        gpos.ScriptList.ScriptRecord.append(r)
    gpos.ScriptList.ScriptRecord.sort(key=lambda r: r.ScriptTag)
    gpos.ScriptList.ScriptCount = len(gpos.ScriptList.ScriptRecord)
    return len(paare)


def betonung():
    """Setzt Akut und Gravis mittig ueber die Vokale (GPOS "mark")."""
    basen = {}
    for z in BETONBAR:
        if ord(z) in cmap:
            g = glyf[cmap[ord(z)]]
            luft = 52 if z.isupper() else 60
            basen[cmap[ord(z)]] = {0: builder.buildAnchor(round((g.xMin + g.xMax) / 2), round(g.yMax + luft * F))}
    anker = builder.buildAnchor(round(MARKE_X * F), round(MARKE_Y * F))
    marken = {cmap[u]: (0, anker) for u in (0x300, 0x301)}
    gpos = font["GPOS"].table
    gpos.LookupList.Lookup.append(builder.buildLookup(
        [builder.buildMarkBasePosSubtable(marken, basen, font.getReverseGlyphMap())]))
    gpos.LookupList.LookupCount = len(gpos.LookupList.Lookup)
    f = ot.FeatureRecord()
    f.FeatureTag, f.Feature = "mark", ot.Feature()
    f.Feature.FeatureParams = None
    f.Feature.LookupListIndex, f.Feature.LookupCount = [gpos.LookupList.LookupCount - 1], 1
    gpos.FeatureList.FeatureRecord.append(f)
    gpos.FeatureList.FeatureCount = len(gpos.FeatureList.FeatureRecord)
    for skript in gpos.ScriptList.ScriptRecord:
        for ls in [skript.Script.DefaultLangSys, *(x.LangSys for x in skript.Script.LangSysRecord)]:
            if ls:
                ls.FeatureIndex.append(gpos.FeatureList.FeatureCount - 1)
                ls.FeatureCount = len(ls.FeatureIndex)
    klassen = {n: 1 for n in font.getGlyphOrder()[1:]}
    klassen |= {n: 3 for u, n in cmap.items() if unicodedata.category(chr(u)) == "Mn"}
    font["GDEF"] = newTable("GDEF")
    font["GDEF"].table = ot.GDEF()
    font["GDEF"].table.Version = 0x00010000
    font["GDEF"].table.GlyphClassDef = ot.GlyphClassDef()
    font["GDEF"].table.GlyphClassDef.classDefs = klassen
    font["GDEF"].table.AttachList = font["GDEF"].table.LigCaretList = font["GDEF"].table.MarkAttachClassDef = None


def benennen():
    name = font["name"]
    copyright_alt = name.getDebugName(0).replace("ReservedFont", "Reserved Font")
    texte = {
        0: f"{copyright_alt}. Cyrillic extension Copyright (c) {JAHR} by {URHEBER} ({WEBSITE}).",
        1: NAME, 2: "Regular", 3: f"{VERSION};{NAME}-Regular", 4: f"{NAME} Regular",
        5: f"Version {VERSION}", 6: f"{NAME}-Regular", 8: URHEBER,
        9: f"Astigmatic (Latin), {URHEBER} (Cyrillic)", 11: WEBSITE,
        10: "Modified version of Audiowide by Astigmatic, extended with Cyrillic. Not endorsed by Astigmatic.",
        13: "This Font Software is licensed under the SIL Open Font License, Version 1.1. "
            "This license is available with a FAQ at: https://openfontlicense.org",
        14: "https://openfontlicense.org",
    }
    name.names = []
    for i, t in texte.items():
        name.setName(t, i, 3, 1, 0x409)
        name.setName(t, i, 1, 0, 0)
    o = font["OS/2"]
    o.achVendID = "    "
    o.ulUnicodeRange1 |= 1 << 9 | 1 << 5 | 1 << 6  # Cyrillic, Apostroph, Betonungszeichen
    o.ulUnicodeRange2 |= 1 << 1 | 1 << 3  # Waehrungs- und buchstabenaehnliche Symbole
    if o.version >= 1:
        o.ulCodePageRange1 |= 1 << 2   # Windows-1251
    font["head"].fontRevision = float(VERSION)


def lizenz():
    text = (ORDNER / "quelle" / "OFL.txt").read_text(encoding="utf-8")
    kopf, rest = text.split("\n", 1)
    (ORDNER / "OFL.txt").write_text(
        f"{kopf}\nCopyright (c) {JAHR}, {URHEBER} ({WEBSITE}), Cyrillic extension \"{NAME}\"\n{rest}", encoding="utf-8", newline="\n")


def vorschau():
    from PIL import Image, ImageDraw, ImageFont
    ttf = str(ORDNER / f"{NAME}-Regular.ttf")
    gross, mittel = ImageFont.truetype(ttf, 110), ImageFont.truetype(ttf, 46)
    im = Image.new("RGB", (1600, 980), "white")
    d = ImageDraw.Draw(im)
    d.text((40, 20), f"{NAME}  Буквотрон", font=gross, fill="black")
    for i, t in enumerate(["ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz 0123456789",
                           "АБВГДЕЁЖЗИЙКЛМНОПРСТУФ", "ХЦЧШЩЪЫЬЭЮЯ ЃЌЅЏЉЊЈЋЂ ҐЄІЇЎ",
                           "абвгдеёжзийклмнопрстуф", "хцчшщъыьэюя ѓќѕџљњјћђ ґєіїў",
                           "ӘҒҚҢӨҰҮҺҖ  әғқңөұүһҗ", "Съешь ещё этих мягких булок", "Ѕвезда, ѓубре, ќерка, џеб", "Љубав, његов ђак, ћуприја   № 25  90 ₽  50 ₴  70 €  80 ₸"]):
        d.text((40, 190 + 75 * i), t, font=mittel, fill="black")
    im.save(ORDNER / "vorschau.png")


if __name__ == "__main__":
    zeichen = zeichnen()
    n = kerning(zeichen)
    betonung()
    benennen()
    font.save(ORDNER / f"{NAME}-Regular.ttf")
    font.flavor = "woff2"
    font.save(ORDNER / f"{NAME}-Regular.woff2")
    lizenz()
    vorschau()
    print(f"{NAME}: {len(zeichen)} neue Zeichen, {n} kyrillische Kerning-Paare")
