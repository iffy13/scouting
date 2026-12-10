"""Layer specs for the cinematic Roblox / Minecraft set (each piece has its own look: no shared template)."""
import json, os
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")

def T(t, x, y, size, fill="#fff", font="Anton", ls=0, rot=0, ax=-50, ay=-50, stroke=0, sc="#000", shadow="drop-shadow(0 6px 18px rgba(0,0,0,.55))", skew=0):
    return {"type": "text", "t": t, "x": x, "y": y, "size": size, "fill": fill, "font": font, "ls": ls, "rot": rot, "ax": ax, "ay": ay, "stroke": stroke, "strokeColor": sc, "filter": shadow, "skew": skew, "shadow": 0}

SPECS = {}
SPECS["m_days"] = {"bg": "#000", "vignette": .15, "layers": [
    {"type": "img", "src": "out/m_days_final.png", "x": 0, "y": 0, "w": 1280},
    {"type": "glow", "x": 300, "y": 220, "r": 560, "c": "rgba(40,12,0,.6)", "opacity": .85, "blend": "multiply"},
    T("100", 70, 40, 300, "linear-gradient(#fff3d6,#ffd48a 55%,#f08a2c)", "Anton", ls=2, ax=0, ay=0, shadow="drop-shadow(0 4px 0 rgba(60,20,0,.8)) drop-shadow(0 14px 26px rgba(0,0,0,.55))"),
    T("DAYS", 78, 285, 168, "linear-gradient(#ffffff,#ffe9c2)", "Anton", ls=26, ax=0, ay=0, shadow="drop-shadow(0 4px 0 rgba(60,20,0,.8)) drop-shadow(0 12px 24px rgba(0,0,0,.55))"),
    T("IN HARDCORE MINECRAFT", 82, 470, 38, "#ffd9a0", "Oswald", ls=11, ax=0, ay=0, shadow="drop-shadow(0 3px 8px rgba(0,0,0,.7))"),
]}

SPECS["m_nether"] = {"bg": "#000", "layers": [
    {"type": "img", "src": "out/m_nether_final.png", "x": 0, "y": 0, "w": 1280},
    {"type": "glow", "x": 640, "y": 40, "r": 640, "c": "rgba(10,0,0,.65)", "opacity": .9, "blend": "multiply"},
    T("SURVIVING", 640, 54, 44, "#ffb98a", "Cinzel", ls=30, shadow="drop-shadow(0 3px 8px rgba(0,0,0,.8))"),
    T("THE NETHER", 640, 138, 136, "linear-gradient(#fff2c4,#ffb23a 45%,#ff4a12 80%,#8a1204)", "Cinzel", ls=4, shadow="drop-shadow(0 4px 0 rgba(40,4,0,.9)) drop-shadow(0 0 30px rgba(255,90,10,.55)) drop-shadow(0 14px 26px rgba(0,0,0,.7))"),
]}

SPECS["r_arena"] = {"bg": "#000", "layers": [
    {"type": "img", "src": "out/r_arena_final.png", "x": 0, "y": 0, "w": 1280},
    {"type": "glow", "x": 250, "y": 150, "r": 520, "c": "rgba(8,16,30,.55)", "opacity": .85, "blend": "multiply"},
    T("IMPOSSIBLE", 60, 46, 112, "linear-gradient(#ffe2b8,#ff9a3c)", "Teko", ls=10, ax=0, ay=0, shadow="drop-shadow(0 3px 0 rgba(40,10,0,.85)) drop-shadow(0 8px 18px rgba(0,0,0,.6))"),
    T("BOSS FIGHT", 56, 138, 190, "linear-gradient(#ffffff,#d9e6f5)", "Teko", ls=6, ax=0, ay=0, shadow="drop-shadow(0 4px 0 rgba(10,20,40,.85)) drop-shadow(0 12px 24px rgba(0,0,0,.65))"),
]}

SPECS["r_horror"] = {"bg": "#000", "layers": [
    {"type": "img", "src": "out/r_horror_final.png", "x": 0, "y": 0, "w": 1280},
    {"type": "glow", "x": 840, "y": 690, "r": 620, "c": "rgba(0,6,10,.7)", "opacity": .9, "blend": "multiply"},
    T("IT'S WATCHING", 846, 636, 124, "rgba(255,40,40,.75)", "Bebas Neue", ls=14, shadow="none"),
    T("IT'S WATCHING", 840, 632, 124, "linear-gradient(#ffffff,#b9c9cf)", "Bebas Neue", ls=14, shadow="drop-shadow(0 6px 18px rgba(0,0,0,.8))"),
    T("DON'T TURN OFF THE FLASHLIGHT", 842, 560, 33, "#9fc3cc", "Oswald", ls=7, shadow="drop-shadow(0 2px 6px rgba(0,0,0,.9))"),
]}

SPECS["r_alley"] = {"bg": "#000", "layers": [
    {"type": "img", "src": "out/r_alley_final.png", "x": 0, "y": 0, "w": 1280},
    T("HACKER", 648, 118, 190, "rgba(255,30,140,.9)", "Rajdhani", ls=18, shadow="none", skew=-8),
    T("HACKER", 632, 112, 190, "rgba(30,230,255,.9)", "Rajdhani", ls=18, shadow="none", skew=-8),
    T("HACKER", 640, 115, 190, "linear-gradient(#ffffff,#e4ecff)", "Rajdhani", ls=18, shadow="drop-shadow(0 0 22px rgba(120,60,255,.7))", skew=-8),
    T("IN MY SERVER", 640, 225, 54, "#d8f6ff", "Rajdhani", ls=34, shadow="drop-shadow(0 0 12px rgba(30,230,255,.8))", skew=-8),
]}

if __name__ == "__main__":
    for k, v in SPECS.items():
        json.dump(v, open(os.path.join(OUT, k + ".json"), "w"))
    print("specs", list(SPECS))
