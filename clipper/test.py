#!/usr/bin/env python3
"""WISE² Clipper Test Suite — verify installation and functionality."""

import sys
import subprocess
from pathlib import Path


def test_python():
    """Test Python 3.8+"""
    print("[TEST] Python version...", end=" ")
    if sys.version_info < (3, 8):
        print("❌ FAIL (need 3.8+)")
        return False
    print(f"✓ {sys.version.split()[0]}")
    return True


def test_ffmpeg():
    """Test FFmpeg installation"""
    print("[TEST] FFmpeg...", end=" ")
    try:
        result = subprocess.run(["ffmpeg", "-version"], capture_output=True, timeout=5)
        if result.returncode == 0:
            version = result.stdout.decode().split('\n')[0].split()[-1]
            print(f"✓ {version}")
            return True
    except:
        pass
    print("❌ FAIL (install with: apt-get install ffmpeg)")
    return False


def test_ffprobe():
    """Test ffprobe installation"""
    print("[TEST] ffprobe...", end=" ")
    try:
        result = subprocess.run(["ffprobe", "-version"], capture_output=True, timeout=5)
        if result.returncode == 0:
            print("✓")
            return True
    except:
        pass
    print("❌ FAIL (usually bundled with ffmpeg)")
    return False


def test_imports():
    """Test Python module imports"""
    print("[TEST] Python imports...", end=" ")
    try:
        from db import ClipperDB
        from config import CLIPS_DIR, MEDIA_DIR
        from processor import CliperProcessor
        from service import ClipperService
        from worker import ClipperWorker
        print("✓")
        return True
    except Exception as e:
        print(f"❌ FAIL ({e})")
        return False


def test_database():
    """Test database initialization"""
    print("[TEST] Database...", end=" ")
    try:
        from db import ClipperDB
        db = ClipperDB()
        # Try a query
        jobs = db.list_jobs(limit=1)
        print(f"✓ {db.db_path}")
        return True
    except Exception as e:
        print(f"❌ FAIL ({e})")
        return False


def test_config():
    """Test configuration loading"""
    print("[TEST] Configuration...", end=" ")
    try:
        from config import (
            CLIPPER_PORT, HERMES_HOST, FEATURES, SUPPORTED_FORMATS
        )
        print(f"✓ port={CLIPPER_PORT}")
        return True
    except Exception as e:
        print(f"❌ FAIL ({e})")
        return False


def test_processor():
    """Test processor initialization"""
    print("[TEST] Processor...", end=" ")
    try:
        from processor import CliperProcessor
        p = CliperProcessor()
        print("✓")
        return True
    except Exception as e:
        print(f"❌ FAIL ({e})")
        return False


def test_directories():
    """Test required directories"""
    print("[TEST] Directories...", end=" ")
    try:
        from config import CLIPS_DIR, MEDIA_DIR, MODELS_DIR, LOGS_DIR
        for d in [CLIPS_DIR, MEDIA_DIR, MODELS_DIR, LOGS_DIR]:
            if not d.exists():
                d.mkdir(parents=True, exist_ok=True)
        print("✓")
        return True
    except Exception as e:
        print(f"❌ FAIL ({e})")
        return False


def main():
    """Run all tests."""
    print("""
╔════════════════════════════════════════════╗
║   WISE² CLIPPER TEST SUITE                 ║
╚════════════════════════════════════════════╝
    """)

    tests = [
        test_python,
        test_ffmpeg,
        test_ffprobe,
        test_imports,
        test_config,
        test_directories,
        test_database,
        test_processor,
    ]

    results = [t() for t in tests]

    print("")
    passed = sum(results)
    total = len(results)

    if all(results):
        print(f"✓ ALL TESTS PASSED ({passed}/{total})")
        print("")
        print("Next steps:")
        print("  1. pip install -r requirements.txt")
        print("  2. python3 main.py")
        print("  3. Open http://localhost:3011")
        return 0
    else:
        print(f"❌ SOME TESTS FAILED ({passed}/{total})")
        return 1


if __name__ == "__main__":
    sys.exit(main())
