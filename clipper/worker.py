#!/usr/bin/env python3
"""WISE² Clipper Worker — background job processor."""

import time
import threading
from pathlib import Path

from db import ClipperDB, JobStatus
from processor import CliperProcessor
from hermes_client import HermesClient


class ClipperWorker:
    """Background worker that processes clip jobs."""

    def __init__(self, db: ClipperDB = None, processor: CliperProcessor = None):
        self.db = db or ClipperDB()
        self.processor = processor or CliperProcessor()
        self.hermes = HermesClient()
        self.running = False
        self.thread = None

    def start(self):
        """Start the worker thread."""
        if self.running:
            return

        self.running = True
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()
        print("[WORKER] Started")

    def stop(self):
        """Stop the worker thread."""
        self.running = False
        if self.thread:
            self.thread.join(timeout=5)
        print("[WORKER] Stopped")

    def _run(self):
        """Main worker loop."""
        while self.running:
            try:
                # Get pending jobs
                pending = self.db.list_jobs(status=JobStatus.PENDING.value, limit=10)

                for job in pending:
                    if not self.running:
                        break

                    self._process_job(job)

                # Sleep before next poll
                time.sleep(2)

            except Exception as e:
                print(f"[WORKER] Error: {e}")
                time.sleep(5)

    def _process_job(self, job):
        """Process a single job."""
        print(f"[WORKER] Processing {job.id}")

        try:
            # Mark as processing
            job.status = JobStatus.PROCESSING.value
            job.progress = 10
            self.db.update_job(job, "started")

            # Process the clip
            processed_job = self.processor.process_clip(job)

            # Update in database
            self.db.update_job(processed_job, "completed")

            # Store metadata in Hermes
            if processed_job.metadata:
                metadata = {
                    "job_id": processed_job.id,
                    "status": processed_job.status,
                    "output_path": processed_job.output_path,
                    "thumbnail_path": processed_job.thumbnail_path,
                }
                self.hermes.store_metadata(processed_job.id, metadata)

            print(f"[WORKER] Completed {job.id}")

        except Exception as e:
            print(f"[WORKER] Error processing {job.id}: {e}")
            job.status = JobStatus.FAILED.value
            job.error_message = str(e)
            self.db.update_job(job, "failed")


def run_worker():
    """Entry point for standalone worker."""
    worker = ClipperWorker()
    worker.start()

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n[WORKER] Shutting down...")
        worker.stop()


if __name__ == "__main__":
    run_worker()
