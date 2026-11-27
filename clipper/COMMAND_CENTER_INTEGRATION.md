# WISE² Clipper ↔ Command Center Integration

## Overview
The Clipper service integrates with the existing Command Center infrastructure to expose clip management via the status server.

## Setup

### 1. Install Dependencies
```bash
cd /home/dwise/wise2-mobile/clipper
pip install -r requirements.txt
```

### 2. Install Systemd Service
```bash
sudo cp wise2-clipper.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable wise2-clipper
sudo systemctl start wise2-clipper
```

### 3. Command Center Integration
Add this route to `/home/dwise/wise2-linux/command-center/server.py` to proxy clipper:

```python
# In the HTTP handler class, add this route:
if path.startswith("/api/clipper"):
    # Proxy to clipper service
    import requests
    try:
        resp = requests.get(f"http://127.0.0.1:3011{path}?{query}", timeout=5)
        self._respond(resp.status_code, resp.json())
    except:
        self._respond(503, {"error": "Clipper unavailable"})
    return
```

### 4. Add Clipper to Status Dashboard
Update the status collector in `server.py`:

```python
# In collect_status(), add:
def have_clipper():
    try:
        import requests
        resp = requests.get("http://127.0.0.1:3011/api/clipper/health", timeout=2)
        return resp.status_code == 200
    except:
        return False

# Then in the return dict:
return {
    ...,
    "clipper": {"enabled": have_clipper(), "url": "/api/clipper"}
}
```

## API Endpoints

### Service Health
```
GET /api/clipper/health
```

### List Jobs
```
GET /api/clipper/jobs?status=pending&limit=50
```

### Create Job
```
POST /api/clipper/jobs
{
  "source_file": "/path/to/video.mp4",
  "source_url": "https://...",
  "aspect_ratio": "9:16",
  "quality": "1080p"
}
```

### Get Job Detail
```
GET /api/clipper/jobs/{job_id}
```

### Delete Job
```
DELETE /api/clipper/jobs/{job_id}
```

## Dashboard

The Clipper dashboard is available at:
```
http://127.0.0.1:3010/clipper  (via Command Center proxy)
http://127.0.0.1:3011/clipper  (direct)
```

## Monitoring

Check service status:
```bash
systemctl status wise2-clipper
journalctl -u wise2-clipper -f
```

## Architecture

```
┌──────────────────────────────────────────────────────┐
│          GitHub Actions Runner (Surface)             │
│                                                       │
│  ┌────────────────────────────────────────────┐     │
│  │  WISE² Command Center (port 3010)         │     │
│  │  - Status dashboard                        │     │
│  │  - Service proxy (← /api/*)                │     │
│  └────────────────────────────────────────────┘     │
│           │                      │                   │
│           ↓                      ↓                   │
│  ┌─────────────────┐  ┌──────────────────────────┐ │
│  │ Hermes (3012)   │  │ Clipper Service (3011)  │ │
│  │ - Orchestration │  │ - Job API               │ │
│  │ - Knowledge     │  │ - Worker pool           │ │
│  │ - LLM access    │  │ - FFmpeg processing     │ │
│  └─────────────────┘  └──────────────────────────┘ │
│                              │                      │
│                              ↓                      │
│                  ┌─────────────────────┐           │
│                  │  Job Database       │           │
│                  │  (SQLite)           │           │
│                  │  /wise2-mobile/     │           │
│                  │  clips/clipper.db   │           │
│                  └─────────────────────┘           │
│                              │                      │
│                              ↓                      │
│                  ┌─────────────────────┐           │
│                  │  Output Storage     │           │
│                  │  - Clips            │           │
│                  │ - Thumbnails        │           │
│                  │ - Metadata          │           │
│                  └─────────────────────┘           │
└──────────────────────────────────────────────────────┘
            │
            └─→ [GPU Nodes via Tailscale] (future)
```

## Features Enabled

- ✅ Highlight detection (scene analysis)
- ✅ Transcription support (Whisper)
- ✅ Caption generation
- ✅ Thumbnail generation
- ✅ Aspect ratio conversion (9:16, 16:9, 1:1, 4:5)
- ✅ Quality presets (720p, 1080p, 4K)
- ✅ Batch processing via worker pool
- ✅ Hermes orchestration integration
- ⏳ GPU rendering distribution (Tailscale)
- ⏳ Platform API integrations (Facebook, TikTok, YouTube)

## Configuration

Edit `/home/dwise/wise2-mobile/clipper/config.py`:

```python
# Features toggle
FEATURES = {
    "highlight_detection": True,
    "transcription": True,
    "caption_generation": True,
    ...
}

# GPU node configuration
GPU_NODES = [
    {"name": "gpu-node-1", "tailscale_ip": "100.x.x.x", "port": 3011},
]
```

## Next Steps

1. ✅ Local video processing (FFmpeg)
2. ✅ Job queue & persistence
3. ✅ Hermes integration
4. ⏳ File upload support
5. ⏳ YouTube/social media platform support
6. ⏳ GPU-accelerated rendering
7. ⏳ Advanced scene detection (PySceneDetect)
8. ⏳ Speaker identification
9. ⏳ Profanity filtering
10. ⏳ Automated publishing
