#!/usr/bin/env python3
"""
Main worker script for podcast video processing
Orchestrates the entire pipeline from input to output
"""

import os
import sys
import json
import argparse
import logging
import shutil
from pathlib import Path
from typing import Dict, Any
import requests

from google.cloud import storage
from dotenv import load_dotenv

from audio_processor import AudioProcessor
from video_processor import VideoProcessor
from gaze_annotator import GazeAnnotator
from transcript_service import TranscriptService
from claude_client import ClaudeClient
from edit_planner import HeuristicEditPlanner
from renderer import Renderer
from utils import update_job_status, setup_logging

# Load environment variables
load_dotenv()

# Configuration
GCS_BUCKET_NAME = os.getenv('GCS_BUCKET_NAME')
GOOGLE_APPLICATION_CREDENTIALS = os.getenv('GOOGLE_APPLICATION_CREDENTIALS')
CALLBACK_URL = os.getenv('CALLBACK_URL')
WORK_DIR = Path('/tmp/podcast-worker')

logger = setup_logging()


class PodcastWorker:
    """Main orchestrator for podcast video processing"""

    def __init__(self, job_id: str, callback_url: str = None):
        self.job_id = job_id
        self.callback_url = callback_url
        self.work_dir = WORK_DIR / job_id
        self.work_dir.mkdir(parents=True, exist_ok=True)

        # Initialize GCS client
        self.storage_client = storage.Client()
        self.bucket = self.storage_client.bucket(GCS_BUCKET_NAME)

        # Initialize processors
        self.audio_processor = AudioProcessor(self.work_dir)
        self.video_processor = VideoProcessor(self.work_dir)
        self.gaze_annotator = GazeAnnotator(self.work_dir)
        self.transcript_service = TranscriptService(self.work_dir)
        self.claude_client = ClaudeClient()
        self.heuristic_planner = HeuristicEditPlanner()
        self.renderer = Renderer(self.work_dir)

        logger.info(f"Initialized worker for job {job_id}")

    def update_status(self, status: str, progress: int, stage: str, **kwargs):
        """Update job status via callback"""
        update_job_status(
            self.job_id,
            status,
            progress,
            stage,
            self.callback_url,
            **kwargs
        )

    def download_inputs(self, input_files: Dict[str, str]) -> Dict[str, Path]:
        """Download input videos from GCS"""
        logger.info("Downloading input files from GCS...")
        self.update_status('processing', 5, 'downloading')

        local_files = {}
        for key, gcs_path in input_files.items():
            local_path = self.work_dir / f"{key}.mp4"
            blob = self.bucket.blob(gcs_path)
            blob.download_to_filename(str(local_path))
            local_files[key] = local_path
            logger.info(f"Downloaded {key}: {local_path}")

        return local_files

    def process(self, input_files: Dict[str, str]) -> Dict[str, Any]:
        """
        Main processing pipeline
        Returns: dict with output GCS paths and metadata
        """
        try:
            # 1. Download inputs
            local_files = self.download_inputs(input_files)
            camera_both = local_files['camera_both']
            camera_host = local_files['camera_host']

            # 2. Extract audio from main camera
            logger.info("Extracting audio...")
            self.update_status('processing', 10, 'extracting_audio')
            raw_audio = self.audio_processor.extract_audio(camera_both)

            # 3. Denoise and normalize audio
            logger.info("Denoising and normalizing audio...")
            self.update_status('processing', 15, 'denoising')
            clean_audio = self.audio_processor.denoise_and_normalize(raw_audio)

            # 4. Get video metadata
            logger.info("Analyzing video metadata...")
            video_meta_both = self.video_processor.get_metadata(camera_both)
            video_meta_host = self.video_processor.get_metadata(camera_host)
            duration = video_meta_both['duration']

            logger.info(f"Video duration: {duration}s, FPS: {video_meta_both['fps']}")

            # 5. Transcribe and diarize
            logger.info("Transcribing and diarizing audio...")
            self.update_status('processing', 25, 'transcribing')
            transcript_data = self.transcript_service.transcribe_and_diarize(clean_audio)

            # 6. Face detection and gaze annotation
            logger.info("Detecting faces and gaze...")
            self.update_status('processing', 45, 'face_detection')
            annotations_both = self.gaze_annotator.process_video(camera_both, 'both')
            annotations_host = self.gaze_annotator.process_video(camera_host, 'host')

            # Merge annotations
            annotations = {
                'camera_both': annotations_both,
                'camera_host': annotations_host,
                'duration': duration
            }

            # Save annotations to file
            annotations_file = self.work_dir / 'annotations.json'
            with open(annotations_file, 'w') as f:
                json.dump(annotations, f, indent=2)

            # 7. Generate edit plan with Claude
            logger.info("Generating edit plan with Claude AI...")
            self.update_status('processing', 60, 'edit_planning')

            edit_plan = None
            try:
                edit_plan = self.claude_client.generate_edit_plan(
                    transcript_data,
                    annotations,
                    video_meta_both
                )
            except Exception as e:
                logger.warning(f"Claude edit plan failed: {e}. Using heuristic fallback.")
                # Fallback to heuristic planner
                edit_plan = self.heuristic_planner.generate_plan(
                    transcript_data,
                    annotations,
                    video_meta_both
                )

            # Save edit plan
            edit_plan_file = self.work_dir / 'edit_plan.json'
            with open(edit_plan_file, 'w') as f:
                json.dump(edit_plan, f, indent=2)

            # 8. Render master video
            logger.info("Rendering master video...")
            self.update_status('processing', 70, 'rendering_master')
            master_output = self.renderer.render_master(
                camera_both,
                camera_host,
                clean_audio,
                edit_plan,
                transcript_data
            )

            # 9. Render shorts
            logger.info("Rendering short clips...")
            self.update_status('processing', 85, 'rendering_shorts')
            shorts_outputs = self.renderer.render_shorts(
                camera_both,
                camera_host,
                clean_audio,
                edit_plan,
                transcript_data
            )

            # 10. Upload outputs to GCS
            logger.info("Uploading outputs to GCS...")
            self.update_status('processing', 95, 'uploading')
            output_paths = self.upload_outputs(master_output, shorts_outputs)

            # 11. Prepare metadata
            metadata = {
                'youtube_meta': edit_plan.get('youtube_meta', {}),
                'chapters': edit_plan.get('chapters', []),
                'shorts': edit_plan.get('shorts', []),
                'quality_warnings': edit_plan.get('quality_warnings', []),
                'duration': duration,
                'processed_at': self.get_timestamp()
            }

            # 12. Finalize
            logger.info("Processing complete!")
            self.update_status(
                'completed',
                100,
                'completed',
                outputs=output_paths,
                metadata=metadata
            )

            # Cleanup
            self.cleanup()

            return {
                'outputs': output_paths,
                'metadata': metadata
            }

        except Exception as e:
            logger.error(f"Processing failed: {e}", exc_info=True)
            self.update_status('failed', 0, 'failed', error=str(e))
            self.cleanup()
            raise

    def upload_outputs(self, master_output: Path, shorts_outputs: list) -> Dict[str, str]:
        """Upload rendered videos to GCS and return paths"""
        output_paths = {}

        # Upload master
        master_gcs_path = f"jobs/{self.job_id}/outputs/master_final.mp4"
        blob = self.bucket.blob(master_gcs_path)
        blob.upload_from_filename(str(master_output))
        output_paths['master_final'] = master_gcs_path
        logger.info(f"Uploaded master: {master_gcs_path}")

        # Upload shorts
        for i, short_path in enumerate(shorts_outputs):
            short_gcs_path = f"jobs/{self.job_id}/outputs/short_{i}.mp4"
            blob = self.bucket.blob(short_gcs_path)
            blob.upload_from_filename(str(short_path))
            output_paths[f'short_{i}'] = short_gcs_path
            logger.info(f"Uploaded short {i}: {short_gcs_path}")

        return output_paths

    def cleanup(self):
        """Clean up temporary files"""
        try:
            shutil.rmtree(self.work_dir)
            logger.info(f"Cleaned up work directory: {self.work_dir}")
        except Exception as e:
            logger.warning(f"Cleanup failed: {e}")

    @staticmethod
    def get_timestamp():
        """Get ISO timestamp"""
        from datetime import datetime
        return datetime.utcnow().isoformat() + 'Z'


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(description='Podcast video processor worker')
    parser.add_argument('--job-id', required=True, help='Job ID')
    parser.add_argument('--camera-both', help='GCS path for camera_both')
    parser.add_argument('--camera-host', help='GCS path for camera_host')
    parser.add_argument('--callback-url', help='Callback URL for status updates')

    args = parser.parse_args()

    # Validate required env vars
    if not GCS_BUCKET_NAME:
        logger.error("GCS_BUCKET_NAME environment variable not set")
        sys.exit(1)

    # Build input files dict
    input_files = {
        'camera_both': args.camera_both or f"jobs/{args.job_id}/inputs/camera_both_audio.mp4",
        'camera_host': args.camera_host or f"jobs/{args.job_id}/inputs/camera_host_silent.mp4"
    }

    callback_url = args.callback_url or os.getenv('CALLBACK_URL')

    # Run worker
    worker = PodcastWorker(args.job_id, callback_url)
    worker.process(input_files)

    logger.info("Worker completed successfully")
    sys.exit(0)


if __name__ == '__main__':
    main()
