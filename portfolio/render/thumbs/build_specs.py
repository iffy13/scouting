"""Writes the layer spec for every finished thumbnail (backgrounds, words, graphics). Run, then: node compose.js out/<name>.json out/<name>.jpg"""
import json
import os

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")


def T(t, x, y, size, fill="#fff", stroke=12, sc="#0b0b12", font="Luckiest Guy", rot=0, ax=-50, ay=-50, shadow=10, ls=0):
    return {"type": "text", "t": t, "x": x, "y": y, "size": size, "fill": fill, "stroke": stroke, "strokeColor": sc, "font": font, "rot": rot, "ax": ax, "ay": ay, "shadow": shadow, "ls": ls}


GOLD = "linear-gradient(#fff6a8,#ffc928 55%,#ff8a00)"
WHITE = "linear-gradient(#ffffff,#dfe6ff)"
RED = "linear-gradient(#ffb0a0,#ff3b2f 55%,#c40f1a)"
GREEN = "linear-gradient(#e6ffb0,#6bff3b 55%,#16a33a)"


def pixel_heart(x, y, cell, color="#ff2b3c", dark="#5b0a12", empty=False):
    grid = ["0110110", "1111111", "1111111", "0111110", "0011100", "0001000"]
    rects = ""
    for r, row in enumerate(grid):
        for c, ch in enumerate(row):
            if ch == "1":
                rects += f"<rect x='{x + c * cell}' y='{y + r * cell}' width='{cell}' height='{cell}' fill='{'#2a0a10' if empty else color}'/>"
    outline = ""
    for r, row in enumerate(grid):
        for c, ch in enumerate(row):
            if ch == "1":
                outline += f"<rect x='{x + c * cell - 3}' y='{y + r * cell - 3}' width='{cell + 6}' height='{cell + 6}' fill='#000'/>"
    shine = "" if empty else f"<rect x='{x + cell}' y='{y + cell}' width='{cell}' height='{cell}' fill='#ffd0d6'/>"
    return outline + rects + shine


SPECS = {}

SPECS["vs"] = {"bg": "linear-gradient(100deg,#1c4dff 0%,#0b1f8f 48%,#8d0c1c 52%,#ff2a3a 100%)", "vignette": .5, "layers": [
    {"type": "rays", "x": 640, "y": 380, "opacity": .5, "c1": "rgba(255,255,255,.55)", "w": 4, "step": 12, "blend": "soft-light"},
    {"type": "glow", "x": 330, "y": 360, "r": 520, "c": "rgba(90,160,255,.9)", "opacity": .6}, {"type": "glow", "x": 950, "y": 360, "r": 520, "c": "rgba(255,90,100,.9)", "opacity": .6},
    {"type": "svg", "svg": "<svg width='1280' height='720'><polygon points='700,0 560,300 650,300 540,720 760,330 660,330 790,0' fill='#fff' opacity='.95'/><polygon points='700,0 560,300 650,300 540,720 760,330 660,330 790,0' fill='none' stroke='#ffe14d' stroke-width='6'/></svg>"},
    {"type": "img", "src": "out/vs_subject.png", "x": 0, "y": 0, "w": 1280, "sticker": True},
    T("VS", 640, 330, 250, GOLD, 16, "#14081f", shadow=12), T("WHO WINS?", 640, 640, 112, WHITE, 14, rot=-2),
    T("NOOB", 215, 75, 58, "#fff", 9, "#0a1f7a", rot=-4, shadow=6), T("PRO", 1065, 75, 58, "#fff", 9, "#7a0a18", rot=4, shadow=6)]}

SPECS["loot"] = {"bg": "radial-gradient(ellipse at 68% 45%,#ff49b8 0%,#9c1fd0 38%,#2a0a64 100%)", "vignette": .55, "layers": [
    {"type": "rays", "x": 860, "y": 330, "opacity": .55, "c1": "rgba(255,255,255,.7)", "w": 5, "step": 14, "blend": "soft-light"},
    {"type": "glow", "x": 880, "y": 330, "r": 430, "c": "rgba(120,240,255,.95)", "opacity": .8}, {"type": "glow", "x": 880, "y": 330, "r": 260, "c": "rgba(255,255,255,.95)", "opacity": .6},
    {"type": "dots", "c": "#fff", "r": 2, "size": 34, "opacity": .22, "blend": "soft-light"},
    {"type": "img", "src": "out/loot_subject.png", "x": 0, "y": 0, "w": 1280, "sticker": True},
    {"type": "svg", "svg": "<svg width='1280' height='720'><g fill='none' stroke='#000' stroke-width='30' stroke-linecap='round' stroke-linejoin='round'><path d='M640 560 C700 640 780 640 830 590'/><path d='M800 625 L835 588 L790 580'/></g><g fill='none' stroke='#ff2d2d' stroke-width='18' stroke-linecap='round' stroke-linejoin='round'><path d='M640 560 C700 640 780 640 830 590'/><path d='M800 625 L835 588 L790 580'/></g><ellipse cx='880' cy='345' rx='170' ry='255' fill='none' stroke='#000' stroke-width='22' transform='rotate(-8 880 345)'/><ellipse cx='880' cy='345' rx='170' ry='255' fill='none' stroke='#ffe14d' stroke-width='12' transform='rotate(-8 880 345)'/></svg>"},
    T("RAREST", 360, 92, 128, GOLD, 15, "#14081f", shadow=12, rot=-3), T("SWORD?!", 410, 640, 124, WHITE, 15, rot=-3),
    {"type": "box", "x": 930, "y": 40, "w": 290, "h": 72, "bg": "linear-gradient(#ffe14d,#ff9d00)", "r": 14, "rot": 5, "border": "5px solid #14081f"}, T("LEGENDARY", 1075, 77, 42, "#3a1a00", 0, "#000", rot=5, shadow=0)]}

SPECS["escape"] = {"bg": "radial-gradient(ellipse at 50% 100%,#ffb02e 0%,#ff4d12 32%,#8c0d0d 62%,#22040a 100%)", "vignette": .6, "layers": [
    {"type": "rays", "x": 640, "y": 700, "opacity": .45, "c1": "rgba(255,230,120,.8)", "w": 5, "step": 15, "blend": "soft-light"},
    {"type": "glow", "x": 640, "y": 690, "r": 640, "c": "rgba(255,150,30,.95)", "opacity": .9},
    {"type": "svg", "svg": "<svg width='1280' height='720'><path d='M0 640 L60 560 L120 640 L190 540 L250 640 L330 570 L390 640 L470 560 L540 640 L610 575 L680 640 L760 555 L830 640 L910 575 L970 640 L1050 560 L1120 640 L1190 565 L1280 640 L1280 720 L0 720Z' fill='#120309'/></svg>"},
    {"type": "dots", "c": "#ffd27a", "r": 2.5, "size": 48, "opacity": .35, "blend": "screen", "mask": "linear-gradient(to top,#000,transparent 70%)"},
    {"type": "img", "src": "out/escape_subject.png", "x": 0, "y": 0, "w": 1280, "sticker": True},
    {"type": "box", "x": 940, "y": 40, "w": 300, "h": 128, "bg": "linear-gradient(#2b0a0a,#120404)", "r": 20, "border": "8px solid #ff3b2f", "rot": 3, "shadow": "0 10px 0 rgba(0,0,0,.5),0 0 40px rgba(255,60,40,.8)"},
    T("00:09", 1090, 105, 100, "linear-gradient(#ffd0c8,#ff3b2f)", 0, "#000", rot=3, shadow=0, font="Anton"),
    T("ESCAPE!", 330, 560, 170, GOLD, 18, "#2a0505", rot=-4, shadow=14)]}

SPECS["hacker"] = {"bg": "linear-gradient(98deg,#052d17 0%,#07351b 46%,#3a1670 54%,#e08a14 100%)", "vignette": .55, "layers": [
    {"type": "dots", "c": "#3dff7a", "r": 2, "size": 18, "opacity": .38, "blend": "screen", "mask": "linear-gradient(to right,#000 0%,#000 44%,transparent 54%)"},
    {"type": "rays", "x": 960, "y": 360, "opacity": .5, "c1": "rgba(255,230,160,.8)", "w": 4, "step": 12, "blend": "soft-light"},
    {"type": "glow", "x": 320, "y": 380, "r": 520, "c": "rgba(40,255,120,.8)", "opacity": .55}, {"type": "glow", "x": 980, "y": 360, "r": 520, "c": "rgba(255,190,70,.9)", "opacity": .6},
    {"type": "svg", "svg": "<svg width='1280' height='720'><polygon points='660,0 540,300 630,300 520,720 740,330 640,330 770,0' fill='#fff' opacity='.95'/><polygon points='660,0 540,300 630,300 520,720 740,330 640,330 770,0' fill='none' stroke='#ffe14d' stroke-width='6'/></svg>"},
    {"type": "img", "src": "out/hacker_subject.png", "x": 0, "y": 0, "w": 1280, "sticker": True},
    T("PRO VS HACKER", 640, 648, 108, WHITE, 14, rot=-1.5), T("HACKER", 200, 70, 54, "linear-gradient(#e6ffe6,#3dff7a)", 9, "#032a12", rot=-4, shadow=6), T("PRO", 1080, 70, 54, GOLD, 9, "#3a1a00", rot=4, shadow=6)]}

hearts = "".join(pixel_heart(40 + i * 62, 40, 8, empty=(i > 0)) for i in range(10))
SPECS["mc_hearts"] = {"bg": "radial-gradient(ellipse at 70% 50%,#7a1212 0%,#3a0a0a 45%,#0b0307 100%)", "vignette": .6, "layers": [
    {"type": "glow", "x": 900, "y": 360, "r": 520, "c": "rgba(255,50,40,.75)", "opacity": .7},
    {"type": "dots", "c": "#ff7a5a", "r": 2, "size": 40, "opacity": .22, "blend": "screen"},
    {"type": "img", "src": "out/mc_hearts_subject.png", "x": 0, "y": 0, "w": 1280, "sticker": True},
    {"type": "svg", "svg": f"<svg width='1280' height='720'>{hearts}</svg>"},
    T("1 HEART", 330, 560, 170, RED, 16, "#12040a", rot=-3, shadow=12), T("LEFT", 330, 665, 120, WHITE, 14, "#12040a", rot=-3),
    T("SURVIVE?", 900, 90, 80, GOLD, 10, "#2a0505", rot=3, shadow=8)]}

SPECS["mc_armor"] = {"bg": "radial-gradient(ellipse at 55% 45%,#6a3dff 0%,#2c1a99 40%,#0c0630 100%)", "vignette": .55, "layers": [
    {"type": "rays", "x": 640, "y": 340, "opacity": .55, "c1": "rgba(190,240,255,.85)", "w": 5, "step": 13, "blend": "soft-light"},
    {"type": "glow", "x": 640, "y": 350, "r": 480, "c": "rgba(140,255,255,.9)", "opacity": .7}, {"type": "glow", "x": 640, "y": 330, "r": 250, "c": "rgba(255,255,255,.9)", "opacity": .55},
    {"type": "dots", "c": "#cfeaff", "r": 2, "size": 36, "opacity": .3, "blend": "soft-light"},
    {"type": "img", "src": "out/mc_armor_subject.png", "x": 0, "y": 0, "w": 1280, "sticker": True},
    T("MAX", 235, 175, 170, GOLD, 18, "#150a40", rot=-5, shadow=14), T("ARMOR", 262, 335, 170, WHITE, 18, "#150a40", rot=-5, shadow=14),
    {"type": "box", "x": 880, "y": 560, "w": 330, "h": 80, "bg": "linear-gradient(#a6ffe8,#2bd9ff)", "r": 16, "rot": -3, "border": "5px solid #0b0b12"}, T("ENCHANTED", 1045, 602, 46, "#04202a", 0, "#000", rot=-3, shadow=0)]}

if __name__ == "__main__":
    for k, v in SPECS.items():
        json.dump(v, open(os.path.join(OUT, f"{k}.json"), "w"))
        print("spec", k)
