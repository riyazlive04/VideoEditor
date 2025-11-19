"""
Video metadata extraction and utilities
"""

import subprocess
import json
import logging
from pathlib import Path
from typing import Dict, Any

logger = logging.getLogger(__name__)


class VideoProcessor:
    """Handles video metadata extraction"""

    def __init__(self, work_dir: Path):
        self.work_dir = work_dir

    def get_metadata(self, video_path: Path) -> Dict[str, Any]:
        """
        Extract video metadata using ffprobe
        Returns dict with duration, fps, resolution, etc.
        """
        cmd = [
            'ffprobe',
            '-v', 'quiet',
            '-print_format', 'json',
            '-show_format',
            '-show_streams',
            str(video_path)
        ]

        logger.info(f"Extracting metadata: {video_path}")
        result = subprocess.run(cmd, capture_output=True, text=True)

        if result.returncode != 0:
            raise RuntimeError(f"ffprobe failed: {result.stderr}")

        data = json.loads(result.stdout)

        # Find video stream
        video_stream = None
        for stream in data.get('streams', []):
            if stream.get('codec_type') == 'video':
                video_stream = stream
                break

        if not video_stream:
            raise RuntimeError("No video stream found")

        # Extract key metadata
        duration = float(data['format'].get('duration', 0))
        fps = eval(video_stream.get('r_frame_rate', '30/1'))  # Parse fraction
        width = int(video_stream.get('width', 1920))
        height = int(video_stream.get('height', 1080))

        metadata = {
            'duration': duration,
            'fps': fps,
            'width': width,
            'height': height,
            'codec': video_stream.get('codec_name'),
            'bitrate': int(data['format'].get('bit_rate', 0)),
            'size_bytes': int(data['format'].get('size', 0))
        }

        logger.info(f"Metadata: {metadata}")
        return metadata

    def extract_frame(self, video_path: Path, timestamp: float, output_path: Path):
        """
        Extract a single frame at given timestamp
        """
        cmd = [
            'ffmpeg',
            '-ss', str(timestamp),
            '-i', str(video_path),
            '-vframes', '1',
            '-q:v', '2',
            '-y',
            str(output_path)
        ]

        result = subprocess.run(cmd, capture_output=True, text=True)

        if result.returncode != 0:
            logger.error(f"Frame extraction failed: {result.stderr}")
            raise RuntimeError(f"Frame extraction failed: {result.stderr}")

        logger.debug(f"Extracted frame at {timestamp}s: {output_path}")
