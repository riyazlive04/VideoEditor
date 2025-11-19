"""
Heuristic edit planner (fallback when Claude is unavailable)
"""

import logging
from typing import Dict, Any, List

logger = logging.getLogger(__name__)


class HeuristicEditPlanner:
    """Generates edit plan using deterministic rules"""

    def generate_plan(
        self,
        transcript_data: Dict,
        annotations: Dict,
        video_meta: Dict
    ) -> Dict[str, Any]:
        """
        Generate edit plan using heuristic rules
        Implements camera switching logic based on gaze scores
        """
        logger.info("Generating edit plan with heuristic fallback")

        duration = annotations['duration']
        annotations_both = annotations.get('camera_both', [])
        annotations_host = annotations.get('camera_host', [])
        segments = transcript_data.get('segments', [])

        # Generate edit segments
        edit_segments = self._generate_edit_segments(
            duration,
            annotations_both,
            annotations_host,
            segments
        )

        # Select highlights for shorts
        shorts = self._select_shorts(segments, annotations_both, duration)

        # Generate chapters
        chapters = self._generate_chapters(segments)

        # Generate YouTube metadata
        youtube_meta = self._generate_youtube_meta(transcript_data, duration)

        # Quality warnings
        warnings = self._generate_warnings(annotations_both, annotations_host, duration)

        return {
            'edit_plan': edit_segments,
            'shorts': shorts,
            'chapters': chapters,
            'youtube_meta': youtube_meta,
            'quality_warnings': warnings
        }

    def _generate_edit_segments(
        self,
        duration: float,
        annotations_both: List,
        annotations_host: List,
        transcript_segments: List
    ) -> List[Dict]:
        """
        Generate edit segments with camera switching logic:
        - Host gaze_score <= 0.35 -> host camera
        - Host gaze_score > 0.35 and guest visible -> camera both
        - Default: camera both
        """
        segments = []
        current_time = 0.0
        sample_interval = 1.0  # 1-second intervals

        while current_time < duration:
            next_time = min(current_time + sample_interval, duration)

            # Get gaze score for host at this time
            host_gaze = self._get_gaze_at_time(annotations_host, current_time)

            # Determine camera based on gaze
            if host_gaze <= 0.35:
                # Host looking at camera -> use host camera
                camera = 'camera_host'
            else:
                # Host looking away (at guest) -> use both camera
                camera = 'camera_both'

            # Merge consecutive segments with same camera
            if segments and segments[-1]['camera'] == camera:
                segments[-1]['end'] = next_time
            else:
                segments.append({
                    'start': round(current_time, 2),
                    'end': round(next_time, 2),
                    'camera': camera,
                    'transition': 'cut'
                })

            current_time = next_time

        # Filter out very short segments (< 2 seconds)
        filtered = []
        for seg in segments:
            if seg['end'] - seg['start'] >= 2.0:
                filtered.append(seg)
            elif filtered:
                # Merge into previous segment
                filtered[-1]['end'] = seg['end']

        logger.info(f"Generated {len(filtered)} edit segments")
        return filtered

    def _select_shorts(
        self,
        segments: List[Dict],
        annotations: List,
        duration: float
    ) -> List[Dict]:
        """
        Select 2-5 highlight clips for shorts
        Criteria: segments with good engagement, 15-60s duration
        """
        # Score each transcript segment
        scored_segments = []

        for seg in segments:
            # Skip short segments
            seg_duration = seg['end'] - seg['start']
            if seg_duration < 15 or seg_duration > 60:
                continue

            # Score based on:
            # 1. Speech energy (longer text = more content)
            # 2. Gaze quality (centered faces)
            # 3. Position (middle sections often better)

            text_score = min(len(seg['text']) / 200, 1.0)  # Normalize text length

            # Get average gaze score
            mid_time = (seg['start'] + seg['end']) / 2
            gaze = self._get_gaze_at_time(annotations, mid_time)
            gaze_score = 1.0 - gaze  # Invert (lower gaze = better)

            # Position score (prefer middle 60% of video)
            position = mid_time / duration
            if 0.2 <= position <= 0.8:
                position_score = 1.0
            else:
                position_score = 0.5

            # Combined score
            score = (text_score * 0.4) + (gaze_score * 0.3) + (position_score * 0.3)

            scored_segments.append({
                'segment': seg,
                'score': score
            })

        # Sort by score and select top 3-4
        scored_segments.sort(key=lambda x: x['score'], reverse=True)
        selected_count = min(max(len(scored_segments), 2), 4)
        selected = scored_segments[:selected_count]

        # Convert to shorts format
        shorts = []
        for i, item in enumerate(selected):
            seg = item['segment']
            shorts.append({
                'start': seg['start'],
                'end': seg['end'],
                'title': f"Highlight {i + 1}",
                'suggested_hook': seg['text'][:100] + '...' if len(seg['text']) > 100 else seg['text'],
                'filename': f'short_{i}.mp4'
            })

        logger.info(f"Selected {len(shorts)} shorts")
        return shorts

    def _generate_chapters(self, segments: List[Dict]) -> List[Dict]:
        """
        Generate chapter markers every ~5 minutes or at topic changes
        """
        chapters = [{'timestamp': '0:00', 'title': 'Introduction'}]

        chapter_interval = 300  # 5 minutes
        current_chapter_time = chapter_interval

        for seg in segments:
            if seg['start'] >= current_chapter_time:
                timestamp = self._format_timestamp(seg['start'])
                title = seg['text'][:50] + '...' if len(seg['text']) > 50 else seg['text']
                chapters.append({
                    'timestamp': timestamp,
                    'title': title
                })
                current_chapter_time += chapter_interval

        return chapters

    def _generate_youtube_meta(self, transcript_data: Dict, duration: int) -> Dict:
        """
        Generate basic YouTube metadata
        """
        full_text = transcript_data.get('full_text', '')
        first_100_chars = full_text[:100] if len(full_text) > 100 else full_text

        return {
            'title': f'Podcast Episode - {first_100_chars}',
            'description': full_text[:500] + '...' if len(full_text) > 500 else full_text,
            'tags': ['podcast', 'interview', 'conversation']
        }

    def _generate_warnings(
        self,
        annotations_both: List,
        annotations_host: List,
        duration: float
    ) -> List[str]:
        """
        Generate quality warnings
        """
        warnings = []

        # Check if faces are consistently detected
        both_faces = sum(1 for a in annotations_both if len(a.get('faces', [])) > 0)
        host_faces = sum(1 for a in annotations_host if len(a.get('faces', [])) > 0)

        both_detection_rate = both_faces / max(len(annotations_both), 1)
        host_detection_rate = host_faces / max(len(annotations_host), 1)

        if both_detection_rate < 0.7:
            warnings.append('Low face detection rate on main camera (< 70%)')

        if host_detection_rate < 0.7:
            warnings.append('Low face detection rate on host camera (< 70%)')

        if duration < 60:
            warnings.append('Video is very short (< 1 minute)')

        return warnings

    def _get_gaze_at_time(self, annotations: List, timestamp: float) -> float:
        """
        Get gaze score at specific time
        Returns 1.0 if no face detected
        """
        if not annotations:
            return 1.0

        # Find closest annotation
        closest = min(annotations, key=lambda a: abs(a['timestamp'] - timestamp))

        if closest.get('faces'):
            return closest['faces'][0]['gaze_score']
        else:
            return 1.0

    def _format_timestamp(self, seconds: float) -> str:
        """
        Format seconds as MM:SS or H:MM:SS
        """
        seconds = int(seconds)
        hours = seconds // 3600
        minutes = (seconds % 3600) // 60
        secs = seconds % 60

        if hours > 0:
            return f"{hours}:{minutes:02d}:{secs:02d}"
        else:
            return f"{minutes}:{secs:02d}"
