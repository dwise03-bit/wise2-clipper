#!/usr/bin/env python3
"""WISE² Clipper — main launcher (service + worker)."""

import sys
import threading
import time
from pathlib import Path

# Add parent to path for imports
sys.path.insert(0, str(Path(__file__).parent))

from service import ClipperService
from worker import ClipperWorker
from db import ClipperDB
from processor import CliperProcessor


def main():
    """Launch Clipper service and worker."""
    print("""
╔══════════════════════════════════════════════════════════════╗
║                  WISE² CLIPPER ENGINE v0.1.0                ║
║           Intelligent Content Clipping Pipeline             ║
╚══════════════════════════════════════════════════════════════╝
    """)

    # Initialize components
    db = ClipperDB()
    processor = CliperProcessor()

    # Start worker thread
    worker = ClipperWorker(db=db, processor=processor)
    worker.start()

    # Start HTTP service (blocks)
    service = ClipperService()

    try:
        service.run()
    except KeyboardInterrupt:
        print("\n[MAIN] Shutting down...")
        worker.stop()
        sys.exit(0)


if __name__ == "__main__":
    main()
