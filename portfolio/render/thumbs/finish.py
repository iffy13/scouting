"""Film-style finishing for the Blender renders: depth haze, light shafts, bloom, colour grade, grain.
Usage: finish.py <name> [sunx suny]   (reads out/<name>_scene.png + out/<name>_depth.png, writes out/<name>_final.png)"""
import sys, os, numpy as np
from PIL import Image, ImageFilter
HERE = os.path.dirname(os.path.abspath(__file__))

def lin(a): return np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)
def srgb(a):
    a = np.clip(a, 0, 1); return np.where(a <= 0.0031308, a * 12.92, 1.055 * a ** (1 / 2.4) - 0.055)

def _box(a, r, axis):
    r = int(max(1, r)); n = a.shape[axis]
    pad = [(0, 0)] * a.ndim; pad[axis] = (r + 1, r)
    c = np.cumsum(np.pad(a, pad, mode="edge"), axis=axis, dtype=np.float64)
    hi = np.take(c, np.arange(2 * r + 1, 2 * r + 1 + n), axis=axis)
    lo = np.take(c, np.arange(0, n), axis=axis)
    return ((hi - lo) / (2 * r + 1)).astype(np.float32)

def blur(a, sigma):
    r = max(1, int(sigma * 0.8))
    for _ in range(3):
        a = _box(_box(a, r, 0), r, 1)
    return a

def finish(name, sun=None, expo=0.82, haze=(1.0, 0.62, 0.34), haze_k=1.0, rays=0.2, bloom=0.3, grade="warm", seed=3, out=None):
    img = np.asarray(Image.open(f"{HERE}/out/{name}_scene.png").convert("RGB"), dtype=np.float32) / 255
    d = np.asarray(Image.open(f"{HERE}/out/{name}_depth.png"), dtype=np.float32) / 65535
    if d.ndim == 3: d = d[..., 0]
    H, W = d.shape
    c = lin(img)
    if sun is None:
        L0 = c.mean(-1) * (d > 0.97); ys, xs = np.nonzero(L0 >= np.percentile(L0[d > 0.97], 99.7)); sun = (xs.mean() / W, ys.mean() / H)
        print("sun at", sun)
    # depth haze (sky = far, left alone)
    sky = d > 0.985
    t = 1 - np.exp(-haze_k * d ** 1.2)
    t[sky] = 0
    hz = np.array(haze, np.float32)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    sx, sy = sun[0] * W, sun[1] * H
    near_sun = np.exp(-(((xx - sx) / (W * 0.55)) ** 2 + ((yy - sy) / (H * 0.8)) ** 2))[..., None]
    c = c * (1 - t[..., None]) + hz * (0.35 + 0.9 * near_sun) * t[..., None]
    # light shafts: radial blur of bright sky/sun, occluded by geometry
    lum = c.mean(-1)
    m = np.clip((lum - 0.55) * 2.2, 0, 1) * (sky | (d > 0.9)).astype(np.float32)
    acc = np.zeros_like(c); n = 28
    for i in range(n):
        s = 1 - i / n * 0.55
        mx = Image.fromarray((m * 255).astype(np.uint8)).transform((W, H), Image.AFFINE, (s, 0, sx * (1 - s), 0, s, sy * (1 - s)), Image.BILINEAR)
        acc += np.asarray(mx, np.float32)[..., None] / 255 * (0.93 ** i)
    acc = acc / n * 2.2
    c = c + acc * np.array([1.0, 0.7, 0.4], np.float32) * rays
    # bloom
    hi = np.clip(c - 1.1, 0, None)
    b = blur(hi, 18) * 0.7 + blur(hi, 6) * 0.5 + blur(hi, 40) * 0.6
    c = c + b * bloom
    # grade
    c = c * expo
    l = c.mean(-1, keepdims=True)
    sh = np.clip(1 - l * 2.2, 0, 1); hi_ = np.clip(l * 1.4 - 0.2, 0, 1)
    if grade == "warm":
        c = c + sh * np.array([-0.02, 0.0, 0.03], np.float32) + hi_ * np.array([0.05, 0.015, -0.04], np.float32)
    elif grade == "cold":
        c = c + sh * np.array([-0.03, 0.01, 0.05], np.float32) + hi_ * np.array([0.0, 0.02, 0.0], np.float32)
    elif grade == "hell":
        c = c + sh * np.array([0.02, -0.01, 0.02], np.float32) + hi_ * np.array([0.08, 0.02, -0.05], np.float32)
    c = np.clip(c, 0, None)
    g = srgb(c)
    g = np.clip(g, 0, 1)
    g = g * g * (3 - 2 * g) * 0.7 + g * 0.3          # soft S-curve
    gl = g.mean(-1, keepdims=True); g = gl + (g - gl) * float(os.environ.get("SAT", "1.18"))  # saturation
    v = 1 - 0.4 * (((xx / W - 0.5) * 1.6) ** 2 + ((yy / H - 0.5) * 1.5) ** 2)
    g = g * np.clip(v, 0.2, 1)[..., None]
    rng = np.random.default_rng(seed)
    g = g + rng.normal(0, 0.016, (H, W, 1)).astype(np.float32)
    out = out or f"{HERE}/out/{name}_final.png"
    Image.fromarray((np.clip(g, 0, 1) * 255).astype(np.uint8)).save(out)
    return out

if __name__ == "__main__":
    n = sys.argv[1]; sun = (float(sys.argv[2]), float(sys.argv[3])) if len(sys.argv) > 3 else None
    kw = {}
    if os.environ.get("HAZE"): kw["haze"] = tuple(float(v) for v in os.environ["HAZE"].split(","))
    if os.environ.get("GRADE"): kw["grade"] = os.environ["GRADE"]
    for k, t in (("HK", "haze_k"), ("RAYS", "rays"), ("BLOOM", "bloom"), ("EXPO", "expo")):
        if os.environ.get(k): kw[t] = float(os.environ[k])
    print(finish(n, sun, **kw))
