#!/usr/bin/env python3
"""Generate 12 crisp 360x360 pure-black + pure-white Grok-style animated robot eye GIFs
for Waveshare ESP32-S3-Touch-LCD-1.85C (xiaozhi-esp32 assets.bin)."""
import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter

SIZE = 360
SS = 2  # 2x supersampling (720x720 -> 360x360) for razor-sharp edges
W = SIZE * SS


def _draw_capsule(draw: ImageDraw.ImageDraw, cx: float, cy: float, w: float, h: float, r: float, fill=255):
    x0, y0 = cx - w / 2.0, cy - h / 2.0
    x1, y1 = cx + w / 2.0, cy + h / 2.0
    rad = min(r, w / 2.0, h / 2.0)
    if h < 4:
        draw.rounded_rectangle([x0, cy - 2, x1, cy + 2], radius=2, fill=fill)
    else:
        draw.rounded_rectangle([x0, y0, x1, y1], radius=rad, fill=fill)


def _draw_heart(draw: ImageDraw.ImageDraw, cx: float, cy: float, scale: float, fill=255):
    pts = []
    for i in range(60):
        t = 2.0 * math.pi * i / 60.0
        x = 16.0 * (math.sin(t) ** 3)
        y = -(13.0 * math.cos(t) - 5.0 * math.cos(2 * t) - 2.0 * math.cos(3 * t) - math.cos(4 * t))
        pts.append((cx + x * scale, cy + y * scale))
    draw.polygon(pts, fill=fill)


def _finish_mask(mask: Image.Image, glow=True) -> Image.Image:
    img_l = mask.resize((SIZE, SIZE), Image.Resampling.LANCZOS)
    if glow:
        halo = img_l.filter(ImageFilter.GaussianBlur(radius=6))
        base = Image.new('L', (SIZE, SIZE), 0)
        bp, cp, hp = base.load(), img_l.load(), halo.load()
        for y in range(SIZE):
            for x in range(SIZE):
                v = max(cp[x, y], int(hp[x, y] * 0.24))
                bp[x, y] = 255 if v > 255 else v
        img_l = base
    return Image.merge('RGB', (img_l, img_l, img_l))


def _render_frame(
    lx_off=0.0, ly_off=0.0, lw=78.0, lh=108.0, lr=38.0,
    rx_off=0.0, ry_off=0.0, rw=78.0, rh=108.0, rr=38.0,
    happy_arc=0.0, sleepy_lid=0.0,
    angry_brow=0.0, sad_brow=0.0,
    wink_right=False, hearts=0.0, cool_scan=None, tear_y=None,
    glow=True,
) -> Image.Image:
    mask = Image.new('L', (W, W), 0)
    d = ImageDraw.Draw(mask)

    base_y = W * 0.50
    sep = W * 0.195
    lcx = W / 2.0 - sep + lx_off * SS
    rcx = W / 2.0 + sep + rx_off * SS
    lcy = base_y + ly_off * SS
    rcy = base_y + ry_off * SS

    if hearts > 0.01:
        _draw_heart(d, lcx, lcy, hearts * SS * 2.55, fill=255)
        _draw_heart(d, rcx, rcy, hearts * SS * 2.55, fill=255)
        return _finish_mask(mask, glow=glow)

    _draw_capsule(d, lcx, lcy, lw * SS, lh * SS, lr * SS, fill=255)
    if wink_right:
        # Crisp curved playful wink arc on right eye
        _draw_capsule(d, rcx, rcy, rw * 1.12 * SS, rh * 0.72 * SS, rw * 0.5 * SS, fill=255)
        cut_r = (rw * 0.75) * SS
        d.ellipse([rcx - cut_r, rcy + 26 * SS - cut_r, rcx + cut_r, rcy + 26 * SS + cut_r], fill=0)
    else:
        _draw_capsule(d, rcx, rcy, rw * SS, rh * SS, rr * SS, fill=255)

    # Happy crescent cutout from bottom
    if happy_arc > 0.01:
        cut_r = (lw * 0.72) * SS
        offset_y = (lh * (0.62 - 0.36 * happy_arc)) * SS
        for cx, cy in ((lcx, lcy), (rcx, rcy)):
            d.ellipse([cx - cut_r, cy + offset_y - cut_r, cx + cut_r, cy + offset_y + cut_r], fill=0)

    # Sleepy top eyelid cutout
    if sleepy_lid > 0.01:
        lid_y = base_y - (lh * 0.55) * SS + (lh * 0.85 * sleepy_lid) * SS
        d.rectangle([0, 0, W, lid_y], fill=0)

    # Angry inward-slanted V eyebrows (\  /)
    if angry_brow > 0.01:
        drop = angry_brow * 54 * SS
        # Left eye angled cut (higher outside, lower inside)
        d.polygon([(lcx - 95 * SS, lcy - 100 * SS), (lcx + 95 * SS, lcy - 100 * SS),
                   (lcx + 95 * SS, lcy - 52 * SS + drop), (lcx - 95 * SS, lcy - 52 * SS - 12 * SS)], fill=0)
        # Right eye angled cut (lower inside, higher outside)
        d.polygon([(rcx - 95 * SS, rcy - 100 * SS), (rcx + 95 * SS, rcy - 100 * SS),
                   (rcx + 95 * SS, rcy - 52 * SS - 12 * SS), (rcx - 95 * SS, rcy - 52 * SS + drop)], fill=0)

    # Sad outward-slanted droopy eyebrows (/  \)
    if sad_brow > 0.01:
        drop = sad_brow * 52 * SS
        d.polygon([(lcx - 95 * SS, lcy - 100 * SS), (lcx + 95 * SS, lcy - 100 * SS),
                   (lcx + 95 * SS, lcy - 52 * SS - 10 * SS), (lcx - 95 * SS, lcy - 52 * SS + drop)], fill=0)
        d.polygon([(rcx - 95 * SS, rcy - 100 * SS), (rcx + 95 * SS, rcy - 100 * SS),
                   (rcx + 95 * SS, rcy - 52 * SS + drop), (rcx - 95 * SS, rcy - 52 * SS - 10 * SS)], fill=0)

    # Little tear drop under right eye for sad/crying
    if tear_y is not None:
        tx, ty = rcx + 22 * SS, rcy + tear_y * SS
        d.ellipse([tx - 7 * SS, ty - 10 * SS, tx + 7 * SS, ty + 10 * SS], fill=255)

    # Cool sunglasses diagonal sheen cut
    if cool_scan is not None:
        sx = cool_scan * SS
        d.polygon([(sx - 28 * SS, 0), (sx, 0), (sx - 110 * SS, W), (sx - 138 * SS, W)], fill=0)

    return _finish_mask(mask, glow=glow)


def _save_gif(frames: list, durations: list, out_path: Path):
    pal_frames = [f.convert('P', palette=Image.Palette.ADAPTIVE, colors=16) for f in frames]
    pal_frames[0].save(
        str(out_path),
        save_all=True,
        append_images=pal_frames[1:],
        duration=durations,
        loop=0,
        optimize=True,
    )


def generate_grok_eyes_pack(out_dir: Path) -> dict:
    """Generate 12 distinct 360x360 pure-black + white Grok-style animated eye GIFs + preview PNG."""
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. Idle (neutral / relaxed): calm gaze + natural blink + gentle glance
    idle_f = [
        _render_frame(),
        _render_frame(lh=52, rh=52),
        _render_frame(lh=10, rh=10),
        _render_frame(lh=62, rh=62),
        _render_frame(),
        _render_frame(lx_off=14, rx_off=14, ly_off=-4, ry_off=-4),
        _render_frame(),
        _render_frame(lh=10, rh=10),
    ]
    _save_gif(idle_f, [1500, 45, 55, 45, 1100, 900, 850, 55], out_dir / 'eyes_idle.gif')
    idle_f[0].save(str(out_dir / 'grok_eyes_preview.png'), format='PNG')

    # 2. Speak (happy / confident): lively speaking rhythm + warm slight smile curve
    speak_seq = [
        (0, -3, 82, 102, 0.25, 170),
        (0, -8, 86, 94, 0.42, 180),
        (0, -2, 80, 106, 0.18, 170),
        (5, -7, 84, 96, 0.36, 180),
        (-5, -5, 82, 100, 0.30, 180),
        (0, 0, 82, 18, 0.0, 55),
    ]
    _save_gif(
        [_render_frame(lx_off=ox, ly_off=oy, lw=w, lh=h, rx_off=ox, ry_off=oy, rw=w, rh=h, happy_arc=arc)
         for ox, oy, w, h, arc, _ in speak_seq],
        [d for *_, d in speak_seq],
        out_dir / 'eyes_speak.gif',
    )

    # 3. Think (thinking): asymmetric curious gaze up-left & up-right
    tseq = [
        (-16, -16, 72, 92, -16, -12, 84, 114, 520),
        (16, -14, 84, 114, 16, -18, 72, 92, 520),
        (0, -6, 78, 14, 0, -6, 78, 14, 55),
    ]
    _save_gif(
        [_render_frame(lx_off=lx, ly_off=ly, lw=lw, lh=lh, rx_off=rx, ry_off=ry, rw=rw, rh=rh)
         for lx, ly, lw, lh, rx, ry, rw, rh, _ in tseq],
        [d for *_, d in tseq],
        out_dir / 'eyes_think.gif',
    )

    # 4. Laugh (laughing / funny / silly): bouncing ^ ^ crescent eyes
    lseq = [(-4, 0.78, 190), (-14, 0.94, 190), (-6, 0.82, 190), (-12, 0.90, 190)]
    _save_gif(
        [_render_frame(ly_off=oy, lw=90, lh=98, lr=44, ry_off=oy, rw=90, rh=98, rr=44, happy_arc=arc)
         for oy, arc, _ in lseq],
        [d for *_, d in lseq],
        out_dir / 'eyes_laugh.gif',
    )

    # 5. Wink (winking / kissy): playful one-eye wink
    w_f = [
        _render_frame(lw=82, lh=112, rw=82, rh=112),
        _render_frame(lw=84, lh=114, ly_off=-4, rw=84, rh=104, ry_off=-2, wink_right=True),
        _render_frame(lw=84, lh=114, ly_off=-6, rw=84, rh=104, ry_off=-4, wink_right=True),
        _render_frame(lw=82, lh=112, rw=82, rh=112),
    ]
    _save_gif(w_f, [420, 260, 480, 520], out_dir / 'eyes_wink.gif')

    # 6. Love (loving): pulsing glowing white hearts
    lv_f = [
        _render_frame(hearts=0.92),
        _render_frame(hearts=1.08, ly_off=-5, ry_off=-5),
        _render_frame(hearts=0.96),
        _render_frame(hearts=1.12, ly_off=-7, ry_off=-7),
    ]
    _save_gif(lv_f, [260, 220, 260, 240], out_dir / 'eyes_love.gif')

    # 7. Angry (angry): fierce slanted V-brows with micro-tremble
    ag_f = [
        _render_frame(lw=84, lh=98, rw=84, rh=98, angry_brow=0.88),
        _render_frame(lx_off=-4, rx_off=-4, lw=84, lh=98, rw=84, rh=98, angry_brow=0.95),
        _render_frame(lx_off=4, rx_off=4, lw=84, lh=98, rw=84, rh=98, angry_brow=0.95),
        _render_frame(lw=84, lh=98, rw=84, rh=98, angry_brow=0.85),
    ]
    _save_gif(ag_f, [320, 90, 90, 450], out_dir / 'eyes_angry.gif')

    # 8. Sad (sad / crying): droopy brows + gentle falling tear glimmer
    sd_f = [
        _render_frame(ly_off=10, ry_off=10, lw=78, lh=94, rw=78, rh=94, sad_brow=0.85, tear_y=54),
        _render_frame(ly_off=12, ry_off=12, lw=78, lh=92, rw=78, rh=92, sad_brow=0.90, tear_y=66),
        _render_frame(ly_off=12, ry_off=12, lw=78, lh=92, rw=78, rh=92, sad_brow=0.90, tear_y=78),
        _render_frame(ly_off=10, ry_off=10, lw=78, lh=94, rw=78, rh=94, sad_brow=0.85),
    ]
    _save_gif(sd_f, [360, 320, 320, 420], out_dir / 'eyes_sad.gif')

    # 9. Surprised (surprised / shocked): pop-open big bright round eyes
    sp_f = [
        _render_frame(lw=92, lh=122, lr=46, rw=92, rh=122, rr=46),
        _render_frame(lw=104, lh=138, lr=52, rw=104, rh=138, rr=52),
        _render_frame(lw=98, lh=130, lr=49, rw=98, rh=130, rr=49),
    ]
    _save_gif(sp_f, [180, 520, 420], out_dir / 'eyes_surprised.gif')

    # 10. Cool (cool): sleek narrowed visor eyes with sweeping specular sheen
    cl_f = [
        _render_frame(lw=92, lh=52, lr=18, rw=92, rh=52, rr=18),
        _render_frame(lw=92, lh=52, lr=18, rw=92, rh=52, rr=18, cool_scan=120),
        _render_frame(lw=92, lh=52, lr=18, rw=92, rh=52, rr=18, cool_scan=260),
        _render_frame(lw=92, lh=52, lr=18, rw=92, rh=52, rr=18, cool_scan=400),
    ]
    _save_gif(cl_f, [800, 110, 110, 110], out_dir / 'eyes_cool.gif')

    # 11. Confused (confused / embarrassed): one big high eye + one small low eye
    cf_f = [
        _render_frame(ly_off=-14, lw=66, lh=82, ry_off=8, rw=92, rh=118),
        _render_frame(ly_off=-10, lw=68, lh=84, lx_off=-6, ry_off=6, rw=90, rh=116, rx_off=-6),
        _render_frame(ly_off=-14, lw=66, lh=82, ry_off=8, rw=92, rh=118),
    ]
    _save_gif(cf_f, [500, 500, 500], out_dir / 'eyes_confused.gif')

    # 12. Sleepy (sleepy): slow breathing half-closed eyelids
    sl_f = [
        _render_frame(sleepy_lid=0.52),
        _render_frame(sleepy_lid=0.68),
        _render_frame(sleepy_lid=0.80),
        _render_frame(sleepy_lid=0.64),
    ]
    _save_gif(sl_f, [650, 650, 800, 650], out_dir / 'eyes_sleepy.gif')

    return {
        'idle': out_dir / 'eyes_idle.gif',
        'speak': out_dir / 'eyes_speak.gif',
        'think': out_dir / 'eyes_think.gif',
        'laugh': out_dir / 'eyes_laugh.gif',
        'wink': out_dir / 'eyes_wink.gif',
        'love': out_dir / 'eyes_love.gif',
        'angry': out_dir / 'eyes_angry.gif',
        'sad': out_dir / 'eyes_sad.gif',
        'surprised': out_dir / 'eyes_surprised.gif',
        'cool': out_dir / 'eyes_cool.gif',
        'confused': out_dir / 'eyes_confused.gif',
        'sleepy': out_dir / 'eyes_sleepy.gif',
        'preview': out_dir / 'grok_eyes_preview.png',
    }


if __name__ == '__main__':
    out = Path(__file__).resolve().parent / 'data' / 'grok_eyes'
    res = generate_grok_eyes_pack(out)
    total = 0
    for k, p in res.items():
        sz = p.stat().st_size
        total += sz
        print(f'{k:10s}: {p.name:24s} ({sz/1024:.1f} KB)')
    print(f'Total 12-emotion pack size: {total/1024:.1f} KB')
