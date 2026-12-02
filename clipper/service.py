#!/usr/bin/env python3
"""WISE² Clipper Service — local HTTP server with Hermes orchestration."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
import uuid
import os
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse, parse_qs

from config import (
    CLIPPER_HOST, CLIPPER_PORT, HERMES_BASE_URL, DATABASE_PATH,
    CLIPS_DIR, MEDIA_DIR, FEATURES
)
from db import ClipperDB, ClipJob, JobStatus
from processor import CliperProcessor
from hermes_client import HermesClient


class ClipperServiceHandler(BaseHTTPRequestHandler):
    """HTTP handler for clipper requests."""

    # Shared state (set by server)
    db: Optional[ClipperDB] = None
    processor: Optional[CliperProcessor] = None
    hermes: Optional[HermesClient] = None

    def log_message(self, format, *args):
        """Suppress default HTTP logging."""
        pass

    def do_GET(self):
        """Handle GET requests."""
        path = urlparse(self.path).path
        query = parse_qs(urlparse(self.path).query)

        # Health check
        if path == "/api/clipper/health":
            self._respond(200, {
                "status": "ok",
                "service": "wise2-clipper",
                "features": FEATURES,
                "database": str(DATABASE_PATH)
            })
            return

        # List jobs
        if path == "/api/clipper/jobs":
            status = query.get("status", [None])[0]
            limit = int(query.get("limit", [100])[0])
            jobs = self.db.list_jobs(status=status, limit=limit)
            self._respond(200, {
                "jobs": [self._job_to_dict(j) for j in jobs],
                "total": len(jobs)
            })
            return

        # Get specific job
        if path.startswith("/api/clipper/jobs/"):
            job_id = path.split("/")[-1]
            job = self.db.get_job(job_id)
            if not job:
                self._respond(404, {"error": "Job not found"})
                return

            history = self.db.get_history(job_id)
            self._respond(200, {
                "job": self._job_to_dict(job),
                "history": history
            })
            return

        # Static files
        if path in ("/", "/clipper", "/clipper/"):
            self._serve_file("static/index.html")
            return

        if path.startswith("/static/") or path.startswith("/clipper/static/"):
            static_path = path.split("/static/", 1)[-1]
            self._serve_file(f"static/{static_path}")
            return

        self._respond(404, {"error": "Not found"})

    def do_POST(self):
        """Handle POST requests."""
        path = urlparse(self.path).path

        # Read request body
        content_length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(content_length).decode("utf-8") if content_length > 0 else "{}"

        try:
            payload = json.loads(body)
        except:
            self._respond(400, {"error": "Invalid JSON"})
            return

        # Submit clip job
        if path == "/api/clipper/jobs":
            job = self._create_job(payload)
            if job:
                self._respond(201, {
                    "job": self._job_to_dict(job),
                    "message": "Clip submitted for processing"
                })
                # Trigger async processing via Hermes
                self.hermes.submit_job(job.id, job.source_file, job.aspect_ratio)
            else:
                self._respond(400, {"error": "Invalid job parameters"})
            return

        # Retry failed job
        if path.startswith("/api/clipper/jobs/") and path.endswith("/retry"):
            job_id = path.split("/")[-2]
            job = self.db.get_job(job_id)
            if job:
                job.status = JobStatus.PENDING.value
                job.progress = 0
                job.error_message = None
                self.db.update_job(job, "retried")
                self._respond(200, {"job": self._job_to_dict(job)})
            else:
                self._respond(404, {"error": "Job not found"})
            return

        self._respond(404, {"error": "Not found"})

    def do_DELETE(self):
        """Handle DELETE requests."""
        path = urlparse(self.path).path

        # Delete job
        if path.startswith("/api/clipper/jobs/"):
            job_id = path.split("/")[-1]
            if self.db.delete_job(job_id):
                self._respond(200, {"deleted": job_id})
            else:
                self._respond(404, {"error": "Job not found"})
            return

        self._respond(404, {"error": "Not found"})

    def _create_job(self, payload: dict) -> Optional[ClipJob]:
        """Create a new clip job from payload."""
        try:
            source_file = payload.get("source_file")
            source_url = payload.get("source_url")
            aspect_ratio = payload.get("aspect_ratio", "9:16")
            quality = payload.get("quality", "1080p")

            if not source_file and not source_url:
                return None

            # Validate file exists if local
            if source_file and not Path(source_file).exists():
                return None

            job = ClipJob(
                id=str(uuid.uuid4()),
                source_file=source_file,
                source_url=source_url,
                source_type=payload.get("source_type", "local"),
                aspect_ratio=aspect_ratio,
                quality=quality
            )

            return self.db.create_job(job)

        except Exception as e:
            print(f"Job creation error: {e}")
            return None

    def _job_to_dict(self, job: ClipJob) -> dict:
        """Convert job to serializable dict."""
        return {
            "id": job.id,
            "source_url": job.source_url,
            "source_file": job.source_file,
            "source_type": job.source_type,
            "status": job.status,
            "progress": job.progress,
            "created_at": job.created_at,
            "updated_at": job.updated_at,
            "error_message": job.error_message,
            "aspect_ratio": job.aspect_ratio,
            "quality": job.quality,
            "output_path": job.output_path,
            "thumbnail_path": job.thumbnail_path,
        }

    def _serve_file(self, relative_path: str):
        """Serve static files from the clipper package directory."""
        file_path = (Path(__file__).parent / relative_path).resolve()
        clipper_root = Path(__file__).parent.resolve()
        if not str(file_path).startswith(str(clipper_root)):
            self._respond(404, {"error": "File not found"})
            return
        if file_path.exists() and file_path.is_file():
            content_type, _ = mimetypes.guess_type(str(file_path))
            with open(file_path, "rb") as f:
                self._respond_raw(200, f.read(), content_type or "application/octet-stream")
        else:
            self._respond(404, {"error": "File not found"})

    def _respond(self, status: int, data: dict, content_type: str = "application/json"):
        """Send JSON response."""
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", len(body))
        origin = self.headers.get("Origin", "*")
        self.send_header("Access-Control-Allow-Origin", origin if origin else "*")
        self.end_headers()
        self.wfile.write(body)

    def _respond_raw(self, status: int, body: bytes, content_type: str = "text/html"):
        """Send raw response."""
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", len(body))
        self.end_headers()
        self.wfile.write(body)


class ClipperService:
    """WISE² Clipper Service — orchestrates video clipping via local HTTP + Hermes."""

    def __init__(self, host: str = CLIPPER_HOST, port: int = CLIPPER_PORT):
        self.host = host
        self.port = port
        self.db = ClipperDB()
        self.processor = CliperProcessor()
        self.hermes = HermesClient()

        # Set shared state on handler
        ClipperServiceHandler.db = self.db
        ClipperServiceHandler.processor = self.processor
        ClipperServiceHandler.hermes = self.hermes

    def run(self):
        """Start the service."""
        server = ThreadingHTTPServer((self.host, self.port), ClipperServiceHandler)
        print(f"[CLIPPER] Service listening on http://{self.host}:{self.port}")
        print(f"[CLIPPER] Database: {DATABASE_PATH}")
        print(f"[CLIPPER] Clips directory: {CLIPS_DIR}")
        print(f"[CLIPPER] Features: {', '.join([k for k, v in FEATURES.items() if v])}")

        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\n[CLIPPER] Shutting down...")
            server.shutdown()


if __name__ == "__main__":
    service = ClipperService()
    service.run()
