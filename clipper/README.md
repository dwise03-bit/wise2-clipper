# WISE² Clipper Engine

**Intelligent, local-first content clipping pipeline** for the WISE² Surface node.

```
  ╔═══════════════════════════════════════════════════════════╗
  ║                   WISE² CLIPPER v0.1                     ║
  ║      Automated Video Clipping with AI Analysis           ║
  ╚═══════════════════════════════════════════════════════════╝
```

## What It Does

Clipper transforms long-form video into short-form clips optimized for social platforms:

- **Input:** Local video files, URLs, or platform links
- **Analysis:** Automatic highlight detection, scene analysis, transcription
- **Processing:** Smart reframing for 9:16, 16:9, 1:1, 4:5 formats
- **Output:** Optimized clips with captions, thumbnails, metadata
- **Distribution:** Integrated with Hermes orchestration, Tailscale GPU nodes

### Supported Platforms (Future)
- Facebook Reels
- Instagram Reels
- TikTok
- YouTube Shorts
- Twitch VODs
- Podcasts

## Quick Start

### 1. Install

```bash
cd clipper   # or your deploy path, e.g. ~/wise2-mobile/clipper
pip install -r requirements.txt
```

Optional data layout (defaults to parent of `clipper/`):

```bash
export WISE2_DATA_ROOT=~/wise2-mobile   # clips/, media/, models/, logs/ live here
```

### 2. Verify FFmpeg

```bash
ffmpeg -version
ffprobe -version
```

If not installed:
```bash
sudo apt-get install ffmpeg
```

### 3. Run Service

```bash
python3 main.py
```

You'll see:
```
╔══════════════════════════════════════════════════════════════╗
║                  WISE² CLIPPER ENGINE v0.1.0                ║
║           Intelligent Content Clipping Pipeline             ║
╚══════════════════════════════════════════════════════════════╝

[WORKER] Started
[CLIPPER] Service listening on http://127.0.0.1:3011
[CLIPPER] Database: <WISE2_DATA_ROOT>/clips/clipper.db
[CLIPPER] Features: highlight_detection, transcription, caption_generation, ...
```

### 4. Access Dashboard

Open **http://localhost:3011** (or **http://127.0.0.1:3010/clipper** via Command Center proxy)

## Usage

### Via Dashboard

1. **Select video:** Upload a file or enter a URL
2. **Choose format:** 9:16 (Shorts), 16:9 (YouTube), 1:1 (Feed), 4:5 (Stories)
3. **Set quality:** 720p, 1080p, or 4K
4. **Submit:** Clip starts processing immediately
5. **Monitor:** Watch progress in real-time
6. **Download:** Grab the processed clip with thumbnail

### Via API

```bash
# Submit a clip
curl -X POST http://localhost:3011/api/clipper/jobs \
  -H "Content-Type: application/json" \
  -d '{
    "source_file": "/path/to/video.mp4",
    "aspect_ratio": "9:16",
    "quality": "1080p"
  }'

# List jobs
curl http://localhost:3011/api/clipper/jobs

# Get job detail
curl http://localhost:3011/api/clipper/jobs/{job_id}

# Service health
curl http://localhost:3011/api/clipper/health
```

## Architecture

### Three-Layer Design

```
┌─────────────────────┐
│  Web Dashboard      │  User interface
│  /static/index.html │  Job submission & monitoring
└──────────┬──────────┘
           │
      HTTP (port 3011)
           │
      ┌────▼─────────────────┐
      │  Service (service.py)│  API endpoint
      │  - Job management    │  - REST routes
      │  - WebUI proxy       │  - Hermes integration
      └────┬─────────────────┘
           │
      ┌────┴──────────────────┐
      │                       │
  ┌───▼──────────┐     ┌──────▼──────────┐
  │ Database     │     │ Worker Pool     │
  │ (SQLite)     │     │ (async threads) │
  │ - Job queue  │     │ - Processing    │
  │ - History    │     │ - FFmpeg        │
  └──────────────┘     │ - Whisper       │
                       └─────────────────┘
                              │
                    ┌─────────┴──────────┐
                    │                    │
              ┌─────▼────┐         ┌────▼────────┐
              │ FFmpeg   │         │ Whisper AI  │
              │ Encoding │         │ Transcribe  │
              │ Render   │         │ Captions    │
              └──────────┘         └─────────────┘
                    │                    │
              ┌─────▼─────────────────────▼────┐
              │  Output Storage                │
              │  /wise2-mobile/clips/          │
              │  - {job_id}.mp4                │
              │  - {job_id}_thumb.jpg          │
              │  - {job_id}.json (metadata)    │
              └────────────────────────────────┘
```

### Integration Points

- **Hermes:** Job orchestration, metadata storage
- **Command Center:** Service status, dashboard proxy
- **Tailscale:** GPU node distribution (future)
- **GitHub Actions:** Trigger from workflows

## Configuration

### Enable/Disable Features

Edit `config.py`:

```python
FEATURES = {
    "highlight_detection": True,     # Scene analysis
    "scene_detection": True,         # Shot cuts
    "transcription": True,           # Whisper
    "speaker_detection": False,      # Requires model
    "caption_generation": True,      # Auto captions
    "face_tracking": False,          # YOLO tracking
    "profanity_filter": False,       # Content safety
    "audio_normalization": True,     # Loudness balance
    "thumbnail_generation": True,    # Cover image
    "batch_processing": True,        # Queue support
    "duplicate_detection": True,     # Avoid re-clips
}
```

### Quality Presets

```python
QUALITY_PRESETS = {
    "720p": {"crf": 20, "maxrate": "5000k"},   # Fast, smaller file
    "1080p": {"crf": 18, "maxrate": "8000k"},  # Balanced
    "4k": {"crf": 16, "maxrate": "15000k"},    # Best quality
}
```

### GPU Nodes (Future)

```python
GPU_NODES = [
    {"name": "gpu-node-1", "tailscale_ip": "100.x.x.x", "port": 3011},
    {"name": "gpu-node-2", "tailscale_ip": "100.y.y.y", "port": 3011},
]
```

## Database

SQLite schema: `/home/dwise/wise2-mobile/clips/clipper.db`

### Tables

**clip_jobs:**
- `id` - UUID job identifier
- `source_url`, `source_file` - Input location
- `status` - pending|uploading|analyzing|processing|rendering|completed|failed
- `progress` - 0-100%
- `aspect_ratio` - 9:16, 16:9, 1:1, 4:5
- `quality` - 720p, 1080p, 4k
- `output_path` - Generated clip location
- `metadata` - JSON (transcription, captions, etc.)

**clip_history:**
- Action audit log (created, started, completed, failed, etc.)

## Monitoring

### Logs

```bash
# Real-time service logs
journalctl -u wise2-clipper -f

# Check status
systemctl status wise2-clipper

# Manual run (debug)
cd /home/dwise/wise2-mobile/clipper
python3 main.py
```

### Database Queries

```bash
# List recent jobs
sqlite3 /home/dwise/wise2-mobile/clips/clipper.db \
  "SELECT id, status, progress FROM clip_jobs ORDER BY created_at DESC LIMIT 10;"

# Count by status
sqlite3 /home/dwise/wise2-mobile/clips/clipper.db \
  "SELECT status, COUNT(*) FROM clip_jobs GROUP BY status;"
```

## Roadmap

### Phase 1 (Current) ✅
- [x] Local video clipping
- [x] Format conversion (aspect ratios)
- [x] Whisper transcription
- [x] Job queue & persistence
- [x] HTTP API
- [x] Web dashboard
- [x] Hermes integration

### Phase 2 (Near-term) 📅
- [ ] File upload support
- [ ] Advanced highlight detection (PySceneDetect)
- [ ] YouTube/Shorts ingestion
- [ ] Automated thumbnail selection
- [ ] Profanity filtering
- [ ] Batch job submission

### Phase 3 (Medium-term) 🔮
- [ ] GPU-accelerated rendering (NVENC)
- [ ] TikTok/Instagram API integration
- [ ] Speaker identification (diarization)
- [ ] Face detection & reframing
- [ ] Custom branding/watermarks
- [ ] Publishing automation

### Phase 4 (Future) 🚀
- [ ] Facebook Reels API
- [ ] Twitch VOD integration
- [ ] Podcast clip extraction
- [ ] Music video templates
- [ ] Multi-language support
- [ ] DRM-aware content handling

## Troubleshooting

### FFmpeg Not Found
```bash
which ffmpeg
which ffprobe
```

Install: `sudo apt-get install ffmpeg`

### Database Locked
```bash
# Close any open connections
# Delete lock file if stuck
rm -f /home/dwise/wise2-mobile/clips/clipper.db-shm
```

### Worker Not Processing
```bash
# Check logs
journalctl -u wise2-clipper -f

# Verify database
sqlite3 /home/dwise/wise2-mobile/clips/clipper.db ".tables"
```

### Hermes Not Reachable
```bash
# Check Hermes service
curl http://127.0.0.1:3012/api/health

# Check configuration
grep HERMES /home/dwise/wise2-mobile/clipper/config.py
```

## Contributing

Report issues or suggest features via the WISE² project tracker.

---

**WISE² Clipper** — Turning long-form content into viral clips, automatically.
