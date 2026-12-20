#!/usr/bin/env python3
"""Pure-NumPy + SentencePiece Google SigLIP 2 B/16 224 (768-d) Multimodal Embedder.

Runs Google Research's official Apache-2.0 SigLIP 2 ViT-B/16 224 two-tower checkpoint
directly from Google Cloud Storage (``storage.googleapis.com/big_vision/siglip2/``)
with ZERO PyTorch, ZERO JAX, ZERO Transformers, and ZERO paid API calls:

  - ``image_vec``: 768-d L2-normalized embedding (224x224 RGB -> 12-layer ViT-B/16 -> MAPHead)
  - ``text_vec``:  768-d L2-normalized embedding (lowercase -> Gemma SP 64-tok sticky-EOS -> 12-layer Transformer -> last-token head)
  - Shared semantic space: supports text-to-text, image-to-image, AND cross-modal image-to-text scoring!

Weights are downloaded once on demand into ``~/.dstack/models/`` (or ``$DSTACK_MODELS_DIR``).
"""

from __future__ import annotations

import io
import math
import os
import threading
import urllib.request
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

SIGLIP2_CKPT_URL = "https://storage.googleapis.com/big_vision/siglip2/siglip2_b16_224.npz"
SIGLIP2_CKPT_NAME = "siglip2_b16_224.npz"
SIGLIP2_FAST_CACHE_NAME = "siglip2_b16_224.fast.npz"
GEMMA_TOKENIZER_URL = "https://storage.googleapis.com/big_vision/gemma_tokenizer.model"
GEMMA_TOKENIZER_NAME = "gemma_tokenizer.model"

SIGLIP2_DIM = 768
SIGLIP2_IMAGE_RES = 224
SIGLIP2_PATCH_SIZE = 16
SIGLIP2_TEXT_LEN = 64
SIGLIP2_NUM_HEADS = 12
SIGLIP2_HEAD_DIM = 64

_UA = {"User-Agent": "dstack-siglip2/1.0 (https://github.com/vamsiramakrishnan/dstack)"}
_SINGLETON_LOCK = threading.Lock()
_SINGLETON: SigLIP2Embedder | None = None


def format_style_for_siglip(style: dict[str, Any]) -> str:
    """Pack high-signal aesthetic cues into SigLIP 2's 64-token window without boilerplate loss."""
    parts: list[str] = []
    title = str(style.get("title") or "").strip()
    if title:
        parts.append(title)
    fam = str(style.get("predicted_family") or style.get("family") or "").replace("_", " ").strip()
    if fam and fam != "generic slop":
        parts.append(fam)
    med = style.get("medium")
    if not med and style.get("medium_json"):
        try:
            import json

            med = json.loads(style["medium_json"])
        except Exception:
            med = None
    if isinstance(med, list) and med:
        parts.append(", ".join(str(x) for x in med[:3]))
    elif isinstance(med, str) and med.strip():
        parts.append(med.strip())
    summary = str(style.get("summary") or "").strip()
    if summary:
        parts.append(summary[:180])
    ts = style.get("text_sref")
    if not ts and style.get("text_sref_json"):
        try:
            import json

            ts = json.loads(style["text_sref_json"])
        except Exception:
            ts = None
    if isinstance(ts, dict):
        for k in ("surface_physics", "lighting_geometry", "chroma_budget"):
            val = str(ts.get(k) or "").strip()
            if val:
                parts.append(val[:90])
    prompt = str(style.get("prompt_text") or "").strip()
    if prompt:
        parts.append(prompt[:220])
    return " | ".join(p for p in parts if p)


def resolve_models_dir(models_dir: str | Path | None = None) -> Path:
    if models_dir is not None:
        return Path(models_dir).expanduser()
    env = os.environ.get("DSTACK_MODELS_DIR", "").strip()
    if env:
        return Path(env).expanduser()
    return Path.home() / ".dstack" / "models"


def _download_if_missing(url: str, dest: Path, *, min_bytes: int = 1024) -> Path:
    if dest.is_file() and dest.stat().st_size >= min_bytes:
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    req = urllib.request.Request(url, headers=_UA)
    with urllib.request.urlopen(req, timeout=300) as resp, tmp.open("wb") as fh:
        while True:
            chunk = resp.read(1 << 20)
            if not chunk:
                break
            fh.write(chunk)
    tmp.replace(dest)
    return dest


def _layer_norm(x: np.ndarray, scale: np.ndarray, bias: np.ndarray, eps: float = 1e-6) -> np.ndarray:
    mean = x.mean(axis=-1, keepdims=True)
    var = np.mean((x - mean) ** 2, axis=-1, keepdims=True)
    return (x - mean) * (1.0 / np.sqrt(var + eps)) * scale + bias


def _gelu_approx(x: np.ndarray) -> np.ndarray:
    """Exact match for flax.linen.gelu (tanh approximation)."""
    return 0.5 * x * (1.0 + np.tanh(0.7978845608028654 * (x + 0.044715 * x * x * x)))


def _softmax(x: np.ndarray, axis: int = -1) -> np.ndarray:
    x_max = np.max(x, axis=axis, keepdims=True)
    e = np.exp(x - x_max)
    return e / np.sum(e, axis=axis, keepdims=True)


def _l2_norm_rows(x: np.ndarray, eps: float = 1e-8) -> np.ndarray:
    norms = np.linalg.norm(x, axis=-1, keepdims=True)
    return x / np.maximum(norms, eps)


def _load_tower_blocks(z: Any, prefix: str, depth: int = 12) -> list[dict[str, np.ndarray]]:
    """Unpack scanned (12, ...) encoderblock weights into contiguous BLAS-friendly 2D matrices."""
    ln0_s = np.asarray(z[f"{prefix}/LayerNorm_0/scale"], dtype=np.float32)
    ln0_b = np.asarray(z[f"{prefix}/LayerNorm_0/bias"], dtype=np.float32)
    ln1_s = np.asarray(z[f"{prefix}/LayerNorm_1/scale"], dtype=np.float32)
    ln1_b = np.asarray(z[f"{prefix}/LayerNorm_1/bias"], dtype=np.float32)

    q_k = np.asarray(z[f"{prefix}/MultiHeadDotProductAttention_0/query/kernel"], dtype=np.float32)
    q_b = np.asarray(z[f"{prefix}/MultiHeadDotProductAttention_0/query/bias"], dtype=np.float32)
    k_k = np.asarray(z[f"{prefix}/MultiHeadDotProductAttention_0/key/kernel"], dtype=np.float32)
    k_b = np.asarray(z[f"{prefix}/MultiHeadDotProductAttention_0/key/bias"], dtype=np.float32)
    v_k = np.asarray(z[f"{prefix}/MultiHeadDotProductAttention_0/value/kernel"], dtype=np.float32)
    v_b = np.asarray(z[f"{prefix}/MultiHeadDotProductAttention_0/value/bias"], dtype=np.float32)
    o_k = np.asarray(z[f"{prefix}/MultiHeadDotProductAttention_0/out/kernel"], dtype=np.float32)
    o_b = np.asarray(z[f"{prefix}/MultiHeadDotProductAttention_0/out/bias"], dtype=np.float32)

    m0_k = np.asarray(z[f"{prefix}/MlpBlock_0/Dense_0/kernel"], dtype=np.float32)
    m0_b = np.asarray(z[f"{prefix}/MlpBlock_0/Dense_0/bias"], dtype=np.float32)
    m1_k = np.asarray(z[f"{prefix}/MlpBlock_0/Dense_1/kernel"], dtype=np.float32)
    m1_b = np.asarray(z[f"{prefix}/MlpBlock_0/Dense_1/bias"], dtype=np.float32)

    blocks: list[dict[str, np.ndarray]] = []
    for i in range(depth):
        # Fuse QKV into a single (768, 2304) matrix so BLAS SGEMM runs at peak throughput
        wq = q_k[i].reshape(SIGLIP2_DIM, SIGLIP2_DIM)
        wk = k_k[i].reshape(SIGLIP2_DIM, SIGLIP2_DIM)
        wv = v_k[i].reshape(SIGLIP2_DIM, SIGLIP2_DIM)
        bq = q_b[i].reshape(SIGLIP2_DIM)
        bk = k_b[i].reshape(SIGLIP2_DIM)
        bv = v_b[i].reshape(SIGLIP2_DIM)
        blocks.append({
            "ln0_s": np.ascontiguousarray(ln0_s[i]),
            "ln0_b": np.ascontiguousarray(ln0_b[i]),
            "ln1_s": np.ascontiguousarray(ln1_s[i]),
            "ln1_b": np.ascontiguousarray(ln1_b[i]),
            "qkv_w": np.ascontiguousarray(np.concatenate([wq, wk, wv], axis=1)),
            "qkv_b": np.ascontiguousarray(np.concatenate([bq, bk, bv], axis=0)),
            "out_w": np.ascontiguousarray(o_k[i].reshape(SIGLIP2_DIM, SIGLIP2_DIM)),
            "out_b": np.ascontiguousarray(o_b[i]),
            "mlp0_w": np.ascontiguousarray(m0_k[i]),
            "mlp0_b": np.ascontiguousarray(m0_b[i]),
            "mlp1_w": np.ascontiguousarray(m1_k[i]),
            "mlp1_b": np.ascontiguousarray(m1_b[i]),
        })
    return blocks


def _run_encoder_blocks(x: np.ndarray, blocks: list[dict[str, np.ndarray]]) -> np.ndarray:
    """Run 12 bidirectional pre-LN Transformer encoder blocks on x of shape (B, L, 768)."""
    bsz, seqlen, dim = x.shape
    scale = 1.0 / math.sqrt(SIGLIP2_HEAD_DIM)
    for blk in blocks:
        # 1. Self-Attention
        y = _layer_norm(x, blk["ln0_s"], blk["ln0_b"])
        qkv = y @ blk["qkv_w"] + blk["qkv_b"]  # (B, L, 3*D)
        q, k, v = np.split(qkv, 3, axis=-1)
        q = q.reshape(bsz, seqlen, SIGLIP2_NUM_HEADS, SIGLIP2_HEAD_DIM).transpose(0, 2, 1, 3)
        k = k.reshape(bsz, seqlen, SIGLIP2_NUM_HEADS, SIGLIP2_HEAD_DIM).transpose(0, 2, 3, 1)
        v = v.reshape(bsz, seqlen, SIGLIP2_NUM_HEADS, SIGLIP2_HEAD_DIM).transpose(0, 2, 1, 3)
        attn = _softmax((q @ k) * scale, axis=-1)
        ctx = (attn @ v).transpose(0, 2, 1, 3).reshape(bsz, seqlen, dim)
        x = x + (ctx @ blk["out_w"] + blk["out_b"])

        # 2. Feed-Forward MLP
        y = _layer_norm(x, blk["ln1_s"], blk["ln1_b"])
        h = _gelu_approx(y @ blk["mlp0_w"] + blk["mlp0_b"])
        x = x + (h @ blk["mlp1_w"] + blk["mlp1_b"])
    return x


class SigLIP2Embedder:
    """Local 768-d Google SigLIP 2 B/16 224 two-tower embedder (pure NumPy + SentencePiece)."""

    def __init__(self, models_dir: str | Path | None = None, *, auto_download: bool = True) -> None:
        self.models_dir = resolve_models_dir(models_dir)
        self.ckpt_path = self.models_dir / SIGLIP2_CKPT_NAME
        self.fast_cache_path = self.models_dir / SIGLIP2_FAST_CACHE_NAME
        self.tok_path = self.models_dir / GEMMA_TOKENIZER_NAME
        if auto_download:
            _download_if_missing(GEMMA_TOKENIZER_URL, self.tok_path, min_bytes=1_000_000)
            if not self.fast_cache_path.is_file():
                _download_if_missing(SIGLIP2_CKPT_URL, self.ckpt_path, min_bytes=100_000_000)
        if not self.fast_cache_path.is_file() and not self.ckpt_path.is_file():
            raise FileNotFoundError(f"SigLIP 2 checkpoint missing at {self.ckpt_path}")
        if not self.tok_path.is_file():
            raise FileNotFoundError(f"Gemma tokenizer missing at {self.tok_path}")

        try:
            import sentencepiece as spm
        except ImportError as exc:
            raise RuntimeError("Install sentencepiece (`pip install sentencepiece`) for --backend siglip.") from exc

        self.sp = spm.SentencePieceProcessor(model_file=str(self.tok_path))
        self.pad_id = int(self.sp.pad_id())
        self.eos_id = int(self.sp.eos_id())

        src_path = self.fast_cache_path if self.fast_cache_path.is_file() else self.ckpt_path
        build_fast = not self.fast_cache_path.is_file()
        raw_for_cache: dict[str, np.ndarray] = {}

        with np.load(src_path) as z:
            if build_fast:
                for k in z.files:
                    arr = z[k]
                    if k == "params/txt/Embed_0/embedding":
                        raw_for_cache[k] = np.asarray(arr, dtype=np.float16)
                    else:
                        raw_for_cache[k] = np.asarray(arr, dtype=np.float32)

            self.logit_scale = float(np.exp(np.asarray(z["params/t"], dtype=np.float32).reshape(-1)[0]))
            self.logit_bias = float(np.asarray(z["params/b"], dtype=np.float32).reshape(-1)[0])

            # Vision tower
            # Conv kernel is (16, 16, 3, 768) -> flatten to (768, 768) for direct patch matmul
            self.img_patch_w = np.ascontiguousarray(
                np.asarray(z["params/img/embedding/kernel"], dtype=np.float32).reshape(-1, SIGLIP2_DIM)
            )
            self.img_patch_b = np.ascontiguousarray(np.asarray(z["params/img/embedding/bias"], dtype=np.float32))
            self.img_pos_emb = np.ascontiguousarray(np.asarray(z["params/img/pos_embedding"], dtype=np.float32))
            self.img_blocks = _load_tower_blocks(z, "params/img/Transformer/encoderblock", depth=12)
            self.img_norm_s = np.ascontiguousarray(
                np.asarray(z["params/img/Transformer/encoder_norm/scale"], dtype=np.float32)
            )
            self.img_norm_b = np.ascontiguousarray(
                np.asarray(z["params/img/Transformer/encoder_norm/bias"], dtype=np.float32)
            )

            # Vision MAPHead
            mp = "params/img/MAPHead_0"
            self.map_probe = np.ascontiguousarray(np.asarray(z[f"{mp}/probe"], dtype=np.float32))
            self.map_q_w = np.ascontiguousarray(
                np.asarray(z[f"{mp}/MultiHeadDotProductAttention_0/query/kernel"], dtype=np.float32).reshape(
                    SIGLIP2_DIM, SIGLIP2_DIM
                )
            )
            self.map_q_b = np.ascontiguousarray(
                np.asarray(z[f"{mp}/MultiHeadDotProductAttention_0/query/bias"], dtype=np.float32).reshape(SIGLIP2_DIM)
            )
            self.map_k_w = np.ascontiguousarray(
                np.asarray(z[f"{mp}/MultiHeadDotProductAttention_0/key/kernel"], dtype=np.float32).reshape(
                    SIGLIP2_DIM, SIGLIP2_DIM
                )
            )
            self.map_k_b = np.ascontiguousarray(
                np.asarray(z[f"{mp}/MultiHeadDotProductAttention_0/key/bias"], dtype=np.float32).reshape(SIGLIP2_DIM)
            )
            self.map_v_w = np.ascontiguousarray(
                np.asarray(z[f"{mp}/MultiHeadDotProductAttention_0/value/kernel"], dtype=np.float32).reshape(
                    SIGLIP2_DIM, SIGLIP2_DIM
                )
            )
            self.map_v_b = np.ascontiguousarray(
                np.asarray(z[f"{mp}/MultiHeadDotProductAttention_0/value/bias"], dtype=np.float32).reshape(SIGLIP2_DIM)
            )
            self.map_o_w = np.ascontiguousarray(
                np.asarray(z[f"{mp}/MultiHeadDotProductAttention_0/out/kernel"], dtype=np.float32).reshape(
                    SIGLIP2_DIM, SIGLIP2_DIM
                )
            )
            self.map_o_b = np.ascontiguousarray(
                np.asarray(z[f"{mp}/MultiHeadDotProductAttention_0/out/bias"], dtype=np.float32)
            )
            self.map_ln_s = np.ascontiguousarray(np.asarray(z[f"{mp}/LayerNorm_0/scale"], dtype=np.float32))
            self.map_ln_b = np.ascontiguousarray(np.asarray(z[f"{mp}/LayerNorm_0/bias"], dtype=np.float32))
            self.map_m0_w = np.ascontiguousarray(np.asarray(z[f"{mp}/MlpBlock_0/Dense_0/kernel"], dtype=np.float32))
            self.map_m0_b = np.ascontiguousarray(np.asarray(z[f"{mp}/MlpBlock_0/Dense_0/bias"], dtype=np.float32))
            self.map_m1_w = np.ascontiguousarray(np.asarray(z[f"{mp}/MlpBlock_0/Dense_1/kernel"], dtype=np.float32))
            self.map_m1_b = np.ascontiguousarray(np.asarray(z[f"{mp}/MlpBlock_0/Dense_1/bias"], dtype=np.float32))
            # Precompute constant probe query projection once: (1, 12, 1, 64)
            pq = self.map_probe @ self.map_q_w + self.map_q_b
            self.map_probe_q = pq.reshape(1, 1, SIGLIP2_NUM_HEADS, SIGLIP2_HEAD_DIM).transpose(0, 2, 1, 3)

            # Text tower (keep embedding table in float16 in RAM to cut memory ~400 MB with <1e-4 diff)
            self.txt_emb_fp16 = np.ascontiguousarray(
                np.asarray(z["params/txt/Embed_0/embedding"], dtype=np.float16)
            )
            self.txt_pos_emb = np.ascontiguousarray(np.asarray(z["params/txt/pos_embedding"], dtype=np.float32))
            self.txt_blocks = _load_tower_blocks(z, "params/txt/Encoder_0/encoderblock", depth=12)
            self.txt_norm_s = np.ascontiguousarray(
                np.asarray(z["params/txt/Encoder_0/encoder_norm/scale"], dtype=np.float32)
            )
            self.txt_norm_b = np.ascontiguousarray(
                np.asarray(z["params/txt/Encoder_0/encoder_norm/bias"], dtype=np.float32)
            )
            self.txt_head_w = np.ascontiguousarray(np.asarray(z["params/txt/head/kernel"], dtype=np.float32))
            self.txt_head_b = np.ascontiguousarray(np.asarray(z["params/txt/head/bias"], dtype=np.float32))

        if build_fast and raw_for_cache:
            try:
                tmp_fast = self.fast_cache_path.with_name(self.fast_cache_path.name + ".tmp.npz")
                np.savez(tmp_fast, **raw_for_cache)
                tmp_fast.replace(self.fast_cache_path)
            except Exception:
                pass

    def _tokenize(self, texts: Sequence[str]) -> np.ndarray:
        """Exact big_vision SigLIP 2 preprocessing: lower | gemma SP bos=no eos=sticky len=64."""
        arr = np.full((len(texts), SIGLIP2_TEXT_LEN), self.pad_id, dtype=np.int32)
        for i, raw in enumerate(texts):
            # Normalize whitespace and lowercase as recommended by Google Research SigLIP 2
            clean = " ".join(str(raw or "").lower().split())
            toks = list(self.sp.encode(clean, out_type=int))
            toks.append(self.eos_id)
            if len(toks) > SIGLIP2_TEXT_LEN:
                toks = toks[: SIGLIP2_TEXT_LEN - 1] + [self.eos_id]
            arr[i, : len(toks)] = toks
        return arr

    def _preprocess_image(self, img_or_bytes: bytes | Image.Image) -> np.ndarray:
        if isinstance(img_or_bytes, (bytes, bytearray, memoryview)):
            with Image.open(io.BytesIO(img_or_bytes)) as raw_im:
                im = raw_im.convert("RGB").resize(
                    (SIGLIP2_IMAGE_RES, SIGLIP2_IMAGE_RES), Image.Resampling.BILINEAR
                )
        else:
            im = img_or_bytes.convert("RGB").resize(
                (SIGLIP2_IMAGE_RES, SIGLIP2_IMAGE_RES), Image.Resampling.BILINEAR
            )
        arr = np.asarray(im, dtype=np.float32)
        return (arr / 127.5) - 1.0  # value_range(-1, 1)

    def embed_texts(self, texts: Sequence[str], *, batch_size: int = 32) -> np.ndarray:
        """Return (N, 768) float32 L2-normalized SigLIP 2 text embeddings."""
        if not texts:
            return np.zeros((0, SIGLIP2_DIM), dtype=np.float32)
        out_chunks: list[np.ndarray] = []
        for start in range(0, len(texts), batch_size):
            batch_txt = texts[start : start + batch_size]
            ids = self._tokenize(batch_txt)
            x = self.txt_emb_fp16[ids].astype(np.float32) + self.txt_pos_emb
            x = _run_encoder_blocks(x, self.txt_blocks)
            x = _layer_norm(x, self.txt_norm_s, self.txt_norm_b)
            # pool_type="last" (position -1 after bidirectional attention)
            pooled = x[:, -1, :] @ self.txt_head_w + self.txt_head_b
            out_chunks.append(_l2_norm_rows(pooled))
        return np.vstack(out_chunks)

    def embed_images(self, images: Sequence[bytes | Image.Image], *, batch_size: int = 16) -> np.ndarray:
        """Return (N, 768) float32 L2-normalized SigLIP 2 image embeddings."""
        if not images:
            return np.zeros((0, SIGLIP2_DIM), dtype=np.float32)
        grid = SIGLIP2_IMAGE_RES // SIGLIP2_PATCH_SIZE  # 14
        scale = 1.0 / math.sqrt(SIGLIP2_HEAD_DIM)
        out_chunks: list[np.ndarray] = []
        for start in range(0, len(images), batch_size):
            batch_raw = images[start : start + batch_size]
            imgs = np.stack([self._preprocess_image(im) for im in batch_raw], axis=0)  # (B, 224, 224, 3)
            bsz = imgs.shape[0]
            # Exact VALID 16x16 patch extraction matching nn.Conv(768, (16, 16), strides=(16, 16))
            patches = (
                imgs.reshape(bsz, grid, SIGLIP2_PATCH_SIZE, grid, SIGLIP2_PATCH_SIZE, 3)
                .transpose(0, 1, 3, 2, 4, 5)
                .reshape(bsz, grid * grid, SIGLIP2_PATCH_SIZE * SIGLIP2_PATCH_SIZE * 3)
            )
            x = patches @ self.img_patch_w + self.img_patch_b + self.img_pos_emb
            x = _run_encoder_blocks(x, self.img_blocks)
            x = _layer_norm(x, self.img_norm_s, self.img_norm_b)

            # MAPHead multihead attention pooling with learned probe
            k = (x @ self.map_k_w + self.map_k_b).reshape(
                bsz, grid * grid, SIGLIP2_NUM_HEADS, SIGLIP2_HEAD_DIM
            ).transpose(0, 2, 3, 1)
            v = (x @ self.map_v_w + self.map_v_b).reshape(
                bsz, grid * grid, SIGLIP2_NUM_HEADS, SIGLIP2_HEAD_DIM
            ).transpose(0, 2, 1, 3)
            attn = _softmax((self.map_probe_q @ k) * scale, axis=-1)  # (B, 12, 1, 196)
            pooled = (attn @ v).transpose(0, 2, 1, 3).reshape(bsz, 1, SIGLIP2_DIM)
            pooled = pooled @ self.map_o_w + self.map_o_b
            y = _layer_norm(pooled, self.map_ln_s, self.map_ln_b)
            h = _gelu_approx(y @ self.map_m0_w + self.map_m0_b)
            pooled = (pooled + (h @ self.map_m1_w + self.map_m1_b))[:, 0, :]
            out_chunks.append(_l2_norm_rows(pooled))
        return np.vstack(out_chunks)

    def embed_text(self, text: str) -> list[float]:
        return self.embed_texts([text], batch_size=1)[0].tolist()

    def embed_image(self, img_or_bytes: bytes | Image.Image) -> list[float]:
        return self.embed_images([img_or_bytes], batch_size=1)[0].tolist()

    def cross_modal_probs(self, image_vecs: np.ndarray, text_vecs: np.ndarray) -> np.ndarray:
        """Official SigLIP 2 sigmoid matching probabilities: sigmoid(exp(t) * (zimg @ ztxt.T) + b)."""
        logits = self.logit_scale * (image_vecs @ text_vecs.T) + self.logit_bias
        return 1.0 / (1.0 + np.exp(-np.clip(logits, -40.0, 40.0)))


def get_siglip2(models_dir: str | Path | None = None) -> SigLIP2Embedder:
    """Thread-safe lazy singleton for local 768-d Google SigLIP 2 B/16 224."""
    global _SINGLETON
    if _SINGLETON is not None:
        return _SINGLETON
    with _SINGLETON_LOCK:
        if _SINGLETON is None:
            _SINGLETON = SigLIP2Embedder(models_dir=models_dir, auto_download=True)
        return _SINGLETON
