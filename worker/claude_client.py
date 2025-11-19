"""
Claude API client for AI-powered edit planning
"""

import os
import json
import logging
from pathlib import Path
from typing import Dict, Any
from anthropic import Anthropic

logger = logging.getLogger(__name__)


class ClaudeClient:
    """Client for Claude AI edit plan generation"""

    def __init__(self):
        self.api_key = os.getenv('ANTHROPIC_API_KEY')
        if not self.api_key:
            logger.warning("ANTHROPIC_API_KEY not set, Claude features will be unavailable")
            self.client = None
        else:
            self.client = Anthropic(api_key=self.api_key)

        # Load prompt template
        prompt_file = Path(__file__).parent / 'claude_prompt.txt'
        with open(prompt_file, 'r') as f:
            self.prompt_template = f.read()

    def generate_edit_plan(
        self,
        transcript_data: Dict,
        annotations: Dict,
        video_meta: Dict
    ) -> Dict[str, Any]:
        """
        Generate edit plan using Claude
        Returns structured JSON with edit plan, shorts, metadata
        """
        if not self.client:
            raise RuntimeError("Claude client not initialized (missing API key)")

        logger.info("Generating edit plan with Claude...")

        # Prepare input data
        input_data = {
            'transcript': transcript_data,
            'annotations': annotations,
            'video_meta': video_meta
        }

        # Build prompt
        prompt = self.prompt_template.replace(
            '{{INPUT_DATA}}',
            json.dumps(input_data, indent=2)
        )

        # Call Claude API with retry logic
        max_retries = int(os.getenv('MAX_RETRIES', '2'))
        last_error = None

        for attempt in range(max_retries):
            try:
                logger.info(f"Claude API call (attempt {attempt + 1}/{max_retries})")

                response = self.client.messages.create(
                    model="claude-3-5-sonnet-20241022",
                    max_tokens=4096,
                    temperature=0.3,  # Lower temperature for more deterministic output
                    messages=[{
                        "role": "user",
                        "content": prompt
                    }]
                )

                # Extract response text
                response_text = response.content[0].text

                # Parse JSON from response
                edit_plan = self._parse_json_response(response_text)

                # Validate edit plan
                self._validate_edit_plan(edit_plan, video_meta['duration'])

                logger.info("Edit plan generated successfully")
                return edit_plan

            except Exception as e:
                last_error = e
                logger.warning(f"Claude attempt {attempt + 1} failed: {e}")

        # All retries failed
        logger.error(f"Claude edit plan generation failed after {max_retries} attempts")
        raise RuntimeError(f"Claude API failed: {last_error}")

    def _parse_json_response(self, response_text: str) -> Dict[str, Any]:
        """
        Parse JSON from Claude response
        Handles markdown code blocks and extra text
        """
        # Try to find JSON in code block
        if '```json' in response_text:
            start = response_text.find('```json') + 7
            end = response_text.find('```', start)
            json_str = response_text[start:end].strip()
        elif '```' in response_text:
            start = response_text.find('```') + 3
            end = response_text.find('```', start)
            json_str = response_text[start:end].strip()
        else:
            json_str = response_text.strip()

        # Parse JSON
        try:
            return json.loads(json_str)
        except json.JSONDecodeError as e:
            logger.error(f"JSON parse error: {e}")
            logger.error(f"Response text: {response_text[:500]}")
            raise

    def _validate_edit_plan(self, plan: Dict, duration: float):
        """
        Validate edit plan structure and constraints
        """
        required_fields = ['edit_plan', 'shorts', 'youtube_meta']

        for field in required_fields:
            if field not in plan:
                raise ValueError(f"Missing required field: {field}")

        # Validate edit_plan segments
        for segment in plan.get('edit_plan', []):
            if segment['start'] < 0 or segment['end'] > duration:
                logger.warning(
                    f"Segment time out of bounds: {segment['start']}-{segment['end']}"
                )

            if segment['start'] >= segment['end']:
                raise ValueError(
                    f"Invalid segment: start >= end ({segment['start']} >= {segment['end']})"
                )

        # Validate shorts count (2-5)
        shorts_count = len(plan.get('shorts', []))
        if shorts_count < 2 or shorts_count > 5:
            logger.warning(f"Shorts count {shorts_count} outside recommended range (2-5)")

        # Validate shorts duration (15-60s)
        for short in plan.get('shorts', []):
            duration = short['end'] - short['start']
            if duration < 15 or duration > 60:
                logger.warning(f"Short duration {duration}s outside range (15-60s)")

        logger.info("Edit plan validation passed")
