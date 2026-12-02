#!/usr/bin/env python3
"""WISE² Clipper Configuration — paths, services, auth."""

import os
from pathlib import Path

# Root directories (override WISE2_DATA_ROOT on the server if not using repo-adjacent layout)
WISE2_ROOT = Path(os.environ.get("WISE2_ROOT", "/opt/wise2"))
CLIPPER_ROOT = Path(__file__).resolve().parent
WISE2_DATA_ROOT = Path(
    os.environ.get("WISE2_DATA_ROOT", str(CLIPPER_ROOT.parent))
).expanduser()
CLIPS_DIR = WISE2_DATA_ROOT / "clips"
MEDIA_DIR = WISE2_DATA_ROOT / "media"
MODELS_DIR = WISE2_DATA_ROOT / "models"
LOGS_DIR = WISE2_DATA_ROOT / "logs"

# Create directories
for d in [CLIPS_DIR, MEDIA_DIR, MODELS_DIR, LOGS_DIR]:
    d.mkdir(parents=True, exist_ok=True)

# Service configuration
CLIPPER_PORT = int(os.environ.get("CLIPPER_PORT", "3011"))
CLIPPER_HOST = os.environ.get("CLIPPER_HOST", "0.0.0.0")  # Public on all interfaces

# Hermes integration (orchestration)
HERMES_HOST = os.environ.get("HERMES_HOST", "127.0.0.1")
HERMES_PORT = int(os.environ.get("HERMES_PORT", "3012"))
HERMES_BASE_URL = f"http://{HERMES_HOST}:{HERMES_PORT}"
HERMES_JWT = os.environ.get("HERMES_JWT", "")  # Set at runtime from Command Center

# Database
DATABASE_PATH = CLIPS_DIR / "clipper.db"

# FFmpeg configuration
FFMPEG_BIN = os.environ.get("FFMPEG_BIN", "ffmpeg")
FFPROBE_BIN = os.environ.get("FFPROBE_BIN", "ffprobe")

# Audio/transcription
WHISPER_MODEL = os.environ.get("WHISPER_MODEL", "base")  # tiny, base, small, medium, large
WHISPER_DEVICE = os.environ.get("WHISPER_DEVICE", "cpu")  # cpu or cuda

# Output formats
SUPPORTED_FORMATS = {
    "9:16": (1080, 1920),   # Shorts, Reels (vertical)
    "16:9": (1920, 1080),   # YouTube (horizontal)
    "1:1": (1080, 1080),    # Instagram Feed
    "4:5": (1080, 1350),    # Instagram Stories
}

# Default quality
DEFAULT_QUALITY = "1080p"
QUALITY_PRESETS = {
    "720p": {"crf": 20, "maxrate": "5000k"},
    "1080p": {"crf": 18, "maxrate": "8000k"},
    "4k": {"crf": 16, "maxrate": "15000k"},
}

# Features
FEATURES = {
    "highlight_detection": True,
    "scene_detection": True,
    "transcription": True,
    "speaker_detection": False,  # Requires diarization model
    "caption_generation": True,
    "face_tracking": False,  # Requires YOLO + tracking
    "profanity_filter": False,
    "audio_normalization": True,
    "thumbnail_generation": True,
    "batch_processing": True,
    "duplicate_detection": True,
}

# Platform integrations (future)
PLATFORM_APIS = {
    "facebook": {"enabled": False, "app_id": ""},
    "instagram": {"enabled": False, "app_id": ""},
    "tiktok": {"enabled": False, "access_token": ""},
    "youtube": {"enabled": False, "api_key": ""},
    "twitch": {"enabled": False, "client_id": ""},
}

# Distributed rendering (GPU nodes via Tailscale)
GPU_NODES = [
    # {"name": "gpu-node-1", "tailscale_ip": "100.x.x.x", "port": 3011},
]

# Safety: no arbitrary command execution
# Only these tools can be called from HTTP requests
ALLOWED_TOOLS = {
    "ffmpeg": FFMPEG_BIN,
    "ffprobe": FFPROBE_BIN,
}
