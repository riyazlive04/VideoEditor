"""
Face detection and gaze annotation using MediaPipe
"""

import cv2
import mediapipe as mp
import numpy as np
import logging
from pathlib import Path
from typing import Dict, List, Any
from tqdm import tqdm

logger = logging.getLogger(__name__)


class GazeAnnotator:
    """Detect faces and compute gaze scores per second"""

    def __init__(self, work_dir: Path):
        self.work_dir = work_dir
        self.mp_face_mesh = mp.solutions.face_mesh
        self.face_mesh = self.mp_face_mesh.FaceMesh(
            static_image_mode=False,
            max_num_faces=2,
            refine_landmarks=True,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5
        )

    def process_video(self, video_path: Path, camera_name: str) -> List[Dict[str, Any]]:
        """
        Process video and return per-second annotations
        Returns list of dicts with timestamp, faces_detected, gaze_scores
        """
        logger.info(f"Processing video for gaze annotation: {video_path}")

        cap = cv2.VideoCapture(str(video_path))
        fps = cap.get(cv2.CAP_PROP_FPS)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        duration = total_frames / fps

        logger.info(f"Video: {total_frames} frames, {fps} fps, {duration:.1f}s")

        annotations = []
        frame_idx = 0

        # Sample one frame per second
        sample_interval = int(fps)

        pbar = tqdm(total=int(duration), desc=f"Analyzing {camera_name}")

        while cap.isOpened():
            ret, frame = cap.read()
            if not ret:
                break

            # Process only one frame per second
            if frame_idx % sample_interval == 0:
                timestamp = frame_idx / fps
                annotation = self.process_frame(frame, timestamp)
                annotations.append(annotation)
                pbar.update(1)

            frame_idx += 1

        cap.release()
        pbar.close()

        logger.info(f"Processed {len(annotations)} second samples")
        return annotations

    def process_frame(self, frame: np.ndarray, timestamp: float) -> Dict[str, Any]:
        """
        Process a single frame and return annotation
        """
        # Convert BGR to RGB
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        height, width, _ = frame.shape

        # Detect faces
        results = self.face_mesh.process(rgb_frame)

        annotation = {
            'timestamp': round(timestamp, 2),
            'faces': []
        }

        if results.multi_face_landmarks:
            for face_landmarks in results.multi_face_landmarks:
                # Compute face bounding box center
                x_coords = [lm.x for lm in face_landmarks.landmark]
                y_coords = [lm.y for lm in face_landmarks.landmark]

                face_center_x = np.mean(x_coords)
                face_center_y = np.mean(y_coords)

                # Frame center is (0.5, 0.5)
                # Gaze score: distance from center (0 = centered, 1 = edge)
                distance = np.sqrt(
                    (face_center_x - 0.5) ** 2 +
                    (face_center_y - 0.5) ** 2
                )

                # Normalize to 0-1 range (max distance from center is ~0.7)
                gaze_score = min(distance / 0.7, 1.0)

                # Face size (for detecting if person is visible)
                face_width = max(x_coords) - min(x_coords)
                face_height = max(y_coords) - min(y_coords)
                face_size = (face_width * face_height) ** 0.5

                annotation['faces'].append({
                    'center_x': round(face_center_x, 3),
                    'center_y': round(face_center_y, 3),
                    'gaze_score': round(gaze_score, 3),
                    'face_size': round(face_size, 3)
                })

        return annotation

    def get_gaze_score_at_time(self, annotations: List[Dict], timestamp: float) -> float:
        """
        Get gaze score at specific timestamp (for primary face)
        Returns gaze_score (0-1) or 1.0 if no face detected
        """
        # Find closest annotation
        closest = min(annotations, key=lambda a: abs(a['timestamp'] - timestamp))

        if closest['faces']:
            # Return gaze score of first (primary) face
            return closest['faces'][0]['gaze_score']
        else:
            # No face detected = worst gaze score
            return 1.0

    def __del__(self):
        """Cleanup"""
        if hasattr(self, 'face_mesh'):
            self.face_mesh.close()
