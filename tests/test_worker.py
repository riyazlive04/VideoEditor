#!/usr/bin/env python3
"""
Unit tests for worker components
Run with: pytest test_worker.py -v
"""

import sys
import json
from pathlib import Path

# Add worker to path
sys.path.insert(0, str(Path(__file__).parent.parent / 'worker'))

import pytest
from edit_planner import HeuristicEditPlanner


class TestHeuristicEditPlanner:
    """Test the fallback edit planner"""

    @pytest.fixture
    def planner(self):
        return HeuristicEditPlanner()

    @pytest.fixture
    def sample_data(self):
        """Sample input data"""
        return {
            'transcript': {
                'segments': [
                    {'start': 0, 'end': 5, 'text': 'Hello world', 'speaker': 'SPEAKER_0'},
                    {'start': 5, 'end': 10, 'text': 'Welcome to the show', 'speaker': 'SPEAKER_1'},
                    {'start': 10, 'end': 30, 'text': 'Let me tell you an amazing story about my journey', 'speaker': 'SPEAKER_0'},
                ],
                'full_text': 'Hello world. Welcome to the show. Let me tell you an amazing story about my journey.'
            },
            'annotations': {
                'camera_both': [
                    {'timestamp': 0, 'faces': [{'gaze_score': 0.45}]},
                    {'timestamp': 5, 'faces': [{'gaze_score': 0.42}]},
                    {'timestamp': 10, 'faces': [{'gaze_score': 0.38}]},
                    {'timestamp': 15, 'faces': [{'gaze_score': 0.35}]},
                    {'timestamp': 20, 'faces': [{'gaze_score': 0.40}]},
                    {'timestamp': 25, 'faces': [{'gaze_score': 0.43}]},
                ],
                'camera_host': [
                    {'timestamp': 0, 'faces': [{'gaze_score': 0.28}]},
                    {'timestamp': 5, 'faces': [{'gaze_score': 0.22}]},
                    {'timestamp': 10, 'faces': [{'gaze_score': 0.30}]},
                    {'timestamp': 15, 'faces': [{'gaze_score': 0.25}]},
                    {'timestamp': 20, 'faces': [{'gaze_score': 0.32}]},
                    {'timestamp': 25, 'faces': [{'gaze_score': 0.29}]},
                ],
                'duration': 30.0
            },
            'video_meta': {
                'duration': 30.0,
                'fps': 30,
                'width': 1920,
                'height': 1080
            }
        }

    def test_generate_plan(self, planner, sample_data):
        """Test basic plan generation"""
        plan = planner.generate_plan(
            sample_data['transcript'],
            sample_data['annotations'],
            sample_data['video_meta']
        )

        # Check required fields
        assert 'edit_plan' in plan
        assert 'shorts' in plan
        assert 'chapters' in plan
        assert 'youtube_meta' in plan
        assert 'quality_warnings' in plan

        # Check edit_plan structure
        assert isinstance(plan['edit_plan'], list)
        assert len(plan['edit_plan']) > 0

        # Validate first segment
        first_seg = plan['edit_plan'][0]
        assert 'start' in first_seg
        assert 'end' in first_seg
        assert 'camera' in first_seg
        assert first_seg['camera'] in ['camera_both', 'camera_host']

    def test_edit_segments_coverage(self, planner, sample_data):
        """Test that edit segments cover entire duration"""
        plan = planner.generate_plan(
            sample_data['transcript'],
            sample_data['annotations'],
            sample_data['video_meta']
        )

        segments = plan['edit_plan']
        duration = sample_data['video_meta']['duration']

        # First segment should start at 0
        assert segments[0]['start'] == 0.0

        # Last segment should end at duration
        assert segments[-1]['end'] == pytest.approx(duration, abs=0.1)

        # No gaps between segments
        for i in range(len(segments) - 1):
            assert segments[i]['end'] == segments[i + 1]['start']

    def test_shorts_selection(self, planner, sample_data):
        """Test shorts selection logic"""
        plan = planner.generate_plan(
            sample_data['transcript'],
            sample_data['annotations'],
            sample_data['video_meta']
        )

        shorts = plan['shorts']

        # Shorts should be a list (may be empty for very short videos)
        assert isinstance(shorts, list)

        # If shorts exist, validate structure
        for short in shorts:
            assert 'start' in short
            assert 'end' in short
            assert 'title' in short
            assert short['start'] < short['end']
            assert 0 <= short['start'] <= sample_data['video_meta']['duration']
            assert 0 <= short['end'] <= sample_data['video_meta']['duration']

    def test_chapters_generation(self, planner, sample_data):
        """Test chapter generation"""
        plan = planner.generate_plan(
            sample_data['transcript'],
            sample_data['annotations'],
            sample_data['video_meta']
        )

        chapters = plan['chapters']

        assert isinstance(chapters, list)
        assert len(chapters) > 0

        # First chapter should be at 0:00
        assert chapters[0]['timestamp'] == '0:00'

    def test_youtube_metadata(self, planner, sample_data):
        """Test YouTube metadata generation"""
        plan = planner.generate_plan(
            sample_data['transcript'],
            sample_data['annotations'],
            sample_data['video_meta']
        )

        meta = plan['youtube_meta']

        assert 'title' in meta
        assert 'description' in meta
        assert 'tags' in meta
        assert isinstance(meta['tags'], list)
        assert len(meta['title']) > 0
        assert len(meta['description']) > 0

    def test_camera_switching_logic(self, planner):
        """Test camera switching based on gaze scores"""
        # Host looking at camera (low gaze_score) -> use host camera
        annotations_host = [{'timestamp': 0, 'faces': [{'gaze_score': 0.25}]}]
        annotations_both = [{'timestamp': 0, 'faces': [{'gaze_score': 0.40}]}]
        segments = []

        plan = planner.generate_plan(
            {'segments': segments, 'full_text': 'Test'},
            {
                'camera_both': annotations_both,
                'camera_host': annotations_host,
                'duration': 10.0
            },
            {'duration': 10.0, 'fps': 30, 'width': 1920, 'height': 1080}
        )

        # Should prefer host camera when host gaze is low
        edit_segments = plan['edit_plan']
        host_segments = [s for s in edit_segments if s['camera'] == 'camera_host']

        assert len(host_segments) > 0, "Should have at least one host camera segment"


def test_format_timestamp():
    """Test timestamp formatting"""
    from edit_planner import HeuristicEditPlanner

    planner = HeuristicEditPlanner()

    assert planner._format_timestamp(0) == "0:00"
    assert planner._format_timestamp(30) == "0:30"
    assert planner._format_timestamp(90) == "1:30"
    assert planner._format_timestamp(3661) == "1:01:01"


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
