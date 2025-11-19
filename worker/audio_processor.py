"""
Audio extraction, denoising, and normalization
"""

import subprocess
import logging
from pathlib import Path

logger = logging.getLogger(__name__)


class AudioProcessor:
    """Handles audio extraction and enhancement"""

    def __init__(self, work_dir: Path):
        self.work_dir = work_dir

    def extract_audio(self, video_path: Path) -> Path:
        """
        Extract audio from video as WAV
        Returns path to extracted audio file
        """
        output_path = self.work_dir / 'audio_raw.wav'

        cmd = [
            'ffmpeg', '-i', str(video_path),
            '-vn',  # No video
            '-acodec', 'pcm_s16le',  # PCM 16-bit
            '-ar', '16000',  # 16kHz sample rate (good for speech)
            '-ac', '1',  # Mono
            '-y',  # Overwrite
            str(output_path)
        ]

        logger.info(f"Extracting audio: {' '.join(cmd)}")
        result = subprocess.run(cmd, capture_output=True, text=True)

        if result.returncode != 0:
            logger.error(f"FFmpeg error: {result.stderr}")
            raise RuntimeError(f"Audio extraction failed: {result.stderr}")

        logger.info(f"Audio extracted: {output_path}")
        return output_path

    def denoise_and_normalize(self, audio_path: Path) -> Path:
        """
        Apply denoising and loudness normalization
        Returns path to cleaned audio file
        """
        output_path = self.work_dir / 'audio_clean.wav'

        # Two-pass: denoise + loudness normalize
        # First pass: denoise with afftdn filter
        temp_denoised = self.work_dir / 'audio_denoised.wav'

        denoise_cmd = [
            'ffmpeg', '-i', str(audio_path),
            '-af', 'afftdn=nf=-20',  # FFT denoise, noise floor -20dB
            '-y',
            str(temp_denoised)
        ]

        logger.info("Applying denoise filter...")
        result = subprocess.run(denoise_cmd, capture_output=True, text=True)

        if result.returncode != 0:
            logger.warning(f"Denoise failed, using original: {result.stderr}")
            temp_denoised = audio_path

        # Second pass: loudness normalization
        normalize_cmd = [
            'ffmpeg', '-i', str(temp_denoised),
            '-af', 'loudnorm=I=-16:TP=-1.5:LRA=11',  # EBU R128 loudness
            '-ar', '48000',  # Upsample to 48kHz for final output
            '-ac', '2',  # Stereo for final output
            '-y',
            str(output_path)
        ]

        logger.info("Applying loudness normalization...")
        result = subprocess.run(normalize_cmd, capture_output=True, text=True)

        if result.returncode != 0:
            logger.error(f"Normalization error: {result.stderr}")
            raise RuntimeError(f"Audio normalization failed: {result.stderr}")

        logger.info(f"Audio cleaned and normalized: {output_path}")
        return output_path

    def compute_sync_offset(self, audio1: Path, audio2: Path) -> float:
        """
        Compute time offset between two audio tracks using cross-correlation
        Returns offset in seconds (positive if audio2 is ahead)
        This is useful if camera_host has scratch audio for sync
        """
        try:
            import numpy as np
            from scipy import signal
            from pydub import AudioSegment

            # Load first 30 seconds of each audio
            a1 = AudioSegment.from_wav(str(audio1))[:30000]
            a2 = AudioSegment.from_wav(str(audio2))[:30000]

            # Convert to numpy arrays
            samples1 = np.array(a1.get_array_of_samples(), dtype=np.float32)
            samples2 = np.array(a2.get_array_of_samples(), dtype=np.float32)

            # Normalize
            samples1 = samples1 / np.max(np.abs(samples1))
            samples2 = samples2 / np.max(np.abs(samples2))

            # Cross-correlation
            correlation = signal.correlate(samples1, samples2, mode='full')
            lags = signal.correlation_lags(len(samples1), len(samples2), mode='full')

            # Find peak
            lag = lags[np.argmax(correlation)]
            offset = lag / a1.frame_rate

            logger.info(f"Computed sync offset: {offset:.3f}s")
            return offset

        except Exception as e:
            logger.warning(f"Sync offset computation failed: {e}. Assuming zero offset.")
            return 0.0
