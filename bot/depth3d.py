"""Photos that move like a camera shot ("3D photo" / parallax): a small free depth model (Depth Anything V2,
ONNX, runs on the CPU) guesses what is near and what is far; near things then move more than the background
while the camera drifts. A still photo becomes an 8-second clip that loops without a jump.

Used by media.gather(motion3d=True). Never fatal: if anything fails the photo stays a photo.
"""
import os
import subprocess
from pathlib import Path

import numpy as np
import requests

from .util import log

MODEL_URLS = [  # first one that downloads is used (small quantized models, ~25-100 MB, free on Hugging Face)
    "https://huggingface.co/onnx-community/depth-anything-v2-small/resolve/main/onnx/model_quantized.onnx",
    "https://huggingface.co/onnx-community/depth-anything-v2-small/resolve/main/onnx/model.onnx",
    "https://huggingface.co/Xenova/depth-anything-small-hf/resolve/main/onnx/model_quantized.onnx",
]
CACHE = Path(os.environ.get("DEPTH_MODEL_DIR", Path.home() / ".cache" / "depth3d"))
_SESSION = {"s": None, "failed": False}
MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)


def _session():
    if _SESSION["s"] is not None or _SESSION["failed"]:
        return _SESSION["s"]
    try:
        import onnxruntime as ort
        CACHE.mkdir(parents=True, exist_ok=True)
        path = CACHE / "depth.onnx"
        if not path.exists() or path.stat().st_size < 5_000_000:
            for url in MODEL_URLS:
                try:
                    r = requests.get(url, timeout=180)
                    if r.ok and len(r.content) > 5_000_000:
                        path.write_bytes(r.content)
                        log(f"    depth model downloaded ({len(r.content) // 1_000_000} MB)")
                        break
                except requests.RequestException:
                    continue
        if not path.exists():
            raise RuntimeError("no depth model could be downloaded")
        _SESSION["s"] = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])
    except Exception as exc:
        log(f"    3D photos off: {str(exc)[:120]}")
        _SESSION["failed"] = True
    return _SESSION["s"]


def depth_map(rgb: np.ndarray) -> np.ndarray | None:
    """0 = far, 1 = near, same size as the picture (smoothed so edges do not tear)."""
    import cv2
    sess = _session()
    if sess is None:
        return None
    h, w = rgb.shape[:2]
    # the model wants sides that are multiples of 14; ~518 px on the long side is its native size
    scale = 518 / max(h, w)
    ih, iw = max(14, round(h * scale / 14) * 14), max(14, round(w * scale / 14) * 14)
    x = cv2.resize(rgb, (iw, ih), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
    x = ((x - MEAN) / STD).transpose(2, 0, 1)[None]
    out = sess.run(None, {sess.get_inputs()[0].name: x})[0]
    d = np.squeeze(out).astype(np.float32)
    lo, hi = np.percentile(d, 2), np.percentile(d, 98)
    d = np.clip((d - lo) / max(hi - lo, 1e-6), 0, 1)
    d = cv2.resize(d, (w, h), interpolation=cv2.INTER_CUBIC)
    return cv2.GaussianBlur(d, (0, 0), sigmaX=max(3, w / 150))


def _cover(img: np.ndarray, w: int, h: int, margin: float) -> np.ndarray:
    """Crop/scale to fill w x h with a margin around it (room for the movement)."""
    import cv2
    tw, th = int(w * margin), int(h * margin)
    ih, iw = img.shape[:2]
    s = max(tw / iw, th / ih)
    img = cv2.resize(img, (int(iw * s + 1), int(ih * s + 1)), interpolation=cv2.INTER_LANCZOS4)
    y0, x0 = (img.shape[0] - th) // 2, (img.shape[1] - tw) // 2
    return img[y0:y0 + th, x0:x0 + tw]


def make_clip(image_path: str, out_path: str, seconds: float = 8.0, size=(1080, 1920), fps: int = 30,
              seed: int = 0) -> dict | None:
    """Turn a photo into a looping parallax clip. Returns a media dict for a video, or None."""
    try:
        import cv2
        bgr = cv2.imread(image_path, cv2.IMREAD_COLOR)
        if bgr is None:
            return None
        w, h = size
        margin = 1.12                       # 12% extra around the frame so the moving edges never show
        big = _cover(bgr, w, h, margin)
        depth = depth_map(cv2.cvtColor(big, cv2.COLOR_BGR2RGB))
        if depth is None:
            return None
        bh, bw = big.shape[:2]
        gx, gy = np.meshgrid(np.arange(bw, dtype=np.float32), np.arange(bh, dtype=np.float32))
        near = depth - 0.5                  # -0.5 far .. +0.5 near
        ox, oy = (bw - w) / 2, (bh - h) / 2
        amp = w * 0.035                     # how far near things move compared to far ones (~38 px)
        rng = np.random.default_rng(seed)
        ang = rng.uniform(0, 2 * np.pi)     # each picture drifts in its own direction
        dx, dy = np.cos(ang), np.sin(ang) * 0.6
        frames = int(seconds * fps)
        cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{w}x{h}",
               "-r", str(fps), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
               "-pix_fmt", "yuv420p", "-an", out_path]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        for f in range(frames):
            phase = np.sin(2 * np.pi * f / frames)          # goes and comes back: the loop has no jump
            push = 1 + 0.03 * (1 - np.cos(2 * np.pi * f / frames)) / 2   # a slight breath in and out
            shift = phase * amp
            cx, cy = bw / 2, bh / 2
            mx = (gx - cx) / push + cx - shift * dx * (near + 0.25)
            my = (gy - cy) / push + cy - shift * dy * (near + 0.25)
            frame = cv2.remap(big, mx.astype(np.float32), my.astype(np.float32), interpolation=cv2.INTER_LINEAR,
                              borderMode=cv2.BORDER_REFLECT)
            proc.stdin.write(frame[int(oy):int(oy) + h, int(ox):int(ox) + w].tobytes())
        proc.stdin.close()
        if proc.wait(timeout=300) != 0 or not os.path.exists(out_path):
            return None
        return {"type": "video", "width": w, "height": h}
    except Exception as exc:
        log(f"    3D photo failed: {str(exc)[:120]}")
        return None
