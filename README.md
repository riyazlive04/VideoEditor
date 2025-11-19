# Automatic Podcast Editor

A fully automated podcast video editor that accepts two camera angles and produces a professionally edited master video plus 2-5 short clips for YouTube/social media.

## Overview

This application automates the entire podcast editing workflow:
1. **Upload** two video files (dual-camera setup)
2. **Process** automatically: extract audio, denoise, transcribe, diarize, detect faces/gaze, generate intelligent edit plan
3. **Render** master video (16:9) with smart camera switching + 2-5 vertical shorts (9:16)
4. **Deliver** via signed Google Cloud Storage URLs

## Architecture

- **Frontend**: Next.js React app (simple upload UI + progress tracking)
- **Backend**: Node.js + Express API (handles uploads, job orchestration, GCS operations)
- **Worker**: Python processor (FFmpeg, MediaPipe, WhisperX, Claude AI)
- **Storage**: Google Cloud Storage
- **AI**: Claude API for intelligent edit planning

## Prerequisites

### Local Development
- Node.js 18+ and npm
- Python 3.9+
- FFmpeg 5.0+ (with libx264, AAC support)
- Docker (optional, for containerized deployment)

### Google Cloud Setup
1. Create a GCP project
2. Enable APIs:
   ```bash
   gcloud services enable storage-api.googleapis.com
   gcloud services enable run.googleapis.com
   ```
3. Create a service account with roles:
   - Storage Object Admin
   - Cloud Run Invoker (if using Cloud Run)
   ```bash
   gcloud iam service-accounts create podcast-editor \
     --display-name="Podcast Editor Service Account"

   gcloud projects add-iam-policy-binding YOUR_PROJECT_ID \
     --member="serviceAccount:podcast-editor@YOUR_PROJECT_ID.iam.gserviceaccount.com" \
     --role="roles/storage.objectAdmin"

   gcloud iam service-accounts keys create service-account-key.json \
     --iam-account=podcast-editor@YOUR_PROJECT_ID.iam.gserviceaccount.com
   ```
4. Create a GCS bucket:
   ```bash
   gsutil mb -p YOUR_PROJECT_ID -l US gs://YOUR_BUCKET_NAME
   ```

### API Keys
- **Claude API Key**: Get from https://console.anthropic.com/

## Local Development Setup

### 1. Install Dependencies

**Backend:**
```bash
cd backend
npm install
```

**Frontend:**
```bash
cd frontend
npm install
```

**Worker:**
```bash
cd worker
pip install -r requirements.txt
# Install FFmpeg if not already installed
# Ubuntu/Debian: sudo apt-get install ffmpeg
# macOS: brew install ffmpeg
```

### 2. Configure Environment Variables

**Backend** (`backend/.env`):
```bash
PORT=3001
GCS_BUCKET_NAME=your-bucket-name
GOOGLE_APPLICATION_CREDENTIALS=../service-account-key.json
WORKER_ENDPOINT=http://localhost:8080/process
NODE_ENV=development
```

**Frontend** (`frontend/.env.local`):
```bash
NEXT_PUBLIC_API_URL=http://localhost:3001
```

**Worker** (`worker/.env`):
```bash
GCS_BUCKET_NAME=your-bucket-name
GOOGLE_APPLICATION_CREDENTIALS=../service-account-key.json
ANTHROPIC_API_KEY=your-claude-api-key
WHISPER_MODEL=base
MAX_RETRIES=2
```

### 3. Run Services Locally

**Terminal 1 - Backend:**
```bash
cd backend
npm run dev
```

**Terminal 2 - Frontend:**
```bash
cd frontend
npm run dev
```

**Terminal 3 - Worker (for manual testing):**
```bash
cd worker
python worker.py --job-id test-123
```

### 4. Access Application
Open http://localhost:3000 in your browser.

## Usage

### Input Requirements
- **camera_both_audio.mp4**: Main camera with audio (guest + host visible)
- **camera_host_silent.mp4**: Host-only camera, silent or scratch audio

### Process Flow
1. Upload both videos via the UI
2. Click "PROCESS"
3. Monitor progress (transcription, face detection, editing, rendering)
4. Download results:
   - Master video (16:9, full edited podcast)
   - 2-5 short clips (9:16, vertical for social media)
   - Signed GCS URLs valid for 7 days

## Testing

### Generate Test Videos
```bash
cd tests
python generate_test_videos.py
```

This creates small synthetic test videos (~15 seconds) suitable for testing.

### Run End-to-End Test
```bash
cd tests
chmod +x test_end_to_end.sh
./test_end_to_end.sh
```

The test script:
- Generates test videos
- Uploads them via the API
- Triggers processing
- Polls for completion
- Validates outputs and signed URLs
- Exits with code 0 on success, non-zero on failure

### Unit Tests
```bash
cd tests
pytest test_worker.py -v
```

## Deployment to Google Cloud Run

### 1. Build and Push Docker Images

**Backend:**
```bash
cd backend
gcloud builds submit --tag gcr.io/YOUR_PROJECT_ID/podcast-editor-backend
```

**Worker:**
```bash
cd worker
gcloud builds submit --tag gcr.io/YOUR_PROJECT_ID/podcast-editor-worker
```

### 2. Deploy Services

**Backend API:**
```bash
gcloud run deploy podcast-editor-backend \
  --image gcr.io/YOUR_PROJECT_ID/podcast-editor-backend \
  --platform managed \
  --region us-central1 \
  --allow-unauthenticated \
  --memory 1Gi \
  --cpu 1 \
  --set-env-vars "GCS_BUCKET_NAME=your-bucket-name" \
  --service-account podcast-editor@YOUR_PROJECT_ID.iam.gserviceaccount.com
```

**Worker (Cloud Run Job):**
```bash
gcloud run jobs create podcast-editor-worker \
  --image gcr.io/YOUR_PROJECT_ID/podcast-editor-worker \
  --region us-central1 \
  --memory 8Gi \
  --cpu 2 \
  --task-timeout 3600 \
  --set-env-vars "GCS_BUCKET_NAME=your-bucket-name,ANTHROPIC_API_KEY=your-key" \
  --service-account podcast-editor@YOUR_PROJECT_ID.iam.gserviceaccount.com
```

### 3. Deploy Frontend to Vercel/Cloud Run

**Option A: Vercel (Recommended for Next.js)**
```bash
cd frontend
vercel --prod
```
Set environment variable: `NEXT_PUBLIC_API_URL=https://your-backend-url.run.app`

**Option B: Cloud Run**
```bash
cd frontend
docker build -t gcr.io/YOUR_PROJECT_ID/podcast-editor-frontend .
docker push gcr.io/YOUR_PROJECT_ID/podcast-editor-frontend
gcloud run deploy podcast-editor-frontend \
  --image gcr.io/YOUR_PROJECT_ID/podcast-editor-frontend \
  --platform managed \
  --region us-central1 \
  --allow-unauthenticated
```

### 4. Use Deployment Script

Alternatively, use the provided script:
```bash
cd infra
chmod +x deploy.sh
./deploy.sh YOUR_PROJECT_ID your-bucket-name your-claude-api-key
```

## Performance Optimization

### Cloud Run Configuration
- **Backend**: 1 vCPU, 1GB RAM (handles API requests and orchestration)
- **Worker**: 2-4 vCPU, 8-16GB RAM (FFmpeg rendering is CPU/memory intensive)
- **Timeout**: Set worker timeout to 3600s (1 hour) for long videos

### FFmpeg Optimization
- Uses stream copy (`-c copy`) when possible to avoid re-encoding
- Re-encodes only when necessary (scaling, cropping, concatenation)
- Uses libx264 with `-preset medium` for balance of speed/quality

### Caching
- Worker downloads videos once and processes locally
- Intermediate files stored in /tmp (cleaned after job)
- Consider using Cloud Storage Transfer Service for very large files

## Project Structure Details

### Backend (`backend/`)
- **server.js**: Express API with endpoints `/upload`, `/start-job`, `/status`, `/result`
- **gcs.js**: GCS helper functions (upload, download, signed URLs)
- **job-manager.js**: In-memory job status tracking (use Redis/Firestore for production)

### Worker (`worker/`)
- **worker.py**: Main orchestration script
- **audio_processor.py**: Audio extraction, denoising, loudness normalization
- **video_processor.py**: Video metadata extraction, frame analysis
- **gaze_annotator.py**: MediaPipe FaceMesh-based gaze detection
- **transcript_service.py**: WhisperX transcription + diarization
- **edit_planner.py**: Heuristic fallback edit planner
- **claude_client.py**: Claude API client for AI-powered edit planning
- **renderer.py**: FFmpeg command generation and execution
- **claude_prompt.txt**: Prompt template for Claude with JSON schema

### Frontend (`frontend/`)
- **pages/index.js**: Main upload and results page
- **components/UploadForm.jsx**: Dual file upload component
- **components/Progress.jsx**: Real-time progress display
- **components/Results.jsx**: Video previews and download links

## Troubleshooting

### FFmpeg Not Found
Install FFmpeg with required codecs:
```bash
# Ubuntu/Debian
sudo apt-get update && sudo apt-get install -y ffmpeg

# macOS
brew install ffmpeg

# Verify
ffmpeg -version
```

### MediaPipe Installation Issues
```bash
pip install --upgrade pip
pip install mediapipe==0.10.8
```

### WhisperX Issues
If WhisperX fails, the worker automatically falls back to standard Whisper:
```bash
pip install openai-whisper
```

For even faster processing (but less accurate diarization), set `WHISPER_MODEL=tiny` or `base`.

### GCS Permission Denied
Ensure service account has `roles/storage.objectAdmin` and the JSON key is correctly referenced:
```bash
export GOOGLE_APPLICATION_CREDENTIALS=/path/to/service-account-key.json
```

### Claude API Errors
- Verify API key is valid
- Check rate limits (retry logic built-in)
- If JSON parsing fails, worker falls back to heuristic planner

### Out of Memory
- Increase Cloud Run memory allocation
- Use smaller Whisper model (`tiny` or `base`)
- Process videos in shorter segments

## Advanced Configuration

### Custom Edit Logic
Modify `worker/claude_prompt.txt` to adjust:
- Camera switching thresholds
- Shorts selection criteria
- Chapter generation rules
- Quality warnings

### Subtitle Styling
Edit FFmpeg subtitle filter in `renderer.py`:
```python
subtitle_style = "FontName=Arial,FontSize=24,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,BorderStyle=1"
```

### Audio Enhancement
Adjust denoise and loudness settings in `audio_processor.py`:
```python
denoise_strength = 0.15  # 0.0 to 1.0
target_loudness = -16    # LUFS
```

## API Reference

### POST /upload
Upload video files to GCS.
```bash
curl -X POST http://localhost:3001/upload \
  -F "camera_both=@camera_both_audio.mp4" \
  -F "camera_host=@camera_host_silent.mp4"
```
Response: `{ "jobId": "uuid", "status": "uploaded" }`

### POST /start-job
Trigger worker processing.
```bash
curl -X POST http://localhost:3001/start-job \
  -H "Content-Type: application/json" \
  -d '{"jobId": "uuid"}'
```

### GET /status/:jobId
Get job progress.
```bash
curl http://localhost:3001/status/uuid
```
Response: `{ "jobId": "uuid", "status": "processing", "progress": 45, "stage": "rendering" }`

### GET /result/:jobId
Get final results with signed URLs.
```bash
curl http://localhost:3001/result/uuid
```

## License

MIT License - See LICENSE file for details.

## Contributing

Contributions welcome! Please open issues or pull requests.

## Support

For issues, questions, or feature requests, please open a GitHub issue.
