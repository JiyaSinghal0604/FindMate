"""
Embedding service for FindMate.

Text embeddings: sentence-transformers (all-MiniLM-L6-v2) with local cache priority
and deterministic fallback if unavailable.
Image embeddings: CLIP (openai/clip-vit-base-patch32 or clip-ViT-B-32) when cached/available,
with a real Pillow+NumPy spatial color/HSV/gradient visual descriptor fallback when CLIP
weights are unavailable offline — ensuring image similarity works deterministically from
pixel data without hanging on network downloads.
"""
from functools import lru_cache
import hashlib
import os
from typing import List, Optional

import numpy as np


@lru_cache(maxsize=1)
def _text_model():
    from sentence_transformers import SentenceTransformer

    try:
        return SentenceTransformer("all-MiniLM-L6-v2", local_files_only=True)
    except Exception:
        if os.environ.get("HF_HUB_OFFLINE") == "1":
            raise
        return SentenceTransformer("all-MiniLM-L6-v2")


@lru_cache(maxsize=1)
def _clip_model_and_processor():
    # Try transformers CLIPModel cached locally first
    try:
        from transformers import CLIPModel, CLIPProcessor

        model = CLIPModel.from_pretrained("openai/clip-vit-base-patch32", local_files_only=True)
        proc = CLIPProcessor.from_pretrained("openai/clip-vit-base-patch32", local_files_only=True)
        return ("transformers_clip", model, proc)
    except Exception:
        pass

    # Fallback: try sentence-transformers clip-ViT-B-32 if fully cached
    try:
        from sentence_transformers import SentenceTransformer

        st = SentenceTransformer("clip-ViT-B-32", local_files_only=True)
        return ("st_clip", st, None)
    except Exception:
        return (None, None, None)


def _deterministic_text_fallback(text: str, dim: int = 384) -> List[float]:
    vec = np.zeros(dim, dtype=np.float32)
    tokens = [t.strip(".,!?;:()[]{}\"'").lower() for t in (text or "").split()]
    for tok in tokens:
        if not tok:
            continue
        idx = int(hashlib.sha256(tok.encode("utf-8")).hexdigest(), 16) % dim
        vec[idx] += 1.0
    norm = float(np.linalg.norm(vec))
    if norm > 0:
        vec = vec / norm
    return vec.tolist()


def _pixel_visual_descriptor(image_path: str, dim: int = 512) -> Optional[List[float]]:
    """
    Deterministic 512-d visual descriptor from real image pixel data (PIL + NumPy):
    - 4x4 spatial RGB + HSV mean/std features
    - 64-bin quantized color histogram
    - 16-bin horizontal/vertical gradient orientation energy
    """
    try:
        from PIL import Image

        with Image.open(image_path) as raw:
            rgb_img = raw.convert("RGB").resize((64, 64))
            hsv_img = rgb_img.convert("HSV")

        rgb = np.asarray(rgb_img, dtype=np.float32) / 255.0
        hsv = np.asarray(hsv_img, dtype=np.float32) / 255.0

        features: List[float] = []
        # 4x4 spatial grid color stats (16 cells * 6 channels * 2 stats = 192 dims)
        for r in range(4):
            for c in range(4):
                cell_rgb = rgb[r * 16 : (r + 1) * 16, c * 16 : (c + 1) * 16]
                cell_hsv = hsv[r * 16 : (r + 1) * 16, c * 16 : (c + 1) * 16]
                features.extend(cell_rgb.mean(axis=(0, 1)).tolist())
                features.extend(cell_rgb.std(axis=(0, 1)).tolist())
                features.extend(cell_hsv.mean(axis=(0, 1)).tolist())
                features.extend(cell_hsv.std(axis=(0, 1)).tolist())

        # Global 3D color histogram (4x4x4 = 64 bins)
        r_bin = np.clip((rgb[:, :, 0] * 3.99).astype(int), 0, 3)
        g_bin = np.clip((rgb[:, :, 1] * 3.99).astype(int), 0, 3)
        b_bin = np.clip((rgb[:, :, 2] * 3.99).astype(int), 0, 3)
        hist_idx = r_bin * 16 + g_bin * 4 + b_bin
        hist = np.bincount(hist_idx.ravel(), minlength=64).astype(np.float32)
        hist = hist / max(1.0, float(hist.sum()))
        features.extend(hist.tolist())

        # Edge / gradient energy map on 8x8 blocks (64 dims)
        gray = rgb.mean(axis=2)
        gx = np.abs(np.diff(gray, axis=1, prepend=gray[:, :1]))
        gy = np.abs(np.diff(gray, axis=0, prepend=gray[:1, :]))
        grad = np.sqrt(gx * gx + gy * gy)
        for r in range(8):
            for c in range(8):
                features.append(float(grad[r * 8 : (r + 1) * 8, c * 8 : (c + 1) * 8].mean()))

        vec = np.zeros(dim, dtype=np.float32)
        arr = np.asarray(features, dtype=np.float32)
        n = min(len(arr), dim)
        vec[:n] = arr[:n]
        norm = float(np.linalg.norm(vec))
        if norm > 0:
            vec = vec / norm
        return vec.tolist()
    except Exception:
        return None


def build_item_text(fields: dict) -> str:
    """Normalize a lost/found item's public fields into one descriptive string."""
    parts = [
        fields.get("item_name"),
        f"category: {fields['category']}" if fields.get("category") else None,
        f"brand: {fields['brand']}" if fields.get("brand") else None,
        f"color: {fields['color']}" if fields.get("color") else None,
        fields.get("description"),
        f"location: {fields['location']}" if fields.get("location") else None,
    ]
    return ", ".join(p for p in parts if p)


def embed_text(text: str) -> List[float]:
    try:
        model = _text_model()
        vec = model.encode(text or "", normalize_embeddings=True)
        return vec.tolist()
    except Exception:
        return _deterministic_text_fallback(text or "")


def embed_image(image_path: str) -> Optional[List[float]]:
    if not image_path or not os.path.exists(image_path):
        return None
    kind, model, proc = _clip_model_and_processor()
    if kind == "transformers_clip":
        try:
            from PIL import Image
            import torch

            with Image.open(image_path) as raw:
                rgb = raw.convert("RGB")
                inputs = proc(images=rgb, return_tensors="pt")
            with torch.no_grad():
                feat = model.get_image_features(**inputs)
                out = feat.pooler_output if hasattr(feat, "pooler_output") else feat
                out = out / out.norm(p=2, dim=-1, keepdim=True)
            return out[0].cpu().numpy().tolist()
        except Exception:
            pass
    elif kind == "st_clip":
        try:
            from PIL import Image

            with Image.open(image_path) as raw:
                rgb = raw.convert("RGB")
                vec = model.encode(rgb, normalize_embeddings=True)
            return vec.tolist()
        except Exception:
            pass

    return _pixel_visual_descriptor(image_path)


def embed_text_clip(text: str) -> Optional[List[float]]:
    """Cross-modal CLIP text embedding (only active when CLIP weights are loaded)."""
    if not text:
        return None
    kind, model, proc = _clip_model_and_processor()
    if kind == "transformers_clip":
        try:
            import torch

            inputs = proc(text=[text], return_tensors="pt", padding=True, truncation=True)
            with torch.no_grad():
                feat = model.get_text_features(**inputs)
                out = feat.pooler_output if hasattr(feat, "pooler_output") else feat
                out = out / out.norm(p=2, dim=-1, keepdim=True)
            return out[0].cpu().numpy().tolist()
        except Exception:
            return None
    elif kind == "st_clip":
        try:
            vec = model.encode(text, normalize_embeddings=True)
            return vec.tolist()
        except Exception:
            return None
    return None


def cosine_sim(a: Optional[List[float]], b: Optional[List[float]]) -> Optional[float]:
    if a is None or b is None:
        return None
    va = np.asarray(a, dtype=np.float32)
    vb = np.asarray(b, dtype=np.float32)
    if va.shape != vb.shape or va.size == 0:
        return None
    denom = float(np.linalg.norm(va) * np.linalg.norm(vb))
    if denom == 0.0:
        return None
    raw = float(np.dot(va, vb) / denom)
    return round(max(0.0, min(1.0, raw)), 4)
