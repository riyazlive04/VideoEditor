"""
Audio transcription and speaker diarization using Whisper
"""

import os
import logging
import json
from pathlib import Path
from typing import Dict, List, Any
import whisper

logger = logging.getLogger(__name__)


class TranscriptService:
    """Transcribe audio and perform speaker diarization"""

    def __init__(self, work_dir: Path):
        self.work_dir = work_dir
        self.model_name = os.getenv('WHISPER_MODEL', 'base')

        # Load Whisper model
        logger.info(f"Loading Whisper model: {self.model_name}")
        self.model = whisper.load_model(self.model_name)

    def transcribe_and_diarize(self, audio_path: Path) -> Dict[str, Any]:
        """
        Transcribe audio and attempt speaker diarization
        Returns dict with segments, full_text, speakers
        """
        logger.info(f"Transcribing audio: {audio_path}")

        # Transcribe with Whisper
        result = self.model.transcribe(
            str(audio_path),
            language='en',
            task='transcribe',
            verbose=False,
            word_timestamps=True  # Get word-level timestamps
        )

        # Extract segments
        segments = []
        for seg in result['segments']:
            segments.append({
                'start': round(seg['start'], 2),
                'end': round(seg['end'], 2),
                'text': seg['text'].strip(),
                'speaker': self._infer_speaker(seg)  # Simple heuristic
            })

        # Full text
        full_text = result['text'].strip()

        transcript_data = {
            'segments': segments,
            'full_text': full_text,
            'language': result.get('language', 'en')
        }

        # Save transcript
        transcript_file = self.work_dir / 'transcript.json'
        with open(transcript_file, 'w') as f:
            json.dump(transcript_data, f, indent=2)

        logger.info(f"Transcription complete: {len(segments)} segments")
        return transcript_data

    def _infer_speaker(self, segment: Dict) -> str:
        """
        Simple speaker inference based on patterns
        In production, use pyannote.audio or similar for proper diarization
        For now, alternate between SPEAKER_0 and SPEAKER_1 based on pauses
        """
        # This is a placeholder - in real implementation:
        # 1. Use pyannote.audio for diarization
        # 2. Or use WhisperX which includes diarization
        # 3. Or analyze audio features (pitch, energy) to separate speakers

        # Simple heuristic: alternate speakers on longer pauses
        # For demo purposes, assign based on segment index
        segment_id = segment.get('id', 0)
        return f"SPEAKER_{segment_id % 2}"

    def transcribe_with_whisperx(self, audio_path: Path) -> Dict[str, Any]:
        """
        Alternative: Use WhisperX for better diarization
        This requires additional setup: pip install whisperx
        """
        try:
            import whisperx
            import torch

            device = "cuda" if torch.cuda.is_available() else "cpu"
            compute_type = "float16" if device == "cuda" else "int8"

            # 1. Transcribe with WhisperX
            model = whisperx.load_model(
                self.model_name,
                device,
                compute_type=compute_type
            )

            audio = whisperx.load_audio(str(audio_path))
            result = model.transcribe(audio, batch_size=16)

            # 2. Align whisper output
            model_a, metadata = whisperx.load_align_model(
                language_code=result["language"],
                device=device
            )
            result = whisperx.align(
                result["segments"],
                model_a,
                metadata,
                audio,
                device
            )

            # 3. Diarize
            diarize_model = whisperx.DiarizationPipeline(
                use_auth_token=os.getenv('HF_TOKEN'),
                device=device
            )
            diarize_segments = diarize_model(audio)
            result = whisperx.assign_word_speakers(diarize_segments, result)

            # Format output
            segments = []
            for seg in result['segments']:
                segments.append({
                    'start': round(seg['start'], 2),
                    'end': round(seg['end'], 2),
                    'text': seg['text'].strip(),
                    'speaker': seg.get('speaker', 'SPEAKER_0')
                })

            return {
                'segments': segments,
                'full_text': ' '.join(s['text'] for s in segments),
                'language': result.get('language', 'en')
            }

        except ImportError:
            logger.warning("WhisperX not available, using standard Whisper")
            return self.transcribe_and_diarize(audio_path)
        except Exception as e:
            logger.error(f"WhisperX failed: {e}, falling back to standard Whisper")
            return self.transcribe_and_diarize(audio_path)
