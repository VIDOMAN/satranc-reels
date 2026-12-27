#!/usr/bin/env python3
"""Satranç Reels üreticisi. Gerekenler: pip install pillow zstandard  +  ffmpeg"""
import csv, io, json, math, os, random, subprocess, sys, time, urllib.request, wave
from array import array
from datetime import date
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageFont

ADET = int(os.environ.get("ADET", 20))  # günde üretilecek video sayısı
SAKLA = 600  # panelde tutulan en yeni video sayısı
BURASI = Path(__file__).resolve().parent
KOK = Path(os.environ.get("KLASOR", BURASI))
PANEL = KOK / "panel"
DB = BURASI / "lichess_db_puzzle.csv.zst"
URL = "https://database.lichess.org/lichess_db_puzzle.csv.zst"
KAYIT = KOK / "kayit.json"
HAVUZ = KOK / "havuz.json"
DEMO = ["00sHx", "q3k1nr/1pp1nQpp/3p4/1P2p3/4P3/B1PP1b2/B5PP/5K2 b k - 0 17",
        "e8d7 a2e6 d7d8 f7f8", "1760", "mate mateIn2"]
TEMALAR = [((238,238,210), (118,150,86)), ((240,217,181), (181,136,99)),
           ((222,227,230), (80,125,180)), ((235,225,250), (125,95,180))]
MUZIK = True  # Instagram'dan şarkı ekleyeceksen False yap
SR, SARI = 44100, (255, 214, 10)

def font(adlar, boy):
    for ad in adlar:
        try: return ImageFont.truetype(ad, boy)
        except OSError: pass
    sys.exit("Font bulunamadı: " + ", ".join(adlar))

def anton():
    hedef = BURASI / "Anton-Regular.ttf"
    if not hedef.exists():
        try: urllib.request.urlretrieve("https://github.com/google/fonts/raw/main/ofl/anton/Anton-Regular.ttf", hedef)
        except OSError: pass
    return str(hedef)

YAZI = [anton(), "DejaVuSans-Bold.ttf", "arialbd.ttf"]
TAS = font(["DejaVuSans.ttf", "seguisym.ttf", "/System/Library/Fonts/Apple Symbols.ttf"], 106)

def kare(s): return ord(s[0]) - 97, int(s[1]) - 1

def oku(fen):
    tahta = {}
    for r, sira in enumerate(fen.split()[0].split("/")):
        s = 0
        for c in sira:
            if c.isdigit(): s += int(c)
            else: tahta[(s, 7 - r)] = c; s += 1
    return tahta

def oyna(tahta, m):
    a, h = kare(m[:2]), kare(m[2:4])
    y = dict(tahta); t = y.pop(a)
    if t in "Pp" and a[0] != h[0] and h not in tahta: y.pop((h[0], a[1]))  # geçerken alma
    if t in "Kk" and abs(h[0] - a[0]) == 2:  # rok
        eski, yeni = (7, 5) if h[0] == 6 else (0, 3)
        y[(yeni, a[1])] = y.pop((eski, a[1]))
    y[h] = (m[4].upper() if t.isupper() else m[4]) if len(m) > 4 else t
    return y

def sahta(t, beyaz):
    """Şah çekilen kralın karesini döndürür, yoksa None."""
    sx, sy = next(k for k, p in t.items() if p == ("K" if beyaz else "k"))
    for (x, y), p in t.items():
        if p.isupper() == beyaz: continue
        dx, dy, q = sx - x, sy - y, p.lower()
        duz, capraz = dx == 0 or dy == 0, abs(dx) == abs(dy)
        if q == "p": vurur = abs(dx) == 1 and dy == (1 if p == "P" else -1)
        elif q == "n": vurur = {abs(dx), abs(dy)} == {1, 2}
        elif q == "k": vurur = max(abs(dx), abs(dy)) == 1
        else:
            vurur = (q != "b" and duz) or (q != "r" and capraz)
            n = max(abs(dx), abs(dy))
            vurur = vurur and not any((x + dx * i // n, y + dy * i // n) in t for i in range(1, n))
        if vurur: return sx, sy

def ses_uret(olaylar, sure):
    """Tüm sesler ve ritim burada sentezlenir: özgün, telifsiz."""
    ses = [0.0] * int(sure * SR)
    def cal(t, uz, hz, guc, gur=0.0, kay=1.0, us=3):
        bas, n, faz = int(t * SR), int(uz * SR), 0.0
        for i in range(max(0, min(n, len(ses) - bas))):
            x = i / n
            faz += 6.2832 * hz * (1 + (kay - 1) * x) / SR
            ses[bas + i] += guc * (1 - x) ** us * ((1 - gur) * math.sin(faz) + gur * (random.random() * 2 - 1))
    if MUZIK:
        vurus, kok = 60 / random.randint(92, 112), random.choice([49, 55, 61.7])
        for i in range(int(sure / vurus)):
            t = i * vurus
            cal(t, .18, 110, .35, kay=.4)
            cal(t + vurus / 2, .05, 6000, .06, gur=1)
            cal(t, vurus * .9, kok * (1, 1, 1.19, .89)[i // 4 % 4], .18, us=1)
    efekt = {  # (gecikme, süre, Hz, güç, gürültü, kayma)
        "hamle": [(0, .09, 190, .8, .35, 1)],
        "alma": [(0, .16, 140, .9, .6, 1), (0, .2, 90, .6, 0, 1)],
        "rok": [(0, .09, 190, .8, .35, 1), (.11, .09, 160, .8, .35, 1)],
        "terfi": [(0, .4, 500, .5, 0, 3)],
        "sah": [(.05, .18, 880, .4, 0, 1), (.22, .22, 1320, .4, 0, 1)],
        "mat": [(0, 1.1, 80, 1, 0, .4), (0, .6, 3000, .35, 1, 1)],
        "tik": [(0, .05, 1500, .35, 0, 1)], "son_tik": [(0, .09, 2000, .55, 0, 1)],
        "giris": [(0, .45, 300, .5, .8, 4)]}
    for t, tur in olaylar:
        for g, uz, hz, guc, gur, kay in efekt[tur]: cal(t + g, uz, hz, guc, gur, kay, 2)
    return array("h", (int(max(-1, min(1, v * .8)) * 32000) for v in ses)).tobytes()

def video(satir):
    pid, fen, hamleler, elo = satir[0], satir[1], satir[2].split(), int(satir[3])
    etiket = satir[4].split() if len(satir) > 4 else []
    PANEL.mkdir(parents=True, exist_ok=True)
    ters = fen.split()[1] == "w"
    acik, koyu = random.choice(TEMALAR)
    mat = "mate" in etiket
    kanca = next((f"MATE IN {n}" for n in (1, 2, 3) if f"mateIn{n}" in etiket), None) or (
        "FIND THE SACRIFICE" if "sacrifice" in etiket else
        random.choice(["FIND THE BEST MOVE", "CAN YOU SEE IT?", "WHAT WOULD YOU PLAY?", "DON’T MISS THIS!"]))
    zemin = Image.new("RGB", (1, 1920))
    for y in range(1920): zemin.putpixel((0, y), tuple(int(c // 2 * (1 - y / 2400)) for c in koyu))
    zemin = zemin.resize((1080, 1920))

    def buyuk(d, metin, y, boy, renk="white"):
        f = font(YAZI, boy)
        while f.getlength(metin) > 1000: boy -= 8; f = font(YAZI, boy)
        d.text((540, y), metin, font=f, anchor="mm", fill=renk, stroke_width=8, stroke_fill="black")

    def xy(k):
        s, r = k
        return 44 + (7 - s if ters else s) * 124, 440 + (r if ters else 7 - r) * 124

    def ok(d, a, h, renk):
        (x1, y1), (x2, y2) = [(x + 62, y + 62) for x, y in (xy(a), xy(h))]
        u = math.hypot(x2 - x1, y2 - y1); ux, uy = (x2 - x1) / u, (y2 - y1) / u
        n_ = lambda i, g: (x1 + ux * i - uy * g, y1 + uy * i + ux * g)
        d.polygon([n_(20, 16), n_(u - 58, 16), n_(u - 58, 46), (x2, y2),
                   n_(u - 58, -46), n_(u - 58, -16), n_(20, -16)], fill=renk)

    koord = font(YAZI, 44)

    def ciz(tahta, alt="", vurgu=(), kayan=None, sah=None, bilgi=None):
        im = zemin.copy(); d = ImageDraw.Draw(im, "RGBA")
        for s in range(8):
            for r in range(8):
                x, y = xy((s, r))
                c = (235,64,52) if (s, r) == sah else (246,246,105) if (s, r) in vurgu else acik if (s + r) % 2 else koyu
                d.rectangle([x, y, x + 123, y + 123], fill=c)
        for i in range(8):
            d.text((106 + i * 124, 1461), "abcdefgh"[7 - i if ters else i], font=koord, anchor="mm", fill="white")
            d.text((22, 502 + i * 124), str(i + 1 if ters else 8 - i), font=koord, anchor="mm", fill="white")
        def tas(p, x, y):
            g, b = "♚♛♜♝♞♟"["kqrbnp".index(p.lower())], p.isupper()
            d.text((x + 66, y + 70), g, font=TAS, anchor="mm", fill=(30,30,30))
            d.text((x + 62, y + 62), g, font=TAS, anchor="mm", fill="white" if b else (15,15,15),
                   stroke_width=3 if b else 2, stroke_fill=(15,15,15) if b else (235,235,235))
        for k, p in tahta.items(): tas(p, *xy(k))
        if vurgu:  # hamle oku: çözen yeşil, rakip turuncu
            a, h = vurgu
            p = kayan[0] if kayan else tahta[h]
            ok(d, a, h, (30,190,80,215) if p.islower() == ters else (255,100,30,215))
        if kayan:
            p, a, h, t = kayan; (x1, y1), (x2, y2) = xy(a), xy(h)
            tas(p, x1 + (x2 - x1) * t, y1 + (y2 - y1) * t)
        buyuk(d, kanca, 210, 170, SARI)
        buyuk(d, "BLACK TO MOVE" if ters else "WHITE TO MOVE", 360, 90)
        if alt: buyuk(d, alt, 1615, 180, SARI if alt.isdigit() else "white")
        if bilgi:  # "BISHOP a2 -> e6"
            sol, sag = bilgi; boy = 150
            while True:
                f = font(YAZI, boy); w1, w2 = f.getlength(sol), f.getlength(sag)
                if w1 + w2 + 170 <= 1040: break
                boy -= 8
            x = (1080 - w1 - w2 - 170) / 2
            d.text((x, 1615), sol, font=f, anchor="lm", fill="white", stroke_width=8, stroke_fill="black")
            o = x + w1 + 35
            d.polygon([(o,1600), (o+55,1600), (o+55,1575), (o+105,1615), (o+55,1655), (o+55,1630), (o,1630)], fill=SARI)
            d.text((o + 135, 1615), sag, font=f, anchor="lm", fill=SARI, stroke_width=8, stroke_fill="black")
        return im

    ham = PANEL / f"{pid}.h264.mp4"
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", "1080x1920", "-r", "30", "-i", "-", "-c:v", "libx264", "-preset", "veryfast",
        "-pix_fmt", "yuv420p", str(ham)], stdin=subprocess.PIPE)
    n, olaylar = 0, [(0, "giris")]

    def yaz(im, adet=1):
        nonlocal n
        veri = im.tobytes()
        for _ in range(adet): ff.stdin.write(veri)
        n += adet

    def hamle(tahta, m, son=False):
        a, h = kare(m[:2]), kare(m[2:4]); p = tahta[a]
        tur = ("rok" if p in "Kk" and abs(h[0] - a[0]) == 2 else "terfi" if len(m) > 4 else
               "alma" if h in tahta or (p in "Pp" and a[0] != h[0]) else "hamle")
        yeni = oyna(tahta, m)
        sah = sahta(yeni, yeni[h].islower())
        adlar = {"p": "PAWN", "n": "KNIGHT", "b": "BISHOP", "r": "ROOK", "q": "QUEEN", "k": "KING"}
        ad = "CASTLE" if tur == "rok" else adlar[p.lower()]
        bilgi = (f"{ad} {m[:2]}", m[2:4] + ("=" + m[4].upper() if len(m) > 4 else "") +
                 ("#" if son and mat else "+" if sah else ""))
        kalan = {k: v for k, v in tahta.items() if k != a}
        for i in range(1, 9):
            yaz(ciz(kalan, vurgu=(a, h), kayan=(p, a, h, 1 - (1 - i / 8) ** 3), bilgi=bilgi))
        olaylar.append((n / 30, tur))
        if sah: olaylar.append((n / 30, "sah"))
        if son and mat: olaylar.append((n / 30, "mat"))
        im = ciz(yeni, vurgu=(a, h), sah=sah, bilgi=bilgi)
        if tur == "alma" or son:
            for _ in range(7): yaz(ImageChops.offset(im, random.randint(-14, 14), random.randint(-14, 14)))
        yaz(im, 33)
        return yeni, (a, h), sah

    tahta = oku(fen)
    yaz(ciz(tahta), 18)
    tahta, vurgu, sah = hamle(tahta, hamleler[0])
    ciz(tahta, vurgu=vurgu, sah=sah).save(PANEL / f"{pid}.jpg")
    for sn in range(6, 0, -1):
        temel = ciz(tahta, str(sn), vurgu, sah=sah)
        olaylar.append((n / 30, "son_tik" if sn <= 3 else "tik"))
        for i in range(30):
            im = temel.copy()
            ImageDraw.Draw(im).rectangle([44, 1490, 44 + 992 * (sn - i / 30) / 6, 1508], fill=SARI)
            yaz(im)
    for i, m in enumerate(hamleler[1:], 1):
        tahta, vurgu, sah = hamle(tahta, m, son=i == len(hamleler) - 1)
    for metin, adet in (("CHECKMATE!" if mat else "BRILLIANT!", 36), ("FOLLOW FOR MORE", 45)):
        yaz(ciz(tahta, metin, vurgu, sah=sah), adet)
    ff.stdin.close()
    if ff.wait(): raise RuntimeError("ffmpeg hatası")
    wav = PANEL / f"{pid}.wav"
    with wave.open(str(wav), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(ses_uret(olaylar, n / 30))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(ham), "-i", str(wav), "-c:v", "copy",
        "-c:a", "aac", "-movflags", "+faststart", str(PANEL / f"{pid}.mp4")], check=True)
    ham.unlink(); wav.unlink()

def panel(kayit):
    kartlar = "".join(
        f'<figure><video controls playsinline preload="none" poster="{k["id"]}.jpg" src="{k["id"]}.mp4"></video>'
        f'<figcaption>Elo {k["elo"]}, {k["tarih"]}<a download href="{k["id"]}.mp4">İndir</a></figcaption></figure>'
        for k in reversed(kayit[-SAKLA:]))
    for k in kayit[:-SAKLA]:
        for uzanti in ("mp4", "jpg"): (PANEL / f'{k["id"]}.{uzanti}').unlink(missing_ok=True)
    (PANEL / "index.html").write_text(f"""<!doctype html><html lang="tr"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Bulmaca Reels paneli</title>
<style>body{{margin:0;padding:24px;background:#26201b;color:#f0d9b5;font:16px system-ui}}
h1{{font:700 32px Georgia,serif;border-bottom:12px solid;border-image:repeating-linear-gradient(90deg,#b58863 0 12px,#f0d9b5 0 24px) 12}}
main{{display:grid;gap:20px;grid-template-columns:repeat(auto-fill,minmax(220px,1fr))}}
figure{{margin:0}}video{{width:100%;aspect-ratio:9/16;background:#000}}
figcaption{{display:flex;justify-content:space-between;padding:8px 0}}a{{color:#cdd26a;font-weight:700}}</style>
<h1>Bulmaca Reels: {len(kayit)} video</h1><main>{kartlar}</main></html>""", encoding="utf-8")

def havuz(kullanilan):
    """Veritabanından kaliteli, kullanılmamış bulmacalar seçer."""
    if not DB.exists():
        gecici = DB.with_suffix(".part")
        urllib.request.urlretrieve(URL, gecici); gecici.rename(DB)
    import zstandard
    h, say = [[], []], [0, 0]  # [diğer, 1000-2000 Elo]
    with open(DB, "rb") as f:
        akis = zstandard.ZstdDecompressor().stream_reader(f, read_across_frames=True)
        for r in csv.reader(io.TextIOWrapper(akis, encoding="utf-8")):
            if r[0] == "PuzzleId" or r[0] in kullanilan: continue
            elo = int(r[3])
            if not 800 <= elo <= 2300 or int(r[5]) < 85 or int(r[6]) < 1000 or len(r[2].split()) > 8: continue
            g = int(1000 <= elo <= 2000); say[g] += 1
            if len(h[g]) < 2000: h[g].append(r[:4] + [r[7]])
            elif (j := random.randrange(say[g])) < 2000: h[g][j] = r[:4] + [r[7]]
    for liste in h: random.shuffle(liste)
    return h

def main():
    if "--demo" in sys.argv:
        video(DEMO)
        return panel([{"id": DEMO[0], "elo": 1760, "tarih": str(date.today())}])
    kayit = json.loads(KAYIT.read_text()) if KAYIT.exists() else []
    h = json.loads(HAVUZ.read_text()) if HAVUZ.exists() else None
    while not (KOK / "DUR").exists():
        bugun = str(date.today())
        if sum(k["tarih"] == bugun for k in kayit) >= ADET:
            if "--bir-kez" in sys.argv: break
            time.sleep(600); continue
        if not h or not all(h): h = havuz({k["id"] for k in kayit})
        satir = h[random.random() < 0.85].pop()
        video(satir)
        kayit.append({"id": satir[0], "elo": int(satir[3]), "tarih": bugun})
        KAYIT.write_text(json.dumps(kayit))
        HAVUZ.write_text(json.dumps(h))
        panel(kayit)

if __name__ == "__main__":
    main()
