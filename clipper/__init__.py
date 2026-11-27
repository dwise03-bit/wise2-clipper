"""WISE² Clipper — intelligent video content clipping engine."""

__version__ = "0.1.0"
__author__ = "WISE² Team"

from .db import ClipperDB, ClipJob, JobStatus
from .processor import CliperProcessor
from .service import ClipperService
from .worker import ClipperWorker
from .hermes_client import HermesClient

__all__ = [
    "ClipperDB",
    "ClipJob",
    "JobStatus",
    "CliperProcessor",
    "ClipperService",
    "ClipperWorker",
    "HermesClient",
]
