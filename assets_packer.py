#!/usr/bin/env python3
"""Pack 360x360 HD PNG covers into xiaozhi-esp32 assets.bin and sync to ESP32."""
import glob
import hashlib
import json
import os
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path

from grok_eyes import generate_grok_eyes_pack
from xiaozhi_gw import find_ffmpeg

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'data'
ASSETS_BASE = DATA / 'assets_base'
AVATARS_DIR = DATA / 'avatars'
GROK_EYES_DIR = DATA / 'grok_eyes'
CURRENT_ASSETS_BIN = DATA / 'current_assets.bin'

ESPTOOL_CANDIDATES = [
    '/Users/shareit/.gemini/antigravity/brain/cd5144a8-bc76-4bd0-83ce-702ce95f253d/scratch/espenv/bin/python3',
    shutil.which('python3') or '',
]


def find_esptool_cmd():
    for py in ESPTOOL_CANDIDATES:
        if not py or not os.path.isfile(py):
            continue
        try:
            r = subprocess.run([py, '-m', 'esptool', 'version'], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=3)
            if r.returncode == 0:
                return [py, '-m', 'esptool']
        except Exception:
            pass
    exe = shutil.which('esptool.py') or shutil.which('esptool')
    return [exe] if exe else None


def find_usb_port():
    ports = sorted(glob.glob('/dev/cu.usbmodem*'))
    return ports[0] if ports else None


def convert_to_cover_png(raw_bytes: bytes, out_path: Path, zoom: float = 1.0) -> Path:
    """Convert any uploaded image bytes to crisp 360x360 RGB24 non-interlaced PNG."""
    ff = find_ffmpeg()
    if not ff:
        raise ValueError('未找到 ffmpeg，无法处理头像图片。')
    AVATARS_DIR.mkdir(parents=True, exist_ok=True)
    zoom = max(0.55, min(1.0, float(zoom)))
    with tempfile.NamedTemporaryFile(suffix='.img', delete=False) as tmp:
        tmp.write(raw_bytes)
        tmp_path = tmp.name
    try:
        # Center square crop, optional zoom, scale to 360x360 RGB24
        if zoom < 0.99:
            vf = (
                f"crop='min(iw,ih)*{zoom:.3f}':'min(iw,ih)*{zoom:.3f}':"
                f"'(iw-min(iw,ih)*{zoom:.3f})/2':'(ih-min(iw,ih)*{zoom:.3f})*0.18',"
                "scale=360:360:flags=lanczos,format=rgb24"
            )
        else:
            vf = "crop='min(iw,ih)':'min(iw,ih)':'(iw-min(iw,ih))/2':'(ih-min(iw,ih))/2',scale=360:360:flags=lanczos,format=rgb24"
        res = subprocess.run(
            [ff, '-y', '-i', tmp_path, '-vf', vf, '-pix_fmt', 'rgb24', '-frames:v', '1', str(out_path)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=20,
        )
        if res.returncode != 0 or not out_path.is_file() or out_path.stat().st_size == 0:
            raise ValueError('图片转换失败，请上传正常的 JPG / PNG / WebP 图片。')
        return out_path
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass


def _write_assets_archive(files: list, out_bin: Path) -> dict:
    table = bytearray()
    blobs = bytearray()
    offset = 0
    for name, payload in files:
        nb = name.encode('utf-8')
        if len(nb) >= 32:
            raise ValueError(f'资源名过长: {name}')
        table.extend(struct.pack('<32sIIHH', nb.ljust(32, b'\x00'), len(payload), offset, 0, 0))
        blobs.extend(b'ZZ')
        blobs.extend(payload)
        offset += 2 + len(payload)

    body = bytes(table) + bytes(blobs)
    chksum = sum(body) & 0xFFFF
    full = struct.pack('<III', len(files), chksum, len(body)) + body
    tmp = out_bin.with_suffix('.pending')
    tmp.write_bytes(full)
    tmp.replace(out_bin)
    sha256 = hashlib.sha256(full).hexdigest()
    return {
        'path': str(out_bin),
        'size': len(full),
        'checksum': f'0x{chksum:04x}',
        'sha256': sha256,
    }


def pack_assets_bin(avatar_png_path: Path, out_bin: Path = CURRENT_ASSETS_BIN) -> dict:
    """Build a verified xiaozhi-esp32 assets.bin with the given 360x360 PNG as full-screen cover."""
    font_path = ASSETS_BASE / 'font_noto_sans_common_16_4.bin'
    sr_path = ASSETS_BASE / 'srmodels.bin'
    idx_path = ASSETS_BASE / 'index.json'
    if not (font_path.is_file() and sr_path.is_file() and idx_path.is_file()):
        raise ValueError('缺少基础主题资源 (data/assets_base)，无法打包全屏封面。')
    if not avatar_png_path.is_file():
        raise ValueError('头像文件不存在，请先上传该角色的头像。')

    idx = json.loads(idx_path.read_text('utf-8'))
    for item in idx.get('emoji_collection', []):
        item['file'] = 'avatar_idle.png'
    idx_bytes = json.dumps(idx, ensure_ascii=False, indent=4).encode('utf-8')

    files = [
        ('font_noto_sans_common_16_4.bin', font_path.read_bytes()),
        ('srmodels.bin', sr_path.read_bytes()),
        ('index.json', idx_bytes),
        ('avatar_idle.png', avatar_png_path.read_bytes()),
    ]
    return _write_assets_archive(files, out_bin)


def pack_grok_eyes_assets_bin(out_bin: Path = CURRENT_ASSETS_BIN) -> dict:
    """Build a verified xiaozhi-esp32 assets.bin with pure-black + white Grok-style animated eye GIFs."""
    font_path = ASSETS_BASE / 'font_noto_sans_common_16_4.bin'
    sr_path = ASSETS_BASE / 'srmodels.bin'
    idx_path = ASSETS_BASE / 'index.json'
    if not (font_path.is_file() and sr_path.is_file() and idx_path.is_file()):
        raise ValueError('缺少基础主题资源 (data/assets_base)，无法打包 Grok 小眼睛主题。')

    pack = generate_grok_eyes_pack(GROK_EYES_DIR)
    # Also copy preview PNG into avatars/ so web UI can serve it at /avatar/grok_eyes_preview.png
    AVATARS_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copy2(pack['preview'], AVATARS_DIR / 'grok_eyes_preview.png')

    emotion_map = {
        'neutral': 'eyes_idle.gif',
        'relaxed': 'eyes_idle.gif',
        'thinking': 'eyes_think.gif',
        'happy': 'eyes_speak.gif',
        'confident': 'eyes_speak.gif',
        'delicious': 'eyes_speak.gif',
        'laughing': 'eyes_laugh.gif',
        'funny': 'eyes_laugh.gif',
        'silly': 'eyes_laugh.gif',
        'winking': 'eyes_wink.gif',
        'kissy': 'eyes_wink.gif',
        'loving': 'eyes_love.gif',
        'angry': 'eyes_angry.gif',
        'sad': 'eyes_sad.gif',
        'crying': 'eyes_sad.gif',
        'surprised': 'eyes_surprised.gif',
        'shocked': 'eyes_surprised.gif',
        'cool': 'eyes_cool.gif',
        'confused': 'eyes_confused.gif',
        'embarrassed': 'eyes_confused.gif',
        'sleepy': 'eyes_sleepy.gif',
    }
    idx = json.loads(idx_path.read_text('utf-8'))
    idx['hide_subtitle'] = True
    idx['skin'] = {
        'light': {
            'text_color': '#000000',
            'background_color': '#000000',
        },
        'dark': {
            'text_color': '#000000',
            'background_color': '#000000',
        },
    }
    for item in idx.get('emoji_collection', []):
        item['file'] = emotion_map.get(item.get('name', ''), 'eyes_idle.gif')
    idx_bytes = json.dumps(idx, ensure_ascii=False, indent=4).encode('utf-8')

    files = [
        ('font_noto_sans_common_16_4.bin', font_path.read_bytes()),
        ('srmodels.bin', sr_path.read_bytes()),
        ('index.json', idx_bytes),
        ('eyes_idle.gif', pack['idle'].read_bytes()),
        ('eyes_speak.gif', pack['speak'].read_bytes()),
        ('eyes_think.gif', pack['think'].read_bytes()),
        ('eyes_laugh.gif', pack['laugh'].read_bytes()),
        ('eyes_wink.gif', pack['wink'].read_bytes()),
        ('eyes_love.gif', pack['love'].read_bytes()),
        ('eyes_angry.gif', pack['angry'].read_bytes()),
        ('eyes_sad.gif', pack['sad'].read_bytes()),
        ('eyes_surprised.gif', pack['surprised'].read_bytes()),
        ('eyes_cool.gif', pack['cool'].read_bytes()),
        ('eyes_confused.gif', pack['confused'].read_bytes()),
        ('eyes_sleepy.gif', pack['sleepy'].read_bytes()),
    ]
    return _write_assets_archive(files, out_bin)


def flash_assets_usb(bin_path: Path = CURRENT_ASSETS_BIN) -> str:
    """Flash assets.bin to ESP32-S3 assets partition (0x800000) over USB."""
    port = find_usb_port()
    if not port:
        raise ValueError('未检测到 USB 连接的 ESP32（/dev/cu.usbmodem*）。')
    cmd_base = find_esptool_cmd()
    if not cmd_base:
        raise ValueError('本机未安装 esptool，无法通过 USB 刷写封面分区。')
    cmd = cmd_base + ['--port', port, '--baud', '921600', 'write_flash', '0x800000', str(bin_path)]
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=60)
    out = res.stdout.decode('utf-8', 'replace')
    if res.returncode != 0:
        raise ValueError(f'USB 刷写失败：{out[-240:]}')
    return f'已通过 USB ({port}) 刷入全屏封面并重启 ESP32'
