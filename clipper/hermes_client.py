#!/usr/bin/env python3
"""WISE² Clipper Hermes Client — integrate with orchestration layer."""

import requests
import json
from typing import Optional, Dict, Any
from config import HERMES_BASE_URL, HERMES_JWT


class HermesClient:
    """Client for Hermes orchestration integration."""

    def __init__(self, base_url: str = HERMES_BASE_URL, jwt_token: str = HERMES_JWT):
        self.base_url = base_url
        self.jwt_token = jwt_token
        self.headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {jwt_token}" if jwt_token else ""
        }

    def health_check(self) -> bool:
        """Check if Hermes is reachable."""
        try:
            resp = requests.get(
                f"{self.base_url}/api/health",
                timeout=5
            )
            return resp.status_code == 200
        except:
            return False

    def submit_job(self, job_id: str, source_file: str, aspect_ratio: str) -> Optional[Dict]:
        """Submit a clip job to Hermes for orchestration."""
        try:
            payload = {
                "job_id": job_id,
                "type": "clip_processing",
                "source_file": source_file,
                "aspect_ratio": aspect_ratio,
                "timestamp": json.dumps(__import__('datetime').datetime.utcnow().isoformat())
            }

            # Try authenticated endpoint first (if JWT available)
            if self.jwt_token:
                resp = requests.post(
                    f"{self.base_url}/api/v1/brain-auth/hermes/jobs",
                    json=payload,
                    headers=self.headers,
                    timeout=10
                )
            else:
                # Fall back to unauthenticated memory store
                resp = requests.post(
                    f"{self.base_url}/api/v1/brain-auth/knowledge",
                    json={"job": payload},
                    headers={"Content-Type": "application/json"},
                    timeout=10
                )

            return resp.json() if resp.status_code in [200, 201] else None
        except Exception as e:
            print(f"[HERMES] Job submission error: {e}")
            return None

    def get_job_status(self, job_id: str) -> Optional[Dict]:
        """Query Hermes for job status."""
        try:
            if self.jwt_token:
                resp = requests.get(
                    f"{self.base_url}/api/v1/brain-auth/hermes/jobs/{job_id}",
                    headers=self.headers,
                    timeout=10
                )
                return resp.json() if resp.status_code == 200 else None
            else:
                # Fallback: query local knowledge graph
                resp = requests.get(
                    f"{self.base_url}/api/v1/brain-auth/knowledge/graph/stats",
                    timeout=10
                )
                return resp.json() if resp.status_code == 200 else None
        except Exception as e:
            print(f"[HERMES] Status query error: {e}")
            return None

    def store_metadata(self, job_id: str, metadata: Dict) -> bool:
        """Store job metadata in Hermes knowledge base."""
        try:
            payload = {
                "source": "wise2-clipper",
                "job_id": job_id,
                "data": metadata
            }

            if self.jwt_token:
                resp = requests.post(
                    f"{self.base_url}/api/v1/brain-auth/knowledge",
                    json=payload,
                    headers=self.headers,
                    timeout=10
                )
            else:
                resp = requests.post(
                    f"{self.base_url}/api/v1/brain-auth/knowledge",
                    json=payload,
                    headers={"Content-Type": "application/json"},
                    timeout=10
                )

            return resp.status_code in [200, 201]
        except Exception as e:
            print(f"[HERMES] Metadata storage error: {e}")
            return False
