#!/bin/bash
# WISE² Clipper Setup — install dependencies and configure

set -e

CLIPPER_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WISE2_ROOT="${WISE2_ROOT:-/opt/wise2}"

echo "╔════════════════════════════════════════════╗"
echo "║   WISE² CLIPPER SETUP                     ║"
echo "╚════════════════════════════════════════════╝"

# 1. Check Python
echo ""
echo "[1] Checking Python..."
if ! command -v python3 &> /dev/null; then
    echo "ERROR: Python 3 not found"
    exit 1
fi
PYTHON_VERSION=$(python3 --version | awk '{print $2}')
echo "✓ Python $PYTHON_VERSION"

# 2. Check FFmpeg
echo ""
echo "[2] Checking FFmpeg..."
if ! command -v ffmpeg &> /dev/null; then
    echo "⚠ FFmpeg not found. Installing..."
    sudo apt-get update
    sudo apt-get install -y ffmpeg
fi
FFMPEG_VERSION=$(ffmpeg -version | head -n 1 | awk '{print $3}')
echo "✓ FFmpeg $FFMPEG_VERSION"

# 3. Create directories
echo ""
echo "[3] Creating directories..."
DATA_ROOT="${WISE2_DATA_ROOT:-$(dirname "$CLIPPER_DIR")}"
mkdir -p "$CLIPPER_DIR"/{config,static}
mkdir -p "$DATA_ROOT"/{clips,media,models,logs}
echo "✓ Directories created under $DATA_ROOT"

# 4. Install Python dependencies
echo ""
echo "[4] Installing Python packages..."
python3 -m pip install --upgrade pip setuptools wheel -q
python3 -m pip install -r "$CLIPPER_DIR/requirements.txt" -q
echo "✓ Dependencies installed"

# 5. Create symlinks
echo ""
echo "[5] Setting up symlinks..."
ln -sf "$CLIPPER_DIR/main.py" "$WISE2_ROOT/bin/clipper" 2>/dev/null || true
chmod +x "$CLIPPER_DIR/main.py"
echo "✓ Symlinks created"

# 6. Database initialization
echo ""
echo "[6] Initializing database..."
(cd "$CLIPPER_DIR" && python3 -c "from db import ClipperDB; db = ClipperDB(); print('Database ready:', db.db_path)")
echo "✓ Database initialized"

# 7. Systemd service (optional)
echo ""
echo "[7] Install systemd service?"
read -p "Install wise2-clipper.service? (y/n) " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    sudo cp "$CLIPPER_DIR/wise2-clipper.service" /etc/systemd/system/
    sudo systemctl daemon-reload
    sudo systemctl enable wise2-clipper
    echo "✓ Service installed (enable with: systemctl start wise2-clipper)"
fi

# 8. Summary
echo ""
echo "╔════════════════════════════════════════════╗"
echo "║   SETUP COMPLETE                          ║"
echo "╚════════════════════════════════════════════╝"
echo ""
echo "To start Clipper:"
echo "  python3 $CLIPPER_DIR/main.py"
echo ""
echo "Dashboard URL:"
echo "  http://127.0.0.1:3011"
echo ""
echo "API Docs:"
echo "  See $CLIPPER_DIR/README.md"
echo ""
