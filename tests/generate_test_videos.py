#!/usr/bin/env python3
"""
Generate synthetic test videos for podcast editor testing
Creates two small test videos (~15 seconds each)
"""

import subprocess
import sys
from pathlib import Path

OUTPUT_DIR = Path(__file__).parent
DURATION = 15  # seconds


def generate_test_video_with_audio():
    """
    Generate camera_both_audio.mp4 (with synthetic audio)
    Shows two colored rectangles (representing two people) with audio
    """
    output = OUTPUT_DIR / 'camera_both_audio.mp4'

    # Generate video with two colored rectangles and sine wave audio
    cmd = [
        'ffmpeg',
        '-f', 'lavfi',
        '-i', f'color=c=blue:s=1920x1080:d={DURATION}',
        '-f', 'lavfi',
        '-i', f'sine=frequency=440:duration={DURATION}',
        '-vf', (
            "drawbox=x=100:y=100:w=600:h=800:color=red@0.5:t=fill,"
            "drawbox=x=1220:y=100:w=600:h=800:color=green@0.5:t=fill,"
            "drawtext=text='CAMERA BOTH':fontsize=48:fontcolor=white:"
            "x=(w-text_w)/2:y=50"
        ),
        '-c:v', 'libx264',
        '-preset', 'fast',
        '-c:a', 'aac',
        '-b:a', '128k',
        '-t', str(DURATION),
        '-y',
        str(output)
    ]

    print(f"Generating {output}...")
    result = subprocess.run(cmd, capture_output=True, text=True)

    if result.returncode != 0:
        print(f"Error: {result.stderr}")
        return False

    print(f"✓ Created {output}")
    return True


def generate_test_video_silent():
    """
    Generate camera_host_silent.mp4 (silent, just video)
    Shows one colored rectangle (representing host)
    """
    output = OUTPUT_DIR / 'camera_host_silent.mp4'

    # Generate video with one colored rectangle, no audio
    cmd = [
        'ffmpeg',
        '-f', 'lavfi',
        '-i', f'color=c=darkblue:s=1920x1080:d={DURATION}',
        '-vf', (
            "drawbox=x=660:y=100:w=600:h=800:color=yellow@0.5:t=fill,"
            "drawtext=text='CAMERA HOST':fontsize=48:fontcolor=white:"
            "x=(w-text_w)/2:y=50"
        ),
        '-c:v', 'libx264',
        '-preset', 'fast',
        '-an',  # No audio
        '-t', str(DURATION),
        '-y',
        str(output)
    ]

    print(f"Generating {output}...")
    result = subprocess.run(cmd, capture_output=True, text=True)

    if result.returncode != 0:
        print(f"Error: {result.stderr}")
        return False

    print(f"✓ Created {output}")
    return True


def verify_videos():
    """
    Verify generated videos
    """
    both = OUTPUT_DIR / 'camera_both_audio.mp4'
    host = OUTPUT_DIR / 'camera_host_silent.mp4'

    if not both.exists():
        print(f"✗ Missing: {both}")
        return False

    if not host.exists():
        print(f"✗ Missing: {host}")
        return False

    print("\n✓ Test videos generated successfully!")
    print(f"  - {both} ({both.stat().st_size / 1024:.1f} KB)")
    print(f"  - {host} ({host.stat().st_size / 1024:.1f} KB)")
    return True


def main():
    print("Generating test videos for podcast editor...")
    print(f"Output directory: {OUTPUT_DIR}\n")

    # Check if FFmpeg is available
    try:
        subprocess.run(['ffmpeg', '-version'], capture_output=True, check=True)
    except (subprocess.CalledProcessError, FileNotFoundError):
        print("Error: FFmpeg not found. Please install FFmpeg first.")
        sys.exit(1)

    # Generate videos
    success = True
    success &= generate_test_video_with_audio()
    success &= generate_test_video_silent()

    if success:
        success &= verify_videos()

    sys.exit(0 if success else 1)


if __name__ == '__main__':
    main()
