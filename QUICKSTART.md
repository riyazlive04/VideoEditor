# Quick Start Guide

Get the podcast editor running in 5 minutes.

## Prerequisites

- Node.js 18+
- Python 3.9+
- FFmpeg
- Google Cloud account (for deployment)
- Anthropic API key

## Local Development (5 minutes)

### 1. Clone and Setup

```bash
cd podcast-editor
```

### 2. Set Environment Variables

Create `.env` files from examples:

```bash
# Backend
cp backend/.env.example backend/.env
# Edit backend/.env with your values

# Worker
cp worker/.env.example worker/.env
# Edit worker/.env with your values

# Frontend
cp frontend/.env.example frontend/.env.local
# Edit frontend/.env.local with your values
```

**Minimum required:**
- `GCS_BUCKET_NAME`: Your Google Cloud Storage bucket
- `GOOGLE_APPLICATION_CREDENTIALS`: Path to service account JSON
- `ANTHROPIC_API_KEY`: Your Claude API key

### 3. Install Dependencies

```bash
# Backend
cd backend && npm install && cd ..

# Frontend
cd frontend && npm install && cd ..

# Worker
cd worker && pip install -r requirements.txt && cd ..
```

### 4. Start Services

Open 3 terminals:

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

**Terminal 3 - Worker (optional for testing):**
```bash
cd worker
python worker.py --job-id test-123
```

### 5. Open Application

Visit http://localhost:3000

## Quick Test

Generate and process test videos:

```bash
# Generate test videos
cd tests
python generate_test_videos.py

# Run end-to-end test
./test_end_to_end.sh
```

## Docker Compose (Alternative)

```bash
# Set environment variables
export GCS_BUCKET_NAME=your-bucket
export ANTHROPIC_API_KEY=sk-ant-xxx

# Start all services
docker-compose up
```

Visit http://localhost:3000

## Production Deployment

See [README.md](README.md) for detailed Cloud Run deployment instructions.

Quick deploy:

```bash
cd infra
./deploy.sh YOUR_PROJECT_ID your-bucket-name sk-ant-xxx
```

## Troubleshooting

**"FFmpeg not found"**
```bash
# Ubuntu/Debian
sudo apt-get install ffmpeg

# macOS
brew install ffmpeg
```

**"GCS permission denied"**
- Verify service account has Storage Object Admin role
- Check GOOGLE_APPLICATION_CREDENTIALS path

**"Module not found"**
```bash
cd worker
pip install -r requirements.txt --upgrade
```

**Port already in use**
```bash
# Change ports in .env files
# Backend: PORT=3002
# Frontend: next dev -p 3001
```

## Next Steps

1. Upload your own podcast videos
2. Customize edit logic in `worker/claude_prompt.txt`
3. Adjust camera switching thresholds in `edit_planner.py`
4. Add custom subtitle styling in `renderer.py`

## Support

See [README.md](README.md) for full documentation.
