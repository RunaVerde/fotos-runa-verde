import subprocess, math, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
sys.path.insert(0, __import__("os").path.dirname(__file__))
from PIL import ImageChops
from cena_floresta import Floresta

SQUARE = len(sys.argv) > 1 and sys.argv[1] == "sq"
PREVIEW = len(sys.argv) > 2
W, H, FPS = (1080, 1080, 30) if SQUARE else (1080, 1920, 30)
DUR = 24.0; NF = int(DUR * FPS)
D = "/home/claude/incensario/"
CINZ = "/usr/share/fonts/truetype/google-fonts/Cinzel-Variable.ttf"
LORA = "/usr/share/fonts/truetype/google-fonts/Lora-Variable.ttf"
LORAI = "/usr/share/fonts/truetype/google-fonts/Lora-Italic-Variable.ttf"
import os
if not os.path.exists(CINZ): CINZ = LORA
GOLD = (250, 228, 150); PALE = (228, 255, 230); GL = (90, 255, 140)
S = 0.68 if SQUARE else 1.0
def Y(v, q): return q if SQUARE else v

def F(size, bold=True, italic=False, title=False):
    path = CINZ if title else (LORAI if italic else LORA)
    f = ImageFont.truetype(path, int(size))
    try: f.set_variation_by_axes([700 if bold else 400])
    except Exception: pass
    return f
def ease(x):
    x = max(0.0, min(1.0, x)); return x * x * (3 - 2 * x)
def win(t, a, b, fi=0.6, fo=0.6):
    return ease((t - a) / fi) * (1 - ease((t - (b - fo)) / fo))

GY = Y(1380, 790)
cena = Floresta(W, H, GY)
BASE = int(cena.stone_y + Y(28, 24))
OBJ = {k: Image.open(D + f"obj{k}.png").convert("RGBA") for k in range(1, 5)}
import json
TIPS = {int(k): v for k, v in json.load(open(D + "tips.json")).items()}

def place(c, im, cx, base_y, maxh, maxw, alpha=1.0, glow=0.6, lift=0.0, crop=None):
    if crop:
        x0, y0, x1, y1 = crop; im = im.crop((int(x0 * im.width), int(y0 * im.height), int(x1 * im.width), int(y1 * im.height)))
    sc = min(maxw / im.width, maxh / im.height)
    o = im.resize((max(1, int(im.width * sc)), max(1, int(im.height * sc))), Image.LANCZOS)
    a = o.split()[3]
    if alpha < 1: a = a.point(lambda v: int(v * alpha)); o.putalpha(a)
    x = int(cx - o.width / 2); y = int(base_y - o.height - lift)
    if not crop:
        P = 50; sw, shh = int(o.width * 1.1), int(o.width * 0.2)
        sh = Image.new("L", (sw + 2 * P, shh + 2 * P), 0)
        ImageDraw.Draw(sh).ellipse((P, P, P + sw, P + shh), fill=int(170 * alpha / (1 + lift / 60)))
        sh = sh.filter(ImageFilter.GaussianBlur(22)); c.paste((0, 10, 5), (int(cx - sh.width / 2), int(base_y - sh.height * 0.5)), sh)
    pad = 120; ga = Image.new("L", (o.width + pad * 2, o.height + pad * 2), 0); ga.paste(a, (pad, pad))
    ga = ga.filter(ImageFilter.GaussianBlur(55)).point(lambda v: int(min(255, v * 1.4) * glow * alpha))
    c.paste(GL, (x - pad, y - pad), ga)
    # leve tom verde no produto (luz da floresta)
    rgb = np.asarray(o.convert("RGB"), np.float32) * np.array([0.92, 1.0, 0.93]); o2 = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8)).convert("RGBA"); o2.putalpha(o.split()[3])
    c.paste(o2, (x, y), o2)
    return x, y, o.width, o.height


def smoke(c, geo, tip, t, alpha):
    """brasa na ponta do incenso + fumaça subindo"""
    if alpha <= 0.02: return
    x, y, w, h = geo; tx = x + tip[0] * w; ty = y + tip[1] * h; sw = max(6, tip[2] * w)
    LW, LH = 520, 900; ox, oy = int(tx - LW / 2), int(ty - LH + 40)
    m = Image.new("L", (LW, LH), 0); d = ImageDraw.Draw(m)
    for j in range(90):
        age = (t * 0.28 + j / 90) % 1.0
        yy = LH - 40 - age * (LH - 100)
        sway = math.sin(age * 6.0 - t * 1.1) * 75 * age ** 0.8 + math.sin(age * 13 + t * 1.7 + 1.7) * 28 * age
        xx = LW / 2 + sway
        r = sw * 0.35 + age * 30
        al = int(130 * (1 - age) ** 1.0 * min(1, age * 14))
        d.ellipse((xx - r, yy - r * 1.6, xx + r, yy + r * 1.6), fill=al)
    m = m.filter(ImageFilter.GaussianBlur(7)).point(lambda v: int(min(255, v * 1.5) * alpha))
    c.paste((230, 238, 235), (ox, oy), m)
    # brasa: brilho laranja + ponta incandescente
    pul = 0.85 + 0.15 * math.sin(t * 7) + 0.05 * math.sin(t * 17)
    R = int(sw * 4); g = Image.new("L", (R * 4, R * 4), 0); ImageDraw.Draw(g).ellipse((R * 1.2, R * 1.2, R * 2.8, R * 2.8), fill=255)
    g = g.filter(ImageFilter.GaussianBlur(R * 0.5)).point(lambda v: int(v * 0.75 * alpha * pul))
    c.paste((255, 110, 30), (int(tx - R * 2), int(ty - R * 2)), g)
    e = Image.new("L", (R * 4, R * 4), 0); de = ImageDraw.Draw(e)
    de.ellipse((R * 2 - sw * 0.55, R * 2 - sw * 0.45, R * 2 + sw * 0.55, R * 2 + sw * 0.75), fill=int(255 * alpha))
    c.paste((210, 60, 20), (int(tx - R * 2), int(ty - R * 2)), e.filter(ImageFilter.GaussianBlur(1.2)))
    k = Image.new("L", (R * 4, R * 4), 0); ImageDraw.Draw(k).ellipse((R * 2 - sw * 0.3, R * 2 - sw * 0.2, R * 2 + sw * 0.3, R * 2 + sw * 0.4), fill=int(255 * alpha * pul))
    c.paste((255, 235, 150), (int(tx - R * 2), int(ty - R * 2)), k.filter(ImageFilter.GaussianBlur(2)))

def text(c, lines, y, alpha, col=PALE, gcol=(60, 230, 120), sp=1.22, track=0):
    if alpha <= 0.01: return
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(lay); cy = y
    for txt, f in lines:
        if track:
            ws = [d.textlength(ch, font=f) + track for ch in txt]; x = (W - (sum(ws) - track)) / 2
            for ch, w_ in zip(txt, ws): d.text((x, cy), ch, font=f, fill=col + (255,)); x += w_
        else:
            tw = d.textlength(txt, font=f); d.text(((W - tw) / 2, cy), txt, font=f, fill=col + (255,))
        cy += f.size * sp
    a = lay.split()[3]
    sh = Image.new("RGBA", (W, H), (0, 15, 5, 0)); sh.putalpha(a.filter(ImageFilter.GaussianBlur(6)).point(lambda v: int(min(255, v * 1.5) * 0.85 * alpha)))
    c.paste(sh, (0, 3), sh)
    g = Image.new("RGBA", (W, H), gcol + (0,)); g.putalpha(a.filter(ImageFilter.GaussianBlur(16)).point(lambda v: int(min(255, v * 1.3) * 0.8 * alpha)))
    c.paste(g, (0, 0), g)
    lay.putalpha(a.point(lambda v: int(v * alpha))); c.paste(lay, (0, 0), lay)

MAXH = Y(1150, 640); MAXW = Y(820, 520)
RING = (W / 2, Y(820, 430))
# detalhes: (título, legenda, obj, recorte, alturaMax)
CAPS = [("Pintado à Mão", "cada bolinha feita com carinho", 2, None, Y(640, 380)),
        ("Bordas Onduladas", "como o chapéu de um cogumelo", 3, None, Y(900, 520)),
        ("Incenso de Vareta", "encaixe firme no centro da peça", 4, None, MAXH * 0.95)]

out_name = D + ("vq.mp4" if SQUARE else "v.mp4")
frames = range(NF) if not PREVIEW else [int(x * FPS) for x in (1.5, 4.0, 8.0, 11.5, 14.5, 17.5, 21.5)]
if not PREVIEW:
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p", out_name], stdin=subprocess.PIPE)
prev = []
for n in frames:
    t = n / FPS
    ra = 0.5 + 0.5 * win(t, 0, 10.2, 0.8, 0.8) + 0.5 * win(t, 18.8, 30, 0.9, 0.1)
    ra = min(ra, 1.0) * (0.45 if 10.2 <= t < 18.8 else 1.0)
    c = cena.frame(t, ring_a=ra, ring_c=RING, ring_scale=Y(1.0, 0.72) * (1 + 0.03 * math.sin(t * 0.8)))
    for hit in (3.0, 10.0, 19.0):
        if hit - 0.05 < t < hit + 0.9:
            fl = Image.new("RGBA", (W, H), (120, 255, 150, int(110 * math.exp(-(t - hit) * 3.5)))); c.alpha_composite(fl)

    # GANCHO 0–3
    text(c, [("Da floresta", F(74 * S + 8, False, True)), ("encantada…", F(74 * S + 8, False, True))], Y(220, 50), win(t, 0.3, 3.1, 0.7, 0.5))
    text(c, [("COGUMELO", F(104 * S + 10, title=True)), ("MÍSTICO", F(110 * S + 10, title=True))], Y(1500, 800), win(t, 1.2, 3.15, 0.6, 0.45), col=GOLD, gcol=(80, 220, 110), track=6)

    # HERÓI 3–10.2
    if 2.9 <= t < 10.4:
        lt = t - 2.9; a = win(t, 2.9, 10.4, 0.7, 0.6)
        lift = 90 * (1 - ease(lt / 2.2)) + 8 * math.sin(lt * 1.4) * ease(lt / 2.2)
        g_ = place(c, OBJ[1], W / 2, BASE, MAXH * (0.95 + 0.05 * ease(lt / 7)), MAXW, alpha=a, glow=0.55 + 0.2 * math.sin(lt * 2), lift=lift)
        smoke(c, g_, TIPS[1], t, a * ease((lt - 1.5) / 1.0))
        text(c, [("Incensário", F(92 * S + 8, title=True))], Y(150, 30), win(t, 3.4, 10.2, 0.6, 0.5), col=GOLD)
        text(c, [("CERÂMICA FRIA", F(62 * S + 8, title=True))], Y(1650, 975), win(t, 5.0, 10.2, 0.5, 0.5), col=PALE, track=14)

    # DETALHES 10–19
    if 9.9 <= t < 19.2:
        st = t - 10.0; SH = 3.0; i = min(2, int(max(0, st) // SH)); lt = max(0, st - i * SH)
        a = win(t, 9.9, 19.2, 0.4, 0.5)
        fade = ease(lt / 0.45) * (1 - ease((lt - (SH - 0.4)) / 0.4)) if i < 2 else ease(lt / 0.45)
        tt, cap, k, crop, mh = CAPS[i]
        dx = (-1 if i % 2 == 0 else 1) * 30 * (lt / SH - 0.5)
        zoom = 1.0 + 0.07 * lt / SH
        if crop:
            cy_ = Y(1000, 600) + (mh * zoom) / 2
            g_ = place(c, OBJ[k], W / 2 + dx, cy_, mh * zoom, W * 0.9 * zoom, alpha=a * fade, glow=0.5, crop=crop)
        else:
            g_ = place(c, OBJ[k], W / 2 + dx, BASE, mh * zoom, MAXW * zoom, alpha=a * fade, glow=0.5)
        if k in TIPS: smoke(c, g_, TIPS[k], t, a * fade)
        text(c, [(tt, F(76 * S + 8, title=True))], Y(170, 35), a * fade, col=GOLD)
        text(c, [(cap, F(52 * S + 6, False, True))], Y(1660, 975), a * fade)

    # CTA 19–24
    if t >= 18.9:
        lt = t - 18.9; a = ease(lt / 0.8)
        g_ = place(c, OBJ[1], W / 2, BASE, MAXH * 0.9, MAXW, alpha=a, glow=0.75, lift=6 * math.sin(lt * 1.4) + 6)
        smoke(c, g_, TIPS[1], t, a)
        text(c, [("INCENSÁRIO", F(66 * S + 8, title=True)), ("COGUMELO MÍSTICO", F(78 * S + 8, title=True))], Y(120, 25), a, col=GOLD, track=4)
        text(c, [("Pintado à mão • para seu altar", F(54 * S + 6, False, True))], Y(1600, 930), ease((lt - 0.7) / 0.8))
        text(c, [("Runa Verde", F(52 * S + 6, False))], Y(1720, 1000), ease((lt - 1.3) / 0.8), col=(200, 240, 205))

    cena.overlay(c, t)
    out = np.asarray(c.convert("RGB"), np.float32) * cena.vig
    if t > DUR - 0.8: out *= max(0, (DUR - t) / 0.8)
    if t < 0.4: out *= t / 0.4
    fr = np.clip(out, 0, 255).astype(np.uint8)
    if PREVIEW: prev.append(Image.fromarray(fr).resize((W // 3, H // 3)))
    else: p.stdin.write(fr.tobytes())
if PREVIEW:
    sheet = Image.new("RGB", (W // 3 * 4, H // 3 * 2), "gray")
    for k, im in enumerate(prev): sheet.paste(im, ((k % 4) * (W // 3), (k // 4) * (H // 3)))
    sheet.save(D + ("prev_sq.jpg" if SQUARE else "prev_v.jpg")); print("preview ok")
else:
    p.stdin.close(); p.wait()
    name = "incensario-cogumelo-video" + ("-quadrado" if SQUARE else "")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", out_name, "-i", D + "trilha-incensario.wav", "-map", "0:v", "-map", "1:a",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-t", str(DUR), "-movflags", "+faststart", D + name + ".mp4"], check=True)
    print("ok", name)
