# WISE² Clipper — Deployment Guide

## Prerequisites

- Python 3.8+
- FFmpeg + ffprobe
- Git
- Systemd (for service installation)

## Installation Steps

### 1. Install System Dependencies

```bash
sudo apt-get update
sudo apt-get install -y \
  python3 \
  python3-pip \
  python3-dev \
  ffmpeg \
  git
```

### 2. Install Clipper

```bash
cd /home/dwise/wise2-mobile/clipper
bash setup.sh
```

This will:
- ✓ Verify Python 3.8+
- ✓ Verify FFmpeg installation
- ✓ Create required directories
- ✓ Install Python dependencies
- ✓ Initialize SQLite database
- ✓ Optionally install systemd service

### 3. Verify Installation

```bash
cd /home/dwise/wise2-mobile/clipper
python3 test.py
```

Expected output:
```
✓ ALL TESTS PASSED (8/8)

Next steps:
  1. pip install -r requirements.txt
  2. python3 main.py
  3. Open http://localhost:3011
```

## Running Clipper

### Option A: Direct Execution (Development)

```bash
cd /home/dwise/wise2-mobile/clipper
python3 main.py
```

The service will start on **http://127.0.0.1:3011**

### Option B: Systemd Service (Production)

```bash
# Install service
sudo cp wise2-clipper.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable wise2-clipper

# Start
sudo systemctl start wise2-clipper

# Check status
sudo systemctl status wise2-clipper

# View logs
sudo journalctl -u wise2-clipper -f
```

### Option C: Docker (Future)

```dockerfile
FROM python:3.11-slim

WORKDIR /app
COPY requirements.txt .
RUN apt-get update && apt-get install -y ffmpeg && \
    pip install -r requirements.txt

COPY . .
EXPOSE 3011
CMD ["python3", "main.py"]
```

Build & run:
```bash
docker build -t wise2-clipper .
docker run -p 3011:3011 -v /home/dwise/wise2-mobile:/wise2-mobile wise2-clipper
```

## Integration with Command Center

Add this to `/home/dwise/wise2-linux/command-center/server.py`:

### 1. Add Clipper Status Collector

```python
def have_clipper():
    try:
        import requests
        resp = requests.get("http://127.0.0.1:3011/api/clipper/health", timeout=2)
        if resp.status_code == 200:
            data = resp.json()
            return {
                "status": "ok",
                "url": "/clipper",
                "features": len([f for f, v in data.get("features", {}).items() if v])
            }
    except:
        pass
    return None

# In collect_status() return dict:
return {
    ...,
    "services": {
        ...,
        "clipper": have_clipper(),
        ...
    }
}
```

### 2. Add Clipper Proxy Route

```python
# In do_GET/do_POST:
if req.url.startswith("/api/clipper"):
    import requests
    try:
        url = f"http://127.0.0.1:3011{req.url}"
        if req.method == "GET":
            resp = requests.get(url, timeout=10)
        else:
            # Forward POST/DELETE etc
            body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
            resp = requests.request(req.method, url, data=body, timeout=10)
        
        self.send_response(resp.status_code)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(resp.content)
    except Exception as e:
        self._respond(503, {"error": f"Clipper unavailable: {e}"})
    return
```

### 3. Update Dashboard

Add to Command Center dashboard HTML:

```html
<div class="service-card">
    <h3>Clipper</h3>
    <p id="clipper-status">Loading...</p>
    <a href="/clipper" class="btn">Open Dashboard</a>
</div>

<script>
fetch('/api/status')
    .then(r => r.json())
    .then(data => {
        const status = data.services?.clipper;
        document.getElementById('clipper-status').textContent = 
            status ? `✓ ${status.features} features enabled` : '⚠ Offline';
    });
</script>
```

## Configuration

### Feature Toggle

Edit `config.py`:

```python
# Enable/disable specific features
FEATURES = {
    "highlight_detection": True,
    "scene_detection": True,
    "transcription": True,
    "speaker_detection": False,  # Requires additional model
    "caption_generation": True,
    "face_tracking": False,      # Requires YOLO
    "profanity_filter": False,
    "audio_normalization": True,
    "thumbnail_generation": True,
    "batch_processing": True,
    "duplicate_detection": True,
}

# Quality presets
QUALITY_PRESETS = {
    "720p": {"crf": 20, "maxrate": "5000k"},
    "1080p": {"crf": 18, "maxrate": "8000k"},
    "4k": {"crf": 16, "maxrate": "15000k"},
}

# Transcription model
WHISPER_MODEL = "base"  # tiny, base, small, medium, large
WHISPER_DEVICE = "cpu"  # cpu or cuda
```

### GPU Node Setup (Future)

For distributed rendering via Tailscale:

```python
GPU_NODES = [
    {
        "name": "gpu-1",
        "tailscale_ip": "100.x.x.x",
        "port": 3011,
        "gpu": "cuda:0",
        "max_jobs": 4
    },
    # Add more nodes...
]
```

## Database Maintenance

### Backup

```bash
# Backup clipper database
cp /home/dwise/wise2-mobile/clips/clipper.db \
   /home/dwise/wise2-mobile/clips/clipper.db.backup.$(date +%s)
```

### Cleanup Old Jobs

```bash
sqlite3 /home/dwise/wise2-mobile/clips/clipper.db << EOF
-- Delete jobs older than 30 days
DELETE FROM clip_jobs 
WHERE created_at < datetime('now', '-30 days');

-- Delete orphaned history
DELETE FROM clip_history 
WHERE job_id NOT IN (SELECT id FROM clip_jobs);
EOF
```

### Reset Database

```bash
# CAREFUL: This deletes all jobs
rm /home/dwise/wise2-mobile/clips/clipper.db
python3 -c "from db import ClipperDB; ClipperDB()"
```

## Monitoring

### Real-time Logs

```bash
# Service logs
journalctl -u wise2-clipper -f

# Or if running in foreground
# Check console output
```

### Database Status

```bash
# Job count by status
sqlite3 /home/dwise/wise2-mobile/clips/clipper.db << EOF
SELECT status, COUNT(*) as count FROM clip_jobs GROUP BY status;
EOF

# Average processing time
sqlite3 /home/dwise/wise2-mobile/clips/clipper.db << EOF
SELECT 
    AVG(julianday(updated_at) - julianday(created_at)) * 1440 as avg_minutes,
    MIN(julianday(updated_at) - julianday(created_at)) * 1440 as min_minutes,
    MAX(julianday(updated_at) - julianday(created_at)) * 1440 as max_minutes
FROM clip_jobs WHERE status = 'completed';
EOF
```

### API Health Check

```bash
curl -s http://127.0.0.1:3011/api/clipper/health | jq .
```

## Troubleshooting

### Service Won't Start

```bash
# Check if port is in use
sudo lsof -i :3011

# Check service status
systemctl status wise2-clipper
journalctl -u wise2-clipper -n 50

# Try running directly
cd /home/dwise/wise2-mobile/clipper
python3 main.py
```

### Database Locked

```bash
# Check if another process holds lock
lsof | grep clipper.db

# Remove lock files if stuck
rm /home/dwise/wise2-mobile/clips/clipper.db-shm
rm /home/dwise/wise2-mobile/clips/clipper.db-wal
```

### Processing Hangs

```bash
# Check worker thread
ps aux | grep clipper

# Check resource usage
top -p $(pgrep -f "python3 main.py")

# Restart service
systemctl restart wise2-clipper
```

### Hermes Not Connecting

```bash
# Check if Hermes is running
curl http://127.0.0.1:3012/api/health

# Update Hermes config
grep HERMES /home/dwise/wise2-mobile/clipper/config.py

# Test connection
python3 -c "from hermes_client import HermesClient; h = HermesClient(); print(h.health_check())"
```

## Performance Tuning

### Faster Processing

```python
# In config.py
QUALITY_PRESETS = {
    "720p": {"crf": 22, "maxrate": "2500k"},  # Faster, smaller
}

# Use faster preset
FFmpeg_PRESET = "ultrafast"  # ultrafast, superfast, veryfast, faster, fast, medium, slow
```

### More Parallel Jobs

```python
# Increase worker threads
WORKER_THREADS = 4  # Default: 1 (can increase based on CPU cores)
```

### Memory Management

```python
# Limit concurrent jobs
MAX_CONCURRENT_JOBS = 2
MAX_MEMORY_GB = 4

# Monitor:
# free -h (system RAM)
# df -h /home/dwise (storage)
```

## Security

### API Authentication (Future)

Currently, the clipper is bound to `127.0.0.1` only (loopback). For external access:

```python
# Add JWT authentication
REQUIRE_AUTH = True
JWT_SECRET = os.environ.get("CLIPPER_JWT_SECRET")
```

### Rate Limiting

```python
RATE_LIMIT = 100  # jobs per hour
RATE_LIMIT_WINDOW = 3600  # seconds
```

## Backup & Recovery

### Full Backup

```bash
#!/bin/bash
BACKUP_DIR="/home/dwise/backups/clipper-$(date +%Y%m%d)"
mkdir -p "$BACKUP_DIR"

# Database
cp /home/dwise/wise2-mobile/clips/clipper.db "$BACKUP_DIR/"

# Clips (selective)
find /home/dwise/wise2-mobile/clips -name "*.mp4" -mtime -7 \
  -exec cp {} "$BACKUP_DIR/" \;

# Thumbnails
cp /home/dwise/wise2-mobile/clips/*_thumb.jpg "$BACKUP_DIR/"

echo "Backup complete: $BACKUP_DIR"
```

### Restore

```bash
# Restore database
cp /path/to/backup/clipper.db /home/dwise/wise2-mobile/clips/

# Restore clips
cp /path/to/backup/*.mp4 /home/dwise/wise2-mobile/clips/
```

## Support

- **Docs:** See `README.md`
- **Issues:** GitHub issues tracker
- **Logs:** `journalctl -u wise2-clipper`
- **API:** `http://127.0.0.1:3011/api/clipper/health`

---

**Last Updated:** 2026-11-27
