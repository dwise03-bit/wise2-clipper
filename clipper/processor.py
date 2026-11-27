#!/usr/bin/env python3
"""WISE² Clipper Processor — video processing orchestration via Hermes."""

import subprocess
import json
import os
from pathlib import Path
from typing import Optional, Tuple, Dict, Any

from config import (
    FFMPEG_BIN, FFPROBE_BIN, SUPPORTED_FORMATS, QUALITY_PRESETS,
    CLIPS_DIR, FEATURES
)
from db import ClipJob, JobStatus


class CliperProcessor:
    """Orchestrate video clipping via Hermes and FFmpeg."""

    def __init__(self, hermes_client=None):
        self.hermes = hermes_client  # Reference to Hermes orchestrator

    def process_clip(self, job: ClipJob) -> ClipJob:
        """Process a single clip job."""
        try:
            # 1. Get video metadata
            metadata = self._get_metadata(job.source_file)
            if not metadata:
                job.status = JobStatus.FAILED.value
                job.error_message = "Could not read video metadata"
                return job

            # 2. Detect highlights (if enabled)
            if FEATURES.get("highlight_detection"):
                job.status = JobStatus.ANALYZING.value
                job.progress = 20
                highlights = self._detect_highlights(job.source_file, metadata)
                job.highlight_times = json.dumps(highlights)

            # 3. Render output in target format
            job.status = JobStatus.RENDERING.value
            job.progress = 50
            output_path = self._render_clip(
                job.source_file,
                job.output_path or self._generate_output_path(job.id, job.aspect_ratio),
                job.aspect_ratio,
                job.quality,
                job.highlight_times
            )

            if not output_path:
                job.status = JobStatus.FAILED.value
                job.error_message = "Rendering failed"
                return job

            job.output_path = str(output_path)

            # 4. Generate thumbnail
            if FEATURES.get("thumbnail_generation"):
                thumbnail = self._generate_thumbnail(output_path, job.id)
                job.thumbnail_path = str(thumbnail) if thumbnail else None

            # 5. Generate caption (if enabled and transcription available)
            if FEATURES.get("caption_generation"):
                captions = self._generate_captions(output_path)
                if job.metadata:
                    meta = json.loads(job.metadata)
                else:
                    meta = {}
                meta["captions"] = captions
                job.metadata = json.dumps(meta)

            job.status = JobStatus.COMPLETED.value
            job.progress = 100
            return job

        except Exception as e:
            job.status = JobStatus.FAILED.value
            job.error_message = str(e)
            return job

    def _get_metadata(self, video_path: str) -> Optional[Dict[str, Any]]:
        """Extract video metadata using ffprobe."""
        try:
            result = subprocess.run(
                [FFPROBE_BIN, "-v", "error", "-show_format", "-show_streams",
                 "-of", "json", video_path],
                capture_output=True, text=True, timeout=30
            )
            if result.returncode != 0:
                return None

            data = json.loads(result.stdout)
            streams = data.get("streams", [])
            video_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
            audio_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)

            return {
                "duration": float(data.get("format", {}).get("duration", 0)),
                "width": video_stream.get("width") if video_stream else 0,
                "height": video_stream.get("height") if video_stream else 0,
                "fps": self._parse_fps(video_stream) if video_stream else 30,
                "has_audio": audio_stream is not None,
            }
        except Exception as e:
            print(f"Error reading metadata: {e}")
            return None

    def _parse_fps(self, stream: Dict) -> float:
        """Parse FPS from stream."""
        try:
            r_frame_rate = stream.get("r_frame_rate", "30/1")
            if "/" in r_frame_rate:
                num, denom = r_frame_rate.split("/")
                return float(num) / float(denom)
            return float(r_frame_rate)
        except:
            return 30.0

    def _detect_highlights(self, video_path: str, metadata: Dict) -> list:
        """Detect potential highlight segments using scene detection."""
        try:
            # Use ffmpeg silencedetect to find non-silent segments
            result = subprocess.run(
                [FFMPEG_BIN, "-i", video_path, "-af", "silencedetect=n=-20dB:d=0.5",
                 "-f", "null", "-"],
                capture_output=True, text=True, timeout=120
            )

            # Parse output for silence boundaries
            highlights = []
            duration = metadata.get("duration", 0)

            # Simple heuristic: return segments with meaningful content
            # In production, integrate PySceneDetect for better detection
            if duration > 0:
                # For now, return the whole video as one highlight
                # TODO: Integrate PySceneDetect for actual scene detection
                highlights.append([0, duration])

            return highlights
        except Exception as e:
            print(f"Highlight detection error: {e}")
            return []

    def _render_clip(
        self,
        source: str,
        output: str,
        aspect_ratio: str = "9:16",
        quality: str = "1080p",
        highlight_times: Optional[str] = None
    ) -> Optional[Path]:
        """Render clip in target format using FFmpeg."""
        try:
            output_path = Path(output)
            output_path.parent.mkdir(parents=True, exist_ok=True)

            # Parse aspect ratio
            target_width, target_height = SUPPORTED_FORMATS.get(
                aspect_ratio, (1080, 1920)
            )

            # Get quality preset
            preset = QUALITY_PRESETS.get(quality, QUALITY_PRESETS["1080p"])
            crf = preset.get("crf", 18)
            maxrate = preset.get("maxrate", "8000k")

            # Build FFmpeg command
            cmd = [
                FFMPEG_BIN, "-i", source,
                "-vf", f"scale={target_width}:{target_height}:force_original_aspect_ratio=decrease,pad={target_width}:{target_height}:(ow-iw)/2:(oh-ih)/2",
                "-c:v", "libx264", "-crf", str(crf), "-maxrate", maxrate,
                "-preset", "fast",  # fast, medium, slow
                "-c:a", "aac", "-b:a", "128k",
                "-y", str(output_path)
            ]

            result = subprocess.run(cmd, capture_output=True, text=True, timeout=600)

            if result.returncode == 0 and output_path.exists():
                return output_path
            else:
                print(f"FFmpeg error: {result.stderr}")
                return None

        except Exception as e:
            print(f"Render error: {e}")
            return None

    def _generate_thumbnail(self, video_path: str, job_id: str) -> Optional[Path]:
        """Generate thumbnail from video."""
        try:
            thumb_path = CLIPS_DIR / f"{job_id}_thumb.jpg"

            cmd = [
                FFMPEG_BIN, "-i", video_path,
                "-ss", "00:00:01.000",  # Seek to 1 second
                "-vframes", "1",
                "-vf", "scale=320:-1",
                "-y", str(thumb_path)
            ]

            result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)

            if result.returncode == 0 and thumb_path.exists():
                return thumb_path
            return None

        except Exception as e:
            print(f"Thumbnail error: {e}")
            return None

    def _generate_captions(self, video_path: str) -> Optional[Dict]:
        """Generate captions using Whisper (if enabled)."""
        if not FEATURES.get("transcription"):
            return None

        try:
            # Try to import whisper; silently skip if not installed
            try:
                import whisper
            except ImportError:
                return None

            model = whisper.load_model("base")
            result = model.transcribe(video_path)

            # Format as VTT-like structure
            captions = {
                "language": result.get("language", "en"),
                "segments": []
            }

            for seg in result.get("segments", []):
                captions["segments"].append({
                    "start": seg["start"],
                    "end": seg["end"],
                    "text": seg["text"]
                })

            return captions

        except Exception as e:
            print(f"Caption generation error: {e}")
            return None

    def _generate_output_path(self, job_id: str, aspect_ratio: str) -> str:
        """Generate output file path."""
        return str(CLIPS_DIR / f"{job_id}_{aspect_ratio.replace(':', '-')}.mp4")
