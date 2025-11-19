"""
Video renderer using FFmpeg
Generates master video with camera switching and short clips
"""

import subprocess
import logging
from pathlib import Path
from typing import Dict, List, Any
import json

logger = logging.getLogger(__name__)


class Renderer:
    """Renders final videos using FFmpeg"""

    def __init__(self, work_dir: Path):
        self.work_dir = work_dir
        self.temp_dir = work_dir / 'render_temp'
        self.temp_dir.mkdir(exist_ok=True)

    def render_master(
        self,
        camera_both: Path,
        camera_host: Path,
        clean_audio: Path,
        edit_plan: Dict,
        transcript_data: Dict
    ) -> Path:
        """
        Render master video (16:9) with camera switching
        Returns path to output file
        """
        logger.info("Rendering master video...")

        output_path = self.work_dir / 'master_final.mp4'

        # Generate segment files
        segment_files = []
        for i, segment in enumerate(edit_plan['edit_plan']):
            segment_file = self._render_segment(
                segment,
                camera_both,
                camera_host,
                i
            )
            segment_files.append(segment_file)

        # Concatenate segments
        concat_list = self.temp_dir / 'concat_list.txt'
        with open(concat_list, 'w') as f:
            for seg_file in segment_files:
                f.write(f"file '{seg_file.absolute()}'\n")

        # Concat and attach clean audio
        concat_cmd = [
            'ffmpeg',
            '-f', 'concat',
            '-safe', '0',
            '-i', str(concat_list),
            '-i', str(clean_audio),
            '-map', '0:v',  # Video from concat
            '-map', '1:a',  # Audio from clean audio
            '-c:v', 'libx264',
            '-preset', 'medium',
            '-crf', '23',
            '-c:a', 'aac',
            '-b:a', '192k',
            '-ar', '48000',
            '-movflags', '+faststart',
            '-y',
            str(output_path)
        ]

        logger.info("Concatenating segments and attaching audio...")
        result = subprocess.run(concat_cmd, capture_output=True, text=True)

        if result.returncode != 0:
            logger.error(f"Concat failed: {result.stderr}")
            raise RuntimeError(f"Master render failed: {result.stderr}")

        logger.info(f"Master video rendered: {output_path}")
        return output_path

    def _render_segment(
        self,
        segment: Dict,
        camera_both: Path,
        camera_host: Path,
        segment_idx: int
    ) -> Path:
        """
        Render a single segment from specified camera
        """
        output_path = self.temp_dir / f'segment_{segment_idx:04d}.mp4'

        camera = segment['camera']
        start = segment['start']
        end = segment['end']
        duration = end - start

        # Select input video
        input_video = camera_both if camera == 'camera_both' else camera_host

        # Extract segment (no audio, we'll add clean audio later)
        cmd = [
            'ffmpeg',
            '-ss', str(start),
            '-t', str(duration),
            '-i', str(input_video),
            '-an',  # No audio
            '-c:v', 'libx264',
            '-preset', 'fast',
            '-crf', '23',
            '-y',
            str(output_path)
        ]

        result = subprocess.run(cmd, capture_output=True, text=True)

        if result.returncode != 0:
            logger.error(f"Segment render failed: {result.stderr}")
            raise RuntimeError(f"Segment {segment_idx} render failed")

        return output_path

    def render_shorts(
        self,
        camera_both: Path,
        camera_host: Path,
        clean_audio: Path,
        edit_plan: Dict,
        transcript_data: Dict
    ) -> List[Path]:
        """
        Render short clips (9:16 vertical format)
        Returns list of output paths
        """
        logger.info("Rendering short clips...")

        shorts = edit_plan.get('shorts', [])
        output_paths = []

        for i, short in enumerate(shorts):
            output_path = self.work_dir / f'short_{i}.mp4'

            # Extract clip from camera_both and convert to vertical
            start = short['start']
            end = short['end']
            duration = end - start

            # Vertical video: crop and scale to 1080x1920 (9:16)
            # Center crop from 16:9 source
            filter_complex = (
                "[0:v]crop=ih*9/16:ih,scale=1080:1920,setsar=1[v];"
                f"[0:a]atrim={start}:{end},asetpts=PTS-STARTPTS[a]"
            )

            cmd = [
                'ffmpeg',
                '-ss', str(start),
                '-t', str(duration),
                '-i', str(camera_both),
                '-filter_complex', filter_complex,
                '-map', '[v]',
                '-map', '[a]',
                '-c:v', 'libx264',
                '-preset', 'medium',
                '-crf', '23',
                '-c:a', 'aac',
                '-b:a', '128k',
                '-movflags', '+faststart',
                '-y',
                str(output_path)
            ]

            logger.info(f"Rendering short {i + 1}/{len(shorts)}...")
            result = subprocess.run(cmd, capture_output=True, text=True)

            if result.returncode != 0:
                logger.error(f"Short {i} render failed: {result.stderr}")
                # Continue with other shorts
                continue

            output_paths.append(output_path)
            logger.info(f"Short {i} rendered: {output_path}")

        logger.info(f"Rendered {len(output_paths)} shorts")
        return output_paths

    def add_subtitles(self, video_path: Path, transcript_data: Dict) -> Path:
        """
        Optional: Burn subtitles into video
        This is a placeholder - implement if needed
        """
        # Generate SRT file from transcript
        srt_file = self._generate_srt(transcript_data)

        output_path = video_path.parent / f"{video_path.stem}_subtitled.mp4"

        # Burn subtitles with FFmpeg
        subtitle_style = (
            "FontName=Arial,FontSize=24,PrimaryColour=&H00FFFFFF,"
            "OutlineColour=&H00000000,BorderStyle=1,Outline=2,Shadow=1"
        )

        cmd = [
            'ffmpeg',
            '-i', str(video_path),
            '-vf', f"subtitles={srt_file}:force_style='{subtitle_style}'",
            '-c:a', 'copy',
            '-y',
            str(output_path)
        ]

        result = subprocess.run(cmd, capture_output=True, text=True)

        if result.returncode != 0:
            logger.error(f"Subtitle burn failed: {result.stderr}")
            return video_path  # Return original

        return output_path

    def _generate_srt(self, transcript_data: Dict) -> Path:
        """
        Generate SRT subtitle file from transcript
        """
        srt_file = self.work_dir / 'subtitles.srt'

        with open(srt_file, 'w') as f:
            for i, segment in enumerate(transcript_data['segments'], 1):
                start_time = self._format_srt_time(segment['start'])
                end_time = self._format_srt_time(segment['end'])
                text = segment['text'].strip()

                f.write(f"{i}\n")
                f.write(f"{start_time} --> {end_time}\n")
                f.write(f"{text}\n\n")

        return srt_file

    def _format_srt_time(self, seconds: float) -> str:
        """
        Format seconds as SRT timestamp: HH:MM:SS,mmm
        """
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        millis = int((seconds % 1) * 1000)

        return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"
