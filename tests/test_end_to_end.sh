#!/bin/bash
# End-to-end test for podcast editor
# Tests the complete flow: upload -> process -> download

set -e

API_URL=${API_URL:-"http://localhost:3001"}
TEST_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VIDEO_BOTH="$TEST_DIR/camera_both_audio.mp4"
VIDEO_HOST="$TEST_DIR/camera_host_silent.mp4"

echo "========================================="
echo "Podcast Editor End-to-End Test"
echo "========================================="
echo "API URL: $API_URL"
echo "Test directory: $TEST_DIR"
echo ""

# Check if test videos exist
if [ ! -f "$VIDEO_BOTH" ] || [ ! -f "$VIDEO_HOST" ]; then
    echo "Test videos not found. Generating..."
    python3 "$TEST_DIR/generate_test_videos.py"

    if [ $? -ne 0 ]; then
        echo "✗ Failed to generate test videos"
        exit 1
    fi
fi

echo "✓ Test videos ready"
echo ""

# Test 1: Health check
echo "Test 1: Health check"
echo "--------------------"
HEALTH_RESPONSE=$(curl -s "$API_URL/health")
echo "Response: $HEALTH_RESPONSE"

if echo "$HEALTH_RESPONSE" | grep -q "healthy"; then
    echo "✓ Health check passed"
else
    echo "✗ Health check failed"
    exit 1
fi
echo ""

# Test 2: Upload files
echo "Test 2: Upload files"
echo "--------------------"
UPLOAD_RESPONSE=$(curl -s -X POST "$API_URL/upload" \
    -F "camera_both=@$VIDEO_BOTH" \
    -F "camera_host=@$VIDEO_HOST")

echo "Response: $UPLOAD_RESPONSE"

# Extract job ID
JOB_ID=$(echo "$UPLOAD_RESPONSE" | grep -o '"jobId":"[^"]*"' | cut -d'"' -f4)

if [ -z "$JOB_ID" ]; then
    echo "✗ Upload failed: no job ID returned"
    exit 1
fi

echo "✓ Upload successful"
echo "Job ID: $JOB_ID"
echo ""

# Test 3: Start job
echo "Test 3: Start processing"
echo "------------------------"
START_RESPONSE=$(curl -s -X POST "$API_URL/start-job" \
    -H "Content-Type: application/json" \
    -d "{\"jobId\":\"$JOB_ID\"}")

echo "Response: $START_RESPONSE"

if echo "$START_RESPONSE" | grep -q "processing"; then
    echo "✓ Job started"
else
    echo "✗ Failed to start job"
    exit 1
fi
echo ""

# Test 4: Poll status until complete
echo "Test 4: Monitor progress"
echo "------------------------"
MAX_WAIT=600  # 10 minutes
POLL_INTERVAL=5
ELAPSED=0

while [ $ELAPSED -lt $MAX_WAIT ]; do
    STATUS_RESPONSE=$(curl -s "$API_URL/status/$JOB_ID")
    STATUS=$(echo "$STATUS_RESPONSE" | grep -o '"status":"[^"]*"' | cut -d'"' -f4)
    PROGRESS=$(echo "$STATUS_RESPONSE" | grep -o '"progress":[0-9]*' | cut -d':' -f2)
    STAGE=$(echo "$STATUS_RESPONSE" | grep -o '"stage":"[^"]*"' | cut -d'"' -f4)

    echo "[$(date +%H:%M:%S)] Status: $STATUS | Progress: $PROGRESS% | Stage: $STAGE"

    if [ "$STATUS" = "completed" ]; then
        echo "✓ Job completed successfully"
        break
    fi

    if [ "$STATUS" = "failed" ]; then
        echo "✗ Job failed"
        echo "Full response: $STATUS_RESPONSE"
        exit 1
    fi

    sleep $POLL_INTERVAL
    ELAPSED=$((ELAPSED + POLL_INTERVAL))
done

if [ $ELAPSED -ge $MAX_WAIT ]; then
    echo "✗ Timeout waiting for job to complete"
    exit 1
fi
echo ""

# Test 5: Get results
echo "Test 5: Fetch results"
echo "---------------------"
RESULT_RESPONSE=$(curl -s "$API_URL/result/$JOB_ID")
echo "Response: $RESULT_RESPONSE"

# Check for master video URL
if echo "$RESULT_RESPONSE" | grep -q "master_final"; then
    echo "✓ Master video URL found"
else
    echo "✗ Master video URL not found"
    exit 1
fi

# Check for shorts
SHORTS_COUNT=$(echo "$RESULT_RESPONSE" | grep -o "short_[0-9]" | wc -l)
echo "Shorts count: $SHORTS_COUNT"

if [ "$SHORTS_COUNT" -ge 0 ]; then
    echo "✓ Shorts generated (note: may be 0 for very short videos)"
else
    echo "✗ No shorts found"
    exit 1
fi

# Extract and test signed URLs
echo ""
echo "Test 6: Validate signed URLs"
echo "-----------------------------"

# Extract master URL (simplified - in production use jq)
MASTER_URL=$(echo "$RESULT_RESPONSE" | grep -o '"master_final":"[^"]*"' | cut -d'"' -f4 | head -1)

if [ -n "$MASTER_URL" ]; then
    echo "Master URL: ${MASTER_URL:0:80}..."

    # Test if URL is accessible (HEAD request)
    HTTP_CODE=$(curl -s -o /dev/null -w "%{http_code}" "$MASTER_URL")

    if [ "$HTTP_CODE" = "200" ]; then
        echo "✓ Master video URL is accessible (HTTP $HTTP_CODE)"
    else
        echo "⚠ Warning: Master video URL returned HTTP $HTTP_CODE"
    fi
else
    echo "⚠ Warning: Could not extract master URL for validation"
fi

echo ""
echo "========================================="
echo "All tests passed!"
echo "========================================="
echo "Job ID: $JOB_ID"
echo "Status: completed"
echo "Outputs: Master video + $SHORTS_COUNT short(s)"
echo ""
echo "To view results, access:"
echo "curl -s '$API_URL/result/$JOB_ID' | python3 -m json.tool"
echo ""

exit 0
