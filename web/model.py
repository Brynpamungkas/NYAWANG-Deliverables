"""Original NYAWANG E7 architecture and offline, native-resolution inference.

Source: successful Kaggle Save Version 16, DinoSeg / predict_full_image.
No pretrained downloads, optimization, resizing, or replacement weights.
"""
from __future__ import annotations

import hashlib
import io
import json
import math
import os
import threading
import time
import warnings
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

import numpy as np
from PIL import Image, UnidentifiedImageError
import torch
from torch import nn
from torch.nn import functional as F

BASE_DIR = Path(__file__).resolve().parent
EXPECTED_SHA256 = "292e974b792cfd21ff815593bcfe69e5ed6ed74e4dcf46a298fb6310a08bf36b"
EXPECTED_SPLIT = "e9a9640696c09fd45e55c317397f850aaf3de9188ed51f36e32edb64ab04c1ed"
EXPECTED_ACTIVE = "22f7eda751b066cf9a0b01486f954244fe55fe95197418953007a6f66b058194"
CLASS_NAMES = ("bareland", "grass", "pavement", "road", "tree", "water", "cropland", "building")
CLASS_LABELS = ("Lahan terbuka", "Rumput", "Perkerasan", "Jalan", "Pohon", "Air", "Lahan pertanian", "Bangunan")
COLORS = np.array(
    [[180, 150, 110], [159, 196, 103], [191, 184, 174], [110, 110, 110],
     [37, 122, 70], [53, 146, 204], [226, 188, 78], [209, 82, 75]],
    dtype=np.uint8,
)
TILE_SIZE = 512
MAX_FILE_BYTES = 15 * 1024**2
MAX_IMAGE_PIXELS = 4_194_304
MAX_TOTAL_PIXELS = 8_388_608
MAX_TOTAL_BYTES = 40 * 1024**2
MAX_FILES = 8
MAX_SIDE = 4096
MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)
ALLOWED_FORMATS = {"PNG", "JPEG", "TIFF"}


class ImageValidationError(ValueError):
    """Invalid or unsafe user image, suitable for a concise UI message."""


class CheckpointError(RuntimeError):
    """Missing, unverified, or incompatible original checkpoint."""


def checkpoint_path() -> Path:
    return Path(os.environ.get("NYAWANG_CHECKPOINT", BASE_DIR / "checkpoints/E7_full_best.pt")).expanduser().resolve()


def file_sha256(path: Path) -> str:
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def decode_image(data: bytes) -> np.ndarray:
    """Decode one 8-bit RGB image, preserving its pixel grid and orientation."""
    if not data:
        raise ImageValidationError("Berkas kosong.")
    if len(data) > MAX_FILE_BYTES:
        raise ImageValidationError("Ukuran berkas melebihi 15 MiB.")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data)) as image:
                if image.format not in ALLOWED_FORMATS:
                    raise ImageValidationError("Gunakan berkas PNG, JPEG, atau TIFF yang valid.")
                width, height = image.size
                if width < 1 or height < 1 or width * height > MAX_IMAGE_PIXELS or max(width, height) > MAX_SIDE:
                    raise ImageValidationError("Batas per citra: 4.194.304 piksel dan sisi maksimum 4.096 piksel.")
                if getattr(image, "n_frames", 1) != 1:
                    raise ImageValidationError("TIFF/PNG multi-frame tidak didukung. Pilih satu citra RGB.")
                if image.mode not in ("RGB", "RGBA", "P"):
                    raise ImageValidationError("Citra harus RGB 8-bit, bukan grayscale, multispektral, atau 16-bit.")
                image.verify()
            with Image.open(io.BytesIO(data)) as image:
                if image.mode in ("RGBA", "P") and np.any(np.asarray(image.convert("RGBA"))[:, :, 3] != 255):
                    raise ImageValidationError("Citra transparan/no-data belum didukung. Gunakan RGB dengan piksel valid.")
                rgb = np.asarray(image.convert("RGB"), dtype=np.uint8).copy()
        if rgb.shape != (height, width, 3):
            raise ImageValidationError("Dimensi RGB tidak konsisten.")
        return rgb
    except ImageValidationError:
        raise
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError,
            Image.DecompressionBombWarning, SyntaxError) as error:
        raise ImageValidationError("Berkas gambar rusak atau tidak dapat dibaca sebagai RGB.") from error


class DinoSeg(nn.Module):
    """Unchanged original convolutional decoder and blocks 3/6/9/12 fusion."""

    def __init__(self, base: nn.Module, n_classes: int = 8, fusion: bool = True):
        super().__init__()
        self.backbone = base
        self.fusion = fusion
        hidden = base.config.hidden_size
        self.layers = [3, 6, 9, 12] if fusion else [base.config.num_hidden_layers]
        self.projections = nn.ModuleList([
            nn.Sequential(nn.LayerNorm(hidden), nn.Linear(hidden, 96)) for _ in self.layers
        ])
        self.decoder = nn.Sequential(
            nn.Conv2d(96 * len(self.layers), 192, 3, padding=1), nn.GroupNorm(12, 192), nn.GELU(),
            nn.Conv2d(192, 128, 3, padding=1), nn.GroupNorm(8, 128), nn.GELU(),
            nn.Upsample(scale_factor=2, mode="bilinear", align_corners=False),
            nn.Conv2d(128, 64, 3, padding=1), nn.GroupNorm(8, 64), nn.GELU(),
            nn.Conv2d(64, n_classes, 1),
        )

    def train(self, mode: bool = True):
        super().train(mode)
        self.backbone.eval()
        return self

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        batch, _, height, width = x.shape
        ph, pw = height // self.backbone.config.patch_size, width // self.backbone.config.patch_size
        with torch.set_grad_enabled(torch.is_grad_enabled() and any(p.requires_grad for p in self.backbone.parameters())):
            out = self.backbone(pixel_values=x, output_hidden_states=self.fusion, return_dict=True)
        prefix = 1 + self.backbone.config.num_register_tokens
        if self.fusion:
            if len(out.hidden_states) != self.backbone.config.num_hidden_layers + 1:
                raise RuntimeError("Jumlah hidden states backbone tidak cocok.")
            sequences = [
                out.hidden_states[i] if i != self.backbone.config.num_hidden_layers else out.last_hidden_state
                for i in self.layers
            ]
        else:
            sequences = [out.last_hidden_state]
        features = []
        for sequence, projection in zip(sequences, self.projections):
            tokens = sequence[:, prefix:, :]
            if tokens.shape[1] != ph * pw:
                raise RuntimeError("Grid token DINOv3 tidak cocok dengan tile.")
            features.append(projection(tokens).transpose(1, 2).reshape(batch, -1, ph, pw))
        return F.interpolate(self.decoder(torch.cat(features, dim=1)), size=(height, width),
                             mode="bilinear", align_corners=False)


@dataclass
class SegmentationResult:
    mask: np.ndarray
    confidence: np.ndarray
    entropy: np.ndarray
    fractions: np.ndarray
    elapsed_seconds: float
    tiles: int

    @property
    def built_up_fraction(self) -> float:
        return float(self.fractions[[2, 3, 7]].sum())


@dataclass
class ModelRunner:
    net: DinoSeg
    device: str
    metadata: dict
    lock: threading.Lock = field(default_factory=threading.Lock)

    def predict(self, rgb: np.ndarray, progress: Callable[[int, int], None] | None = None) -> SegmentationResult:
        if rgb.dtype != np.uint8 or rgb.ndim != 3 or rgb.shape[2] != 3:
            raise ImageValidationError("Inference memerlukan array RGB uint8.")
        height, width = rgb.shape[:2]
        if height < 1 or width < 1 or height * width > MAX_IMAGE_PIXELS or max(height, width) > MAX_SIDE:
            raise ImageValidationError("Citra di luar batas ukuran inference.")
        mask = np.empty((height, width), dtype=np.uint8)
        confidence = np.empty((height, width), dtype=np.float32)
        entropy = np.empty((height, width), dtype=np.float32)
        total = math.ceil(height / TILE_SIZE) * math.ceil(width / TILE_SIZE)
        done = 0
        started = time.perf_counter()
        # The model is shared across sessions; images/results never are. Serialize GPU forwards.
        with self.lock, torch.inference_mode():
            for top in range(0, height, TILE_SIZE):
                for left in range(0, width, TILE_SIZE):
                    tile = rgb[top:top + TILE_SIZE, left:left + TILE_SIZE]
                    hh, ww = tile.shape[:2]
                    tile = np.pad(tile, ((0, TILE_SIZE - hh), (0, TILE_SIZE - ww), (0, 0)), mode="edge")
                    normalized = (tile.astype(np.float32) / 255.0 - MEAN) / STD
                    tensor = torch.from_numpy(np.ascontiguousarray(normalized.transpose(2, 0, 1)))[None]
                    with torch.autocast("cuda", dtype=torch.float16, enabled=self.device == "cuda"):
                        probabilities = self.net(tensor.to(self.device)).float().softmax(1)[0]
                    cf, prediction = probabilities.max(0)
                    uncertainty = -(probabilities * probabilities.clamp_min(1e-8).log()).sum(0) / math.log(8)
                    mask[top:top + hh, left:left + ww] = prediction[:hh, :ww].cpu().numpy()
                    confidence[top:top + hh, left:left + ww] = cf[:hh, :ww].cpu().numpy()
                    entropy[top:top + hh, left:left + ww] = uncertainty[:hh, :ww].cpu().numpy()
                    done += 1
                    if progress:
                        progress(done, total)
        confidence = np.clip(confidence, 0, 1)
        entropy = np.clip(entropy, 0, 1)
        fractions = np.bincount(mask.ravel(), minlength=8).astype(np.float64) / (height * width)
        return SegmentationResult(mask, confidence, entropy, fractions, time.perf_counter() - started, total)


def load_runner(path: Path | str | None = None, device: str | None = None) -> ModelRunner:
    """Hash first, then restricted deserialization and strict complete state loading."""
    from transformers import AutoModel, DINOv3ViTConfig

    path = Path(path) if path is not None else checkpoint_path()
    if not path.is_file():
        raise CheckpointError(f"Checkpoint asli belum tersedia: {path}. Atur NYAWANG_CHECKPOINT atau salin E7_full_best.pt.")
    requested_device = device or ("cuda" if torch.cuda.is_available() else "cpu")
    if requested_device not in ("cuda", "cpu"):
        raise CheckpointError("Perangkat harus cpu atau cuda.")
    if requested_device == "cuda" and not torch.cuda.is_available():
        raise CheckpointError("CUDA diminta tetapi tidak tersedia. Pilih CPU.")
    threads = max(1, min(8, int(os.environ.get("NYAWANG_CPU_THREADS", "4"))))
    torch.set_num_threads(threads)
    torch.backends.cudnn.benchmark = False
    try:
        # Keep the verified file descriptor open through load (avoid a path-replacement race).
        with path.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
            if digest != EXPECTED_SHA256:
                raise CheckpointError("SHA-256 checkpoint tidak cocok dengan E7 asli. Loading dibatalkan.")
            stream.seek(0)
            state = torch.load(stream, map_location="cpu", weights_only=True)
        cfg = state["config"]
        if not (
            cfg["experiment"] == "E7_full" and state["best_epoch"] == 11
            and math.isclose(state["best_val_mIoU"], 0.6527867789164161, rel_tol=0, abs_tol=1e-14)
            and tuple(cfg["classes"]) == CLASS_NAMES and cfg["crop"] == TILE_SIZE
            and cfg["split"] == EXPECTED_SPLIT and cfg["active"] == EXPECTED_ACTIVE
            and cfg["quick"] is False
        ):
            raise CheckpointError("Metadata checkpoint bukan eksperimen E7 full yang telah diverifikasi.")
        config_document = json.loads((BASE_DIR / "dinov3_backbone_config.json").read_text())
        backbone_config = DINOv3ViTConfig(**config_document["configuration"])
        net = DinoSeg(AutoModel.from_config(backbone_config, attn_implementation="sdpa"))
        loaded = net.load_state_dict(state["model"], strict=True)
        if loaded.missing_keys or loaded.unexpected_keys:
            raise CheckpointError("State dict tidak lengkap.")
        if not all(torch.isfinite(weight).all().item() for weight in state["model"].values()):
            raise CheckpointError("Checkpoint berisi bobot non-finite.")
        metadata = {"experiment": cfg["experiment"], "best_epoch": state["best_epoch"],
                    "validation_mIoU": state["best_val_mIoU"], "sha256": digest,
                    "source_version": 12, "weights_only": True, "strict": True}
        del state
        net.requires_grad_(False)
        net.to(requested_device).eval()
        return ModelRunner(net, requested_device, metadata)
    except CheckpointError:
        raise
    except (KeyError, ValueError, RuntimeError, OSError) as error:
        raise CheckpointError(f"Model asli gagal dimuat ({type(error).__name__}). Periksa dependency dan konfigurasi terverifikasi.") from error
