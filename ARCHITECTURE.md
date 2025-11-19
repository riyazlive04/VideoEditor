# Architecture Overview

## System Design

```
┌─────────────┐         ┌──────────────┐         ┌──────────────┐
│   Frontend  │────────▶│   Backend    │────────▶│    Worker    │
│  (Next.js)  │         │  (Node.js)   │         │   (Python)   │
└─────────────┘         └──────────────┘         └──────────────┘
      │                        │                         │
      │                        ▼                         ▼
      │                 ┌──────────────┐         ┌──────────────┐
      └────────────────▶│     GCS      │◀────────│   Claude AI  │
                        │  (Storage)   │         │     API      │
                        └──────────────┘         └──────────────┘
```

## Components

### Frontend (Next.js + React)
**Path:** `frontend/`

- **Purpose:** User interface for uploading videos and viewing results
- **Technology:** Next.js 14, React 18
- **Key Files:**
  - `pages/index.js` - Main UI orchestration
  - `components/UploadForm.jsx` - Dual file upload
  - `components/Progress.jsx` - Real-time status polling
  - `components/Results.jsx` - Video player and download links
- **Deployment:** Vercel (recommended) or Cloud Run
- **Environment:** `NEXT_PUBLIC_API_URL`

### Backend API (Node.js + Express)
**Path:** `backend/`

- **Purpose:** Handle uploads, orchestrate jobs, manage GCS
- **Technology:** Node.js 18, Express, @google-cloud/storage
- **Key Files:**
  - `server.js` - API endpoints (/upload, /start-job, /status, /result)
  - `gcs.js` - GCS operations (upload, download, signed URLs)
  - `job-manager.js` - In-memory job tracking (use Redis in prod)
- **Deployment:** Cloud Run (1 vCPU, 1GB RAM)
- **Environment:** `GCS_BUCKET_NAME`, `GOOGLE_APPLICATION_CREDENTIALS`

**API Endpoints:**
- `POST /upload` - Upload video files to GCS
- `POST /start-job` - Trigger worker processing
- `GET /status/:jobId` - Get job progress
- `GET /result/:jobId` - Get final results with signed URLs
- `POST /worker-callback` - Worker status updates

### Worker (Python)
**Path:** `worker/`

- **Purpose:** Video processing pipeline
- **Technology:** Python 3.9, FFmpeg, MediaPipe, Whisper, Claude API
- **Key Files:**
  - `worker.py` - Main orchestrator
  - `audio_processor.py` - FFmpeg audio extraction/denoising
  - `video_processor.py` - Metadata extraction
  - `gaze_annotator.py` - MediaPipe face detection
  - `transcript_service.py` - Whisper transcription
  - `claude_client.py` - AI edit plan generation
  - `edit_planner.py` - Heuristic fallback
  - `renderer.py` - FFmpeg video rendering
  - `claude_prompt.txt` - Prompt template with JSON schema
- **Deployment:** Cloud Run Jobs (2-4 vCPU, 8-16GB RAM)
- **Environment:** `ANTHROPIC_API_KEY`, `WHISPER_MODEL`

**Processing Pipeline:**
1. Download inputs from GCS
2. Extract audio → Denoise → Normalize
3. Transcribe with Whisper
4. Detect faces and compute gaze scores (MediaPipe)
5. Generate edit plan (Claude or heuristic)
6. Render master video (16:9)
7. Render shorts (9:16, vertical)
8. Upload outputs to GCS
9. Return signed URLs

## Data Flow

### 1. Upload Phase
```
User → Frontend → Backend → GCS
                    ↓
              Create Job ID
                    ↓
              Job Manager
```

### 2. Processing Phase
```
Backend → Trigger Worker
            ↓
Worker:
  ├─ Download from GCS
  ├─ Extract Audio
  ├─ Denoise (FFmpeg afftdn + loudnorm)
  ├─ Transcribe (Whisper)
  ├─ Face Detection (MediaPipe)
  ├─ Edit Plan (Claude API)
  ├─ Render Master (FFmpeg)
  ├─ Render Shorts (FFmpeg)
  └─ Upload to GCS
      ↓
Callback to Backend
```

### 3. Result Phase
```
Frontend → Backend → Get signed URLs from GCS
            ↓
    Return to User
```

## Key Algorithms

### Camera Switching Logic
Deterministic rules for multi-camera editing:

```python
if host_gaze_score <= 0.35:
    use camera_host  # Host looking at camera
elif host_gaze_score > 0.35 and guest_visible:
    use camera_both  # Conversation
else:
    use camera_both  # Default
```

- **Gaze Score:** 0 = centered, 1 = edge of frame
- **Threshold:** 0.35 (tunable in `edit_planner.py`)
- **Min Segment:** 2 seconds to avoid rapid cuts

### Shorts Selection
Scores segments based on:
- **Text Length:** Longer segments have more content
- **Gaze Quality:** Centered faces (inverted gaze_score)
- **Position:** Middle 60% of video preferred
- **Combined Score:** `0.4*text + 0.3*gaze + 0.3*position`

Selects top 2-5 segments, 15-60 seconds each.

### Audio Processing
```bash
# Extract
ffmpeg -i video.mp4 -vn -ar 16000 -ac 1 audio.wav

# Denoise
ffmpeg -i audio.wav -af afftdn=nf=-20 denoised.wav

# Normalize
ffmpeg -i denoised.wav -af loudnorm=I=-16:TP=-1.5:LRA=11 clean.wav
```

### Video Rendering
**Master (16:9):**
- Segment by camera
- Concatenate segments
- Attach cleaned audio
- Encode: libx264, CRF 23

**Shorts (9:16):**
- Crop to 9:16 (center)
- Scale to 1080x1920
- Extract audio segment
- Encode: libx264, CRF 23

## AI Integration

### Claude API Usage
**Purpose:** Generate intelligent edit plan from transcript + annotations

**Prompt Structure:**
```
INPUT:
- Transcript (segments with timestamps, speakers)
- Annotations (per-second gaze scores)
- Video metadata (duration, fps, resolution)

OUTPUT (Strict JSON):
- edit_plan: Array of camera switching segments
- shorts: 2-5 highlight clips
- chapters: Chapter markers
- youtube_meta: Title, description, tags
- quality_warnings: Issues detected
```

**Fallback:** If Claude fails, uses heuristic planner with same logic.

**Cost Optimization:**
- Use Sonnet model (balance of cost/quality)
- Temperature 0.3 for deterministic output
- Max 2 retries
- Fallback to free heuristic method

## Storage Strategy

### GCS Structure
```
gs://bucket/
├─ jobs/
│  ├─ {job-id}/
│  │  ├─ inputs/
│  │  │  ├─ camera_both_audio.mp4
│  │  │  └─ camera_host_silent.mp4
│  │  └─ outputs/
│  │     ├─ master_final.mp4
│  │     ├─ short_0.mp4
│  │     ├─ short_1.mp4
│  │     └─ ...
```

### Signed URLs
- **Expiration:** 7 days
- **Type:** Read-only
- **Generation:** On-demand in `/result` endpoint

## Scalability Considerations

### Current Limitations
- **Job Manager:** In-memory (not persistent)
- **Concurrency:** Single worker per job
- **Storage:** No cleanup of old jobs

### Production Improvements
1. **Replace in-memory job manager with:**
   - Redis (fast, ephemeral)
   - Firestore (persistent, serverless)
   - PostgreSQL (relational, complex queries)

2. **Add job queue:**
   - Cloud Tasks
   - Pub/Sub + Cloud Run
   - Bull (Redis-based)

3. **Implement storage lifecycle:**
   - Auto-delete jobs older than 30 days
   - Archive to Coldline storage

4. **Add monitoring:**
   - Cloud Logging
   - Error reporting
   - Performance metrics

5. **Optimize costs:**
   - Use Spot VMs for batch processing
   - Implement request caching
   - Compress outputs

## Security

### Current Implementation
- Service account with minimal permissions (Storage Object Admin)
- No credentials in code
- Environment variable configuration
- Signed URLs for time-limited access

### Production Enhancements
- Add authentication (Firebase Auth, Auth0)
- Implement rate limiting
- Add input validation
- Scan uploads for malware
- Encrypt sensitive data
- Use Secret Manager for API keys (implemented in deploy script)

## Performance

### Benchmarks (estimated)
- **10-minute podcast:**
  - Upload: 1-2 minutes (depends on connection)
  - Processing: 3-5 minutes
  - Total: ~5-7 minutes

- **Breakdown:**
  - Audio extraction: 10s
  - Denoising: 30s
  - Transcription: 60-120s (depends on model)
  - Face detection: 20-40s
  - Claude API: 10-30s
  - Rendering master: 60-90s
  - Rendering shorts: 30-60s
  - Upload: 20-40s

### Optimization Tips
1. Use `base` Whisper model (faster, still accurate for podcasts)
2. Sample faces every 2 seconds instead of 1
3. Use FFmpeg stream copy when possible
4. Parallel rendering of shorts
5. Increase Cloud Run CPU/memory

## Technology Choices

### Why Node.js for Backend?
- Fast async I/O for file operations
- Excellent GCS SDK
- Easy integration with Next.js frontend
- Simple for API-only service

### Why Python for Worker?
- Best ML library ecosystem (Whisper, MediaPipe)
- FFmpeg-python for video processing
- Anthropic Python SDK
- NumPy/SciPy for audio analysis

### Why FFmpeg?
- Industry standard for video processing
- Fast, reliable, well-documented
- Supports all codecs and formats
- Available on all platforms

### Why MediaPipe?
- Fast face detection (60+ fps)
- Runs on CPU (no GPU required)
- Accurate landmark detection
- Google-maintained

### Why Whisper?
- State-of-art transcription
- Works offline
- Multiple model sizes
- Good language support

### Why Claude?
- Best at structured output (JSON)
- Follows instructions precisely
- Good reasoning for edit decisions
- Reliable API

## Testing Strategy

### Unit Tests
- `tests/test_worker.py` - Worker component tests
- Tests edit planner logic
- Validates camera switching rules
- Checks JSON schema compliance

### Integration Tests
- `tests/test_end_to_end.sh` - Full pipeline test
- Generates synthetic videos
- Tests API endpoints
- Validates outputs

### Manual Testing
- Upload real podcast videos
- Verify edit quality
- Check shorts selection
- Validate YouTube metadata

## Future Enhancements

### High Priority
- [ ] Add subtitle rendering (burn-in or SRT export)
- [ ] Implement proper speaker diarization (WhisperX or pyannote)
- [ ] Add progress streaming (WebSockets)
- [ ] Persistent job storage (Redis/Firestore)

### Medium Priority
- [ ] Custom branding (logos, intros, outros)
- [ ] Audio effects (compression, EQ)
- [ ] Multiple export formats
- [ ] Batch processing

### Low Priority
- [ ] Web-based video editor
- [ ] AI-generated thumbnails
- [ ] Automatic social media posting
- [ ] Analytics dashboard

## Conclusion

This architecture balances simplicity, scalability, and cost-effectiveness. It's production-ready for small to medium workloads and can be scaled up with the suggested improvements.
