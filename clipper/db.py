#!/usr/bin/env python3
"""WISE² Clipper Job Database — SQLite-backed job queue."""

import sqlite3
import json
from pathlib import Path
from datetime import datetime
from enum import Enum
from dataclasses import dataclass, asdict
from typing import Optional, List

from config import DATABASE_PATH


class JobStatus(Enum):
    PENDING = "pending"
    UPLOADING = "uploading"
    ANALYZING = "analyzing"
    PROCESSING = "processing"
    RENDERING = "rendering"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class ClipJob:
    id: str
    source_url: Optional[str] = None
    source_file: Optional[str] = None
    source_type: str = "local"  # local, facebook, instagram, tiktok, youtube, twitch
    status: str = JobStatus.PENDING.value
    progress: int = 0
    created_at: str = None
    updated_at: str = None
    error_message: Optional[str] = None

    # Processing params
    aspect_ratio: str = "9:16"
    quality: str = "1080p"
    highlight_times: Optional[str] = None  # JSON: [[start, end], ...]

    # Outputs
    output_path: Optional[str] = None
    thumbnail_path: Optional[str] = None
    metadata: Optional[str] = None  # JSON

    def __post_init__(self):
        if not self.created_at:
            self.created_at = datetime.utcnow().isoformat()
        if not self.updated_at:
            self.updated_at = datetime.utcnow().isoformat()


class ClipperDB:
    def __init__(self, db_path=DATABASE_PATH):
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _init_schema(self):
        """Create tables if they don't exist."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS clip_jobs (
                    id TEXT PRIMARY KEY,
                    source_url TEXT,
                    source_file TEXT,
                    source_type TEXT,
                    status TEXT,
                    progress INTEGER,
                    created_at TEXT,
                    updated_at TEXT,
                    error_message TEXT,
                    aspect_ratio TEXT,
                    quality TEXT,
                    highlight_times TEXT,
                    output_path TEXT,
                    thumbnail_path TEXT,
                    metadata TEXT
                )
            """)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS clip_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    job_id TEXT,
                    action TEXT,
                    details TEXT,
                    timestamp TEXT,
                    FOREIGN KEY (job_id) REFERENCES clip_jobs(id)
                )
            """)
            conn.commit()

    def create_job(self, job: ClipJob) -> ClipJob:
        """Insert a new job."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO clip_jobs VALUES (
                    ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
                )
            """, (
                job.id, job.source_url, job.source_file, job.source_type,
                job.status, job.progress, job.created_at, job.updated_at,
                job.error_message, job.aspect_ratio, job.quality,
                job.highlight_times, job.output_path, job.thumbnail_path,
                job.metadata
            ))
            conn.commit()

        self._log_history(job.id, "created", f"Source: {job.source_type}")
        return job

    def get_job(self, job_id: str) -> Optional[ClipJob]:
        """Fetch a job by ID."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM clip_jobs WHERE id = ?", (job_id,))
            row = cursor.fetchone()

        if not row:
            return None

        return self._row_to_job(row)

    def list_jobs(self, status: Optional[str] = None, limit: int = 100) -> List[ClipJob]:
        """List jobs, optionally filtered by status."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            if status:
                cursor.execute(
                    "SELECT * FROM clip_jobs WHERE status = ? ORDER BY created_at DESC LIMIT ?",
                    (status, limit)
                )
            else:
                cursor.execute(
                    "SELECT * FROM clip_jobs ORDER BY created_at DESC LIMIT ?",
                    (limit,)
                )
            rows = cursor.fetchall()

        return [self._row_to_job(row) for row in rows]

    def update_job(self, job: ClipJob, action: str = None) -> ClipJob:
        """Update a job and log the action."""
        job.updated_at = datetime.utcnow().isoformat()

        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                UPDATE clip_jobs SET
                    status = ?, progress = ?, updated_at = ?,
                    error_message = ?, output_path = ?,
                    thumbnail_path = ?, metadata = ?
                WHERE id = ?
            """, (
                job.status, job.progress, job.updated_at,
                job.error_message, job.output_path,
                job.thumbnail_path, job.metadata,
                job.id
            ))
            conn.commit()

        if action:
            self._log_history(
                job.id, action,
                f"Status: {job.status}, Progress: {job.progress}%"
            )

        return job

    def delete_job(self, job_id: str) -> bool:
        """Delete a job and its history."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM clip_history WHERE job_id = ?", (job_id,))
            cursor.execute("DELETE FROM clip_jobs WHERE id = ?", (job_id,))
            conn.commit()

        return True

    def _log_history(self, job_id: str, action: str, details: str = ""):
        """Log an action for a job."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO clip_history (job_id, action, details, timestamp)
                VALUES (?, ?, ?, ?)
            """, (job_id, action, details, datetime.utcnow().isoformat()))
            conn.commit()

    def get_history(self, job_id: str) -> List[dict]:
        """Get action history for a job."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT action, details, timestamp FROM clip_history
                WHERE job_id = ? ORDER BY timestamp ASC
            """, (job_id,))
            rows = cursor.fetchall()

        return [
            {"action": row[0], "details": row[1], "timestamp": row[2]}
            for row in rows
        ]

    def _row_to_job(self, row) -> ClipJob:
        """Convert DB row to ClipJob object."""
        return ClipJob(
            id=row[0], source_url=row[1], source_file=row[2],
            source_type=row[3], status=row[4], progress=row[5],
            created_at=row[6], updated_at=row[7], error_message=row[8],
            aspect_ratio=row[9], quality=row[10], highlight_times=row[11],
            output_path=row[12], thumbnail_path=row[13], metadata=row[14]
        )
