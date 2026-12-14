# /// script
# requires-python = ">=3.10"
# dependencies = ["fonttools", "skia-pathops", "pillow"]
# ///
"""Baut die kyrillischen Buchstaben im Stil der lateinischen neu.

Aufruf:  uv run build_kyrillisch.py
Liest font.woff (bleibt unveraendert), schreibt font_kyrillisch.woff und vergleich.png.
"""
import copy
import os
from io import BytesIO
from pathlib import Path

import pathops
from fontTools.pens.areaPen import AreaPen
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont

HIER = Path(__file__).resolve().parent
QUELLE, ZIEL, BILD = (HIER / n for n in ("font.woff", "font_kyrillisch.woff", "vergleich.png"))
QUELLE = Path(os.environ.get("KYR_QUELLE", QUELLE))  # build_bukvotron.py setzt hier das Audiowide-Original ein

# Masse aus den lateinischen Versalien
H = 700            # Versalhoehe
S = 127            # Strichstaerke
M0, M1 = 286, 414  # Mittelbalken
L = 74             # linker Stammrand
GROSS, KLEIN = 178, 64  # Eckenradien (C bzw. B/D/E)
SPALT = 50         # Luecke zwischen Stamm und Mittelbalken (B, K, P)
FUSS = -100        # Unterlaenge von Д Ц Щ Џ
K = 0.5523

font = TTFont(QUELLE)
cmap = font.getBestCmap()
glyf, hmtx = font["glyf"], font["hmtx"]
gs = font.getGlyphSet()


# ---------- Grundformen ----------
def poly(*punkte):
    """Polygon; Punkte (x, y) oder (x, y, radius)."""
    p = pathops.Path()
    pen = p.getPen()
    n = len(punkte)
    for i, pt in enumerate(punkte):
        x, y = pt[:2]
        r = pt[2] if len(pt) > 2 else 0
        if not r:
            (pen.lineTo if i else pen.moveTo)((x, y))
            continue

        def richtung(q):
            dx, dy = q[0] - x, q[1] - y
            d = (dx * dx + dy * dy) ** 0.5
            return dx / d, dy / d

        a, b = richtung(punkte[i - 1]), richtung(punkte[(i + 1) % n])
        start = (x + a[0] * r, y + a[1] * r)
        (pen.lineTo if i else pen.moveTo)(start)
        pen.curveTo((x + a[0] * r * (1 - K), y + a[1] * r * (1 - K)),
                    (x + b[0] * r * (1 - K), y + b[1] * r * (1 - K)),
                    (x + b[0] * r, y + b[1] * r))
    pen.closePath()
    return p


def box(x0, y0, x1, y1, bl=0, br=0, tr=0, tl=0):
    return poly((x0, y0, bl), (x1, y0, br), (x1, y1, tr), (x0, y1, tl))


def plus(*teile):
    r = teile[0]
    for t in teile[1:]:
        r = pathops.op(r, t, pathops.PathOp.UNION)
    return r


def minus(a, *teile):
    for t in teile:
        a = pathops.op(a, t, pathops.PathOp.DIFFERENCE)
    return a


def innen(r):
    return max(r - S, 0)


def form(zeichen):
    """Umriss eines vorhandenen Zeichens."""
    p = pathops.Path()
    gs[cmap[ord(zeichen)]].draw(p.getPen(glyphSet=gs))
    return plus(p, pathops.Path())


def trans(p, a=1, d=1, dx=0, dy=0):
    q = pathops.Path()
    p.draw(TransformPen(q.getPen(), (a, 0, 0, d, dx, dy)))
    return q


def gespiegelt(zeichen):
    return trans(form(zeichen), a=-1, dx=hmtx[cmap[ord(zeichen)]][0])


def akzent(vorlage):
    """Akzent ueber einem lateinischen Buchstaben, auf x=0 zentriert."""
    ab = 715 if vorlage.isupper() else 545
    p = pathops.op(form(vorlage), box(-500, ab, 2000, 1500), pathops.PathOp.INTERSECTION)
    x0, _, x1, _ = p.bounds
    return trans(p, dx=-(x0 + x1) / 2)


def bogen_akzent(y):
    """Bogen fuer й ў: kleine Schale mit den Ecken der Buchstaben."""
    b, h, t = 330, 155, 92
    return minus(box(-b / 2, y, b / 2, y + h, 95, 95), box(-b / 2 + t, y + t, b / 2 - t, y + h + 5, 20, 20))


def strich_akzent(y):
    """Akut fuer ќ ѓ: gleichmaessig dick, waagerecht geschnitten, etwa so schraeg wie die Arme des К."""
    h, lauf, b = 140, 165, 135
    g = (lauf + b) / 2
    return poly((-g, y), (-g + b, y), (g, y + h), (g - b, y + h))


def mit_akzent(p, art, gross=False):
    """art: "bogen", "akut" oder "gravis"; mittig ueber dem Buchstaben."""
    y = 752 if gross else 588
    a = bogen_akzent(y) if art == "bogen" else strich_akzent(y)
    if art == "gravis":
        a = trans(a, a=-1)
    x0, _, x1, _ = p.bounds
    return plus(p, trans(a, dx=(x0 + x1) / 2))


# ---------- Bauteile ----------
def stamm(x, **ecken):
    return box(x, 0, x + S, H, **ecken)


def bauch(stamm_x, rechts, spalt=True):
    """Unterer Bogen von Ь Б Ъ Ы Љ Њ, wie beim B mit Luecke am Stamm."""
    r = 165
    ring = minus(box(stamm_x, 0, rechts, M1, bl=KLEIN, br=r, tr=r),
                 box(stamm_x + S, S, rechts - S, M0, br=innen(r), tr=innen(r)))
    if spalt:
        ring = minus(ring, box(stamm_x + S, S, stamm_x + S + SPALT, M1 + 5))
    return ring


def bogen_oben(x0, x1, tl, tr=KLEIN):
    return minus(box(x0, 0, x1, H, tl=tl, tr=tr),
                 box(x0 + S, -5, x1 - S, H - S, tl=innen(tl), tr=innen(tr)))


def wanne(x0, x1, bl, br):
    return minus(box(x0, 0, x1, H, bl=bl, br=br),
                 box(x0 + S, S, x1 - S, H + 5, bl=innen(bl), br=innen(br)))


def ring(x0, y0, x1, y1, r):
    i = innen(r)
    return minus(box(x0, y0, x1, y1, r, r, r, r), box(x0 + S, y0 + S, x1 - S, y1 - S, i, i, i, i))


def fuss(x):
    return box(x, FUSS, x + S, S)


# ---------- Buchstaben ----------
def be():
    return plus(stamm(L, bl=KLEIN, tl=KLEIN), box(L + KLEIN, H - S, 715, H), bauch(L, 745))


def ge(hoch=False):
    p = minus(box(L, 0, 650, H, tl=GROSS), box(L + S, -5, 655, H - S, tl=innen(GROSS)))
    return plus(p, box(650 - S, H - S, 650, H + 130)) if hoch else p


def de():
    return plus(bogen_oben(115, 745, 300), box(20, 0, 840, S), fuss(20), fuss(840 - S))


def zhe(hoehe, m0, m1, spalt, kurz, lauf):
    """Ж: Stamm mit zwei Armen; steilere Arme behalten die volle Strichstaerke."""
    w = S * (1 + (lauf / m0) ** 2) ** 0.5
    a = S / 2 + spalt
    b = a + kurz
    tr = b + lauf + w
    kerbe = tr - lauf / m0 * (hoehe / 2)
    arm = poly((a, m0), (b, m0), (b + lauf, 0), (tr, 0), (kerbe, hoehe / 2),
               (tr, hoehe), (b + lauf, hoehe), (b, m1), (a, m1))
    return trans(plus(box(-S / 2, 0, S / 2, hoehe), arm, trans(arm, a=-1)), dx=tr + 18)


def sche():
    return zhe(H, M0, M1, spalt=46, kurz=14, lauf=185)


def ze():
    # rechte Haelfte des B, links offen
    p = minus(form("B"), box(0, -5, 200, 705))
    p = plus(p, box(200, M0, 300, M1))
    return trans(p, dx=-140)


def je():
    return plus(form("C"), box(64 + S + SPALT, M0, 640, M1))


def tsche():
    p = minus(box(60, 230, 740, H, bl=GROSS), box(60 + S, 230 + S, 740 - S, H + 5, bl=innen(GROSS)))
    return plus(p, box(740 - S, 0, 740, H))


def u():
    p = minus(box(50, 230, 740, H, bl=GROSS), box(50 + S, 230 + S, 740 - S, H + 5, bl=innen(GROSS)))
    haken = minus(box(120, 0, 740, H, br=GROSS), box(115, S, 740 - S, H + 5, br=innen(GROSS)))
    return plus(p, haken)


def scha(fuss_rechts=False):
    innenraum = 245
    m = L + S + innenraum
    r = m + S + innenraum + S
    p = plus(wanne(L, r, GROSS, 0 if fuss_rechts else KLEIN), stamm(m))
    return plus(p, box(r - 60, 0, r + 90, S), fuss(r + 90 - S)) if fuss_rechts else p


def ze_fuss():
    return plus(wanne(L, 755, GROSS, 0), box(700, 0, 845, S), fuss(845 - S))


def ef():
    # Bauch fast versalhoch, Stamm ragt oben und unten etwas heraus, sonst wirkt Ф kleiner als ф
    return plus(ring(50, 40, 930, 660, 240), box(490 - S / 2, -50, 490 + S / 2, H + 50))


def ju():
    luecke, breite = 115, 615  # O-Teil etwas schmaler als das О, sonst wird Ю breiter als Щ
    x = L + S + luecke
    return plus(stamm(L), box(L, M0, x + S / 2, M1), ring(x, -10, x + breite, 710, 250))


def weich():
    return plus(stamm(L, bl=KLEIN), bauch(L, 735))


def hart():
    return plus(box(20, H - S, 200, H), stamm(175, bl=KLEIN), bauch(175, 825))


def jery():
    # Bogen schmaler als beim Ь, Strich nah dran: sonst liest sich Ы wie zwei Buchstaben
    raum, luecke = 290, 60
    r = L + S + raum + S
    return plus(stamm(L, bl=KLEIN), bauch(L, r), stamm(r + luecke))


def lje():
    # Innenraeume enger als bei Л und Ь, damit die Verbindung nicht breiter als Ш wird
    links, raum_l, raum_r = 40, 255, 230
    x = links + S + raum_l
    return plus(bogen_oben(links, x + S, 300), box(x, 0, x + S + 50, S), bauch(x, x + S + raum_r + S))


def nje():
    raum_l, raum_r = 270, 230
    x = L + S + raum_l
    return plus(stamm(L), stamm(x), box(L, M0, x + S + 60, M1),
                box(x, 0, x + S + 80, S), bauch(x, x + S + raum_r + S, spalt=False))


def tsche_serb(haken=False):
    """Ћ, mit Haken Ђ."""
    x, r = 140, 780
    bogen = minus(box(x, 0, r, M1 + 20, tr=GROSS, br=GROSS if haken else 0),
                  box(x - 5, S if haken else -5, r - S, M1 + 20 - S, tr=innen(GROSS), br=innen(GROSS) if haken else 0))
    if haken:
        bogen = minus(bogen, box(0, -5, 430, S + 5))
    return plus(box(20, H - S, 640, H), stamm(x), bogen)


def dzhe():
    m = (L + 775) / 2
    return plus(wanne(L, 775, KLEIN, KLEIN), box(m - S / 2, FUSS, m + S / 2, S))


# ---------- Kleinbuchstaben ----------
X = 528             # x-Hoehe
XM0, XM1 = 203, 325  # Mittelbalken
XL = 57             # linker Stammrand
XFUSS = -75         # Unterlaenge von д ц щ џ
XR = 140            # Radius kleiner Boegen


def xstamm(x, **ecken):
    return box(x, 0, x + S, X, **ecken)


def xbogen(x0, x1, tl, tr=KLEIN):
    return minus(box(x0, 0, x1, X, tl=tl, tr=tr),
                 box(x0 + S, -5, x1 - S, X - S, tl=innen(tl), tr=innen(tr)))


def xwanne(x0, x1, bl, br, unten=0):
    return minus(box(x0, unten, x1, X, bl=bl, br=br),
                 box(x0 + S, unten + S, x1 - S, X + 5, bl=innen(bl), br=innen(br)))


def xfuss(x):
    return box(x, XFUSS, x + S, S)


def xbauch(x, rechts, spalt=True):
    p = minus(box(x, 0, rechts, XM1, bl=KLEIN, br=XR, tr=XR),
              box(x + S, S, rechts - S, XM0, br=innen(XR), tr=innen(XR)))
    return minus(p, box(x + S, S, x + S + SPALT, XM1 + 5)) if spalt else p


def k_be():
    p = plus(ring(49, 0, 634, 490, GROSS), box(49, 200, 49 + S, 550))
    p = minus(p, box(49 + S, 490 - S, 49 + S + SPALT, 495), box(49 + S, 300, 49 + S + 30, 495))
    dach = minus(box(49, 400, 600, 730, tl=GROSS), box(49 + S, 395, 605, 730 - S, tl=innen(GROSS)))
    return plus(p, dach)


def k_we():
    p = plus(box(XL, XM0, 600, X, tl=KLEIN, tr=XR, br=XR), box(XL, 0, 634, XM1, bl=KLEIN, br=XR, tr=XR))
    i = innen(XR)
    return minus(p, box(XL + S, XM1, 600 - S, X - S, tr=i, br=i), box(XL + S, S, 634 - S, XM0, tr=i, br=i),
                 box(XL + S, S, XL + S + SPALT, X - S))


def k_ge(hoch=False):
    return plus(form("r"), box(521 - S, X - S, 521, X + 110)) if hoch else form("r")


def k_de():
    return plus(xbogen(95, 595, 235), box(20, 0, 670, S), xfuss(20), xfuss(670 - S))


def k_sche():
    return zhe(X, XM0, XM1, spalt=45, kurz=6, lauf=135)


def k_se():
    p = minus(k_we(), box(0, -5, 190, 600))
    return trans(plus(p, box(130, 0, 260, S), box(130, X - S, 260, X), box(130, XM0, 260, XM1)), dx=-95)


def k_i():
    band = poly((XL, 0, 40), (184, 0), (647, 477), (647, X, 40), (520, X), (XL, 51))
    return plus(xstamm(XL, bl=40), xstamm(520, tr=40), band)


def k_ka():
    return pathops.op(form("k"), box(0, -5, 900, X), pathops.PathOp.INTERSECTION)


def k_em():
    v = poly((XL, X, 40), (184, X), (412, 215), (640, X), (767, X, 40), (767, 487), (412, 0, 40), (XL, 487))
    return plus(xstamm(XL, tl=40), xstamm(640, tr=40), v)


def k_en():
    return plus(xstamm(XL), xstamm(515), box(XL, XM0, 600, XM1))


def k_te():
    return plus(box(20, X - S, 580, X), xstamm(300 - S / 2))


def k_ef():
    return plus(ring(49, 0, 719, X, GROSS), box(384 - S / 2, -125, 384 + S / 2, 653))


def k_ze_fuss():
    return plus(xwanne(XL, 610, GROSS, 0), box(560, 0, 690, S), xfuss(690 - S))


def k_tsche():
    return plus(xwanne(XL, 620, GROSS, 0, unten=160), xstamm(620 - S))


def k_scha(fuss_rechts=False):
    p = plus(xwanne(XL, 818, GROSS, 0 if fuss_rechts else KLEIN), xstamm(437.5 - S / 2))
    return plus(p, box(750, 0, 898, S), xfuss(898 - S)) if fuss_rechts else p


def k_weich():
    return plus(xstamm(XL, bl=KLEIN), xbauch(XL, 620))


def k_hart():
    return plus(box(20, X - S, 170, X), xstamm(140, bl=KLEIN), xbauch(140, 700))


def k_jery():
    raum, luecke = 215, 58
    r = XL + S + raum + S
    return plus(xstamm(XL, bl=KLEIN), xbauch(XL, r), xstamm(r + luecke))


def k_je():
    return plus(form("c"), box(49 + S + SPALT, XM0, 520, XM1))


def k_ju():
    return plus(xstamm(XL), box(XL, XM0, 350, XM1), ring(275, 0, 820, X, GROSS))


def k_ja():
    # als kleines R gebaut, dann gespiegelt
    p = minus(box(XL, 160, 620, X, tl=KLEIN, tr=160, br=160),
              box(XL + S, 160 + S, 620 - S, X - S, tr=innen(160), br=innen(160)),
              box(XL + S, 155, XL + S + SPALT, 160 + S))
    bein = poly((275, 160), (460, 0), (654, 0), (469, 160), (469, 180), (275, 180))
    return trans(plus(p, xstamm(XL, tl=KLEIN), bein), a=-1, dx=674)


def k_lje():
    links, raum_l, raum_r = 35, 195, 185
    x = links + S + raum_l
    return plus(xbogen(links, x + S, 235), box(x, 0, x + S + 50, S), xbauch(x, x + S + raum_r + S))


def k_nje():
    raum_l, raum_r = 205, 185
    x = XL + S + raum_l
    return plus(xstamm(XL), xstamm(x), box(XL, XM0, x + S + 60, XM1),
                box(x, 0, x + S + 80, S), xbauch(x, x + S + raum_r + S, spalt=False))


def k_tsche_serb(haken=False):
    x, r = 90, 674
    unten = -229 if haken else 0
    bogen = minus(box(x, unten, r, X, tr=GROSS, br=GROSS if haken else 0),
                  box(x - 5, unten + S if haken else -5, r - S, X - S, tr=innen(GROSS), br=innen(GROSS) if haken else 0),
                  box(x - 5, -235, x + S + SPALT, X + 5))
    if haken:
        bogen = minus(bogen, box(0, -235, 400, 0))
    return plus(box(x, 0, x + S, 751), box(5, 595, 430, 700), bogen)


def k_dzhe():
    m = (XL + 630) / 2
    return plus(xwanne(XL, 630, KLEIN, KLEIN), box(m - S / 2, XFUSS, m + S / 2, S))


def k_je_kurz():
    """ј mit kurzem Haken: der lange des lateinischen j stoesst an у und fuellt Wortzwischenraeume."""
    x, links, unten, r = 87, -10, -229, 150
    haken = minus(box(links, unten, x + S, X, br=r), box(links - 5, unten + S, x, X + 5, br=innen(r)))
    return plus(haken, box(x, 636, x + S, 751))


def ji(vorlage, hoehe):
    """ї/Ї: Punkte enger und kleiner als beim lateinischen ï.

    Der Abstand im Zeichen (44) bleibt kleiner als der zwischen zwei ї (2 * 28), damit «її» als zwei Paare wirkt.
    """
    punkte = akzent(vorlage)
    rand, abstand, groesse = 28, 44, 0.87
    links = pathops.op(punkte, box(-500, 0, 0, 1500), pathops.PathOp.INTERSECTION)
    mitte_y = (links.bounds[1] + links.bounds[3]) / 2
    links = trans(links, a=groesse, d=groesse, dy=mitte_y * (1 - groesse))
    breite = links.bounds[2] - links.bounds[0]
    links = trans(links, dx=rand - links.bounds[0])
    mitte = rand + breite + abstand / 2
    return plus(box(mitte - S / 2, 0, mitte + S / 2, hoehe), links, trans(links, a=-1, dx=2 * mitte))


# Direkt aus dem Lateinischen (mit Hinting und Dickte)
KOPIEN = dict(zip("АВЕКМНОРСТХЅЈІ", "ABEKMHOPCTXSJI")) | {"Ё": "Ë"}
KOPIEN |= dict(zip("аеорсухѕігё", "aeopcyxsirë"))

# Zeichen: (Umriss, rechter Randabstand)
NEU = {
    "Б": (be(), 45), "Г": (ge(), 20), "Ґ": (ge(True), 20), "Д": (de(), 20), "Ж": (sche(), 18),
    "З": (ze(), 40), "И": (gespiegelt("N"), 74), "Л": (bogen_oben(61, 741, 350), 74),
    "П": (bogen_oben(L, 755, KLEIN), 74), "У": (u(), 70), "Ф": (ef(), 50), "Ц": (ze_fuss(), 20),
    "Ч": (tsche(), 74), "Ш": (scha(), 74), "Щ": (scha(True), 20), "Ъ": (hart(), 40),
    "Ы": (jery(), 74), "Ь": (weich(), 40), "Є": (je(), 46),
    "Э": (trans(je(), a=-1, dx=747), 64), "Ю": (ju(), 52), "Я": (gespiegelt("R"), 74),
    "Љ": (lje(), 40), "Њ": (nje(), 40), "Ћ": (tsche_serb(), 70), "Ђ": (tsche_serb(True), 50),
    "Џ": (dzhe(), 74),
}
NEU |= {
    "Й": (mit_akzent(NEU["И"][0], "bogen", gross=True), 74), "Ѝ": (mit_akzent(NEU["И"][0], "gravis", gross=True), 74),
    "Ў": (mit_akzent(NEU["У"][0], "bogen", gross=True), 70), "Ѓ": (mit_akzent(NEU["Г"][0], "akut", gross=True), 20),
    "Ќ": (mit_akzent(form("K"), "akut", gross=True), 6),
}
NEU |= {
    "б": (k_be(), 49), "в": (k_we(), 40), "ґ": (k_ge(True), 24), "д": (k_de(), 20), "ж": (k_sche(), 18),
    "з": (k_se(), 40), "и": (k_i(), 57), "к": (k_ka(), 12), "л": (gespiegelt("n"), 60), "м": (k_em(), 57),
    "н": (k_en(), 57), "п": (xbogen(XL, 635, KLEIN), 57), "т": (k_te(), 20), "ф": (k_ef(), 49),
    "ц": (k_ze_fuss(), 20), "ч": (k_tsche(), 57), "ш": (k_scha(), 57), "щ": (k_scha(True), 20),
    "ъ": (k_hart(), 40), "ы": (k_jery(), 57), "ь": (k_weich(), 40), "є": (k_je(), 45),
    "э": (trans(k_je(), a=-1, dx=616), 49), "ю": (k_ju(), 49), "я": (k_ja(), 57),
    "љ": (k_lje(), 40), "њ": (k_nje(), 40), "ћ": (k_tsche_serb(), 57), "ђ": (k_tsche_serb(True), 57),
    "џ": (k_dzhe(), 57), "ј": (k_je_kurz(), 62),
    "ї": (ji("ï", X), 28), "Ї": (ji("Ï", H), 28),
}
NEU |= {
    "й": (mit_akzent(NEU["и"][0], "bogen"), 57), "ѝ": (mit_akzent(NEU["и"][0], "gravis"), 57),
    "ў": (mit_akzent(form("y"), "bogen"), 62), "ѓ": (mit_akzent(form("r"), "akut"), 24),
    "ќ": (mit_akzent(k_ka(), "akut"), 12),
    "ѐ": (mit_akzent(form("e"), "gravis"), 26), "Ѐ": (mit_akzent(form("E"), "gravis", gross=True), 49),
}

# ---------- Kerning ----------
# (linke Zeichen, rechte Zeichen, Wert); bei Ueberschneidung gilt die erste Regel.
# Ersetzt auch das lateinische Kerning des Originals, dessen Werte fehlerhaft sind.
KERNING = [
    ("ГҐЃТ", ".,", -140), ("Р", ".,", -100), ("гґѓт", ".,", -80),
    ("ГҐЃТ", "Ј", -100), ("ГҐЃ", "Д", -80), ("Т", "Д", -50),
    ("ГҐЃТ", "АЛЉ", -55), ("ГҐЃТ", "ОСЄ", -28), ("ГҐЃТ", "Ф", -20),
    ("ГҐЃТ", "аеосєдлљ", -105), ("ГҐЃТ", "вгжзикмнпрстухцчшщъыьэюяѕњџ", -75),
    ("Р", "Д", -45), ("Р", "Ј", -60),
    ("ЬЪЉЊ", "ТЪЋЂ", -75), ("ьъљњ", "тъ", -55),
    ("КЌЖХ", "ОСЄФ", -25), ("ОЮФ", "ХЖ", -20),
    ("кќжх", "аеёѐосєф", -15), ("оюфеёѐ", "хж", -12),
    ("гґѓт", "д", -45), ("гґѓт", "а", -32), ("гґѓт", "лљоеёѐсєф", -22),
    ("ДЦЩдцщ", "ј", 38),  # Fuss und Haken auseinanderhalten
    # Latein
    ("T", ".,", -140), ("FVY", ".,", -110), ("P", ".,", -100), ("W", ".,", -40),
    ("T", "J", -100), ("F", "J", -80), ("P", "J", -60),
    ("T", "A", -55), ("FVY", "A", -40), ("T", "OCGQ", -28),
    ("T", "acdegoqs", -105), ("T", "mnpruvwxyz", -75),
    ("FVY", "acdegoqs", -40), ("F", "mnpruvwxyz", -40), ("Y", "mnpruyz", -40),
    ("L", "T", -110), ("L", "VY", -80), ("L", "W", -40), ("L", "'\"", -100), ("L", "vy", -40),
    ("KX", "OCGQ", -25), ("OD", "X", -20), ("kx", "acdegoq", -15), ("o", "x", -12),
    ("rt", ".,", -80), ("fv", ".,", -50), ("rt", "a", -32), ("rt", "cdegoq", -22),
]


def kerning():
    from fontTools.otlLib import builder
    from fontTools.ttLib import newTable
    from fontTools.ttLib.tables._k_e_r_n import KernTable_format_0

    paare = {}
    for links, rechts, wert in KERNING:
        for a in links:
            for b in rechts:
                paare.setdefault((cmap[ord(a)], cmap[ord(b)]), wert)

    # GPOS fuer moderne Programme
    gpos = font["GPOS"].table
    werte = {k: (builder.buildValue({"XAdvance": w}), None) for k, w in paare.items()}
    # Das Original hat nur das eine (fehlerhafte) kern-Feature, es wird ganz ersetzt.
    assert [e.FeatureTag for e in gpos.FeatureList.FeatureRecord] == ["kern"]
    gpos.LookupList.Lookup = [
        builder.buildLookup(builder.buildPairPosGlyphs(werte, font.getReverseGlyphMap()))]
    gpos.LookupList.LookupCount = 1
    eintrag = gpos.FeatureList.FeatureRecord[0].Feature
    eintrag.LookupListIndex, eintrag.LookupCount = [0], 1

    # alte kern-Tabelle fuer Programme, die nur diese lesen (FreeType)
    t = KernTable_format_0()
    t.coverage, t.tupleIndex, t.apple, t.kernTable = 1, None, False, paare
    font["kern"] = k = newTable("kern")
    k.version, k.kernTables = 0, [t]


def schreiben():
    for ziel, quelle in KOPIEN.items():
        q = cmap[ord(quelle)]
        glyf[cmap[ord(ziel)]] = copy.deepcopy(glyf[q])
        hmtx[cmap[ord(ziel)]] = hmtx[q]
    if 0x400 not in cmap:  # Ѐ fehlt im Original
        cmap[0x400] = "uni0400"
        font.setGlyphOrder(font.getGlyphOrder() + ["uni0400"])
        glyf.glyphOrder = font.getGlyphOrder()
        for t in font["cmap"].tables:
            if t.isUnicode():
                t.cmap[0x400] = "uni0400"
    for z, (p, rand) in NEU.items():
        name = cmap[ord(z)]
        flaeche = AreaPen()
        p.draw(flaeche)
        tt = TTGlyphPen(None)  # TrueType: Aussenkonturen im Uhrzeigersinn
        p.draw(Cu2QuPen(tt, 0.8, reverse_direction=flaeche.value > 0))
        g = tt.glyph()
        g.coordinates.toInt()
        g.recalcBounds(glyf)
        glyf[name] = g
        hmtx[name] = (round(p.bounds[2]) + rand, g.xMin)
    kerning()
    font.save(ZIEL)


def bild():
    from PIL import Image, ImageDraw, ImageFont

    def laden(pfad, groesse):
        f = TTFont(pfad)
        f.flavor = None
        b = BytesIO()
        f.save(b)
        b.seek(0)
        return ImageFont.truetype(b, groesse)

    alt, neu, klein = laden(QUELLE, 64), laden(ZIEL, 64), ImageFont.load_default(16)
    zeilen = [("Latein", neu, "ABCDEFGHIJKLMNOPQRSTUVWXYZ"), ("Latein", neu, "abcdefghijklmnopqrstuvwxyz 0123"),
              ("neu", neu, "АБВГДЕЖЗИЙКЛМНОПРСТУФ"), ("neu", neu, "ХЦЧШЩЪЫЬЭЮЯ ЃЌЅЏЉЊЈЋЂЍ"),
              ("alt", alt, "абвгдежзийклмнопрстуфхцчшщъыьэюя"),
              ("neu", neu, "абвгдежзийклмнопрсту"), ("neu", neu, "фхцчшщъыьэюя ёѐґєіїў"),
              ("alt", alt, "ѓќѕџљњјћђѝ"), ("neu", neu, "ѓќѕџљњјћђѝ"),
              ("russisch", neu, "Съешь ещё этих мягких булок"), ("russisch", neu, "Завод энергии, жёлтый щит"),
              ("mazedonisch", neu, "Ѕвезда, ќерка, ѓубре, џеб"), ("serbisch", neu, "Љубав, његов ђак, ћуприја"),
              ("gemischt", neu, "Bukvotron Буквотрон 0123")]
    im = Image.new("RGB", (1640, 105 * len(zeilen) + 20), "white")
    d = ImageDraw.Draw(im)
    for i, (t, f, s) in enumerate(zeilen):
        y = 15 + 105 * i
        d.text((10, y + 30), t, font=klein, fill="#888")
        d.text((120, y), s, font=f, fill="#b00" if t == "alt" else "black")
    im.save(BILD)


if __name__ == "__main__":
    schreiben()
    bild()
    print("geschrieben:", ZIEL.name, BILD.name)
