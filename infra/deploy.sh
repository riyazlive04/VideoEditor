#!/bin/bash
# Deployment script for podcast editor to Google Cloud Run

set -e

# Check arguments
if [ "$#" -ne 3 ]; then
    echo "Usage: $0 PROJECT_ID BUCKET_NAME ANTHROPIC_API_KEY"
    echo "Example: $0 my-project my-bucket sk-ant-xxx"
    exit 1
fi

PROJECT_ID=$1
BUCKET_NAME=$2
ANTHROPIC_API_KEY=$3
REGION="us-central1"

echo "========================================="
echo "Deploying Podcast Editor to Cloud Run"
echo "========================================="
echo "Project: $PROJECT_ID"
echo "Bucket: $BUCKET_NAME"
echo "Region: $REGION"
echo ""

# Set project
gcloud config set project $PROJECT_ID

# Enable required APIs
echo "Enabling required APIs..."
gcloud services enable \
    cloudbuild.googleapis.com \
    run.googleapis.com \
    storage-api.googleapis.com \
    secretmanager.googleapis.com

# Create service account if it doesn't exist
echo "Setting up service account..."
SA_EMAIL="podcast-editor@${PROJECT_ID}.iam.gserviceaccount.com"

if ! gcloud iam service-accounts describe $SA_EMAIL &>/dev/null; then
    gcloud iam service-accounts create podcast-editor \
        --display-name="Podcast Editor Service Account"
fi

# Grant permissions
gcloud projects add-iam-policy-binding $PROJECT_ID \
    --member="serviceAccount:$SA_EMAIL" \
    --role="roles/storage.objectAdmin" \
    --condition=None

# Create bucket if it doesn't exist
echo "Setting up GCS bucket..."
if ! gsutil ls -b gs://$BUCKET_NAME &>/dev/null; then
    gsutil mb -p $PROJECT_ID -l $REGION gs://$BUCKET_NAME
fi

# Store Anthropic API key in Secret Manager
echo "Storing secrets..."
if ! gcloud secrets describe anthropic-api-key &>/dev/null; then
    echo -n "$ANTHROPIC_API_KEY" | gcloud secrets create anthropic-api-key \
        --data-file=- \
        --replication-policy="automatic"
fi

# Grant service account access to secret
gcloud secrets add-iam-policy-binding anthropic-api-key \
    --member="serviceAccount:$SA_EMAIL" \
    --role="roles/secretmanager.secretAccessor"

# Build and deploy backend
echo ""
echo "Building backend image..."
cd ../backend
gcloud builds submit --tag gcr.io/$PROJECT_ID/podcast-editor-backend

echo "Deploying backend service..."
gcloud run deploy podcast-editor-backend \
    --image gcr.io/$PROJECT_ID/podcast-editor-backend \
    --platform managed \
    --region $REGION \
    --allow-unauthenticated \
    --memory 1Gi \
    --cpu 1 \
    --timeout 300 \
    --set-env-vars "GCS_BUCKET_NAME=$BUCKET_NAME,NODE_ENV=production,USE_CLOUD_RUN_JOBS=true" \
    --service-account $SA_EMAIL

# Get backend URL
BACKEND_URL=$(gcloud run services describe podcast-editor-backend \
    --region $REGION \
    --format='value(status.url)')

echo "Backend deployed at: $BACKEND_URL"

# Build and deploy worker
echo ""
echo "Building worker image..."
cd ../worker
gcloud builds submit --tag gcr.io/$PROJECT_ID/podcast-editor-worker

echo "Deploying worker job..."
gcloud run jobs create podcast-editor-worker \
    --image gcr.io/$PROJECT_ID/podcast-editor-worker \
    --region $REGION \
    --memory 8Gi \
    --cpu 2 \
    --task-timeout 3600 \
    --max-retries 1 \
    --set-env-vars "GCS_BUCKET_NAME=$BUCKET_NAME,WHISPER_MODEL=base,MAX_RETRIES=2" \
    --set-secrets "ANTHROPIC_API_KEY=anthropic-api-key:latest" \
    --service-account $SA_EMAIL

echo ""
echo "========================================="
echo "Deployment complete!"
echo "========================================="
echo "Backend URL: $BACKEND_URL"
echo "GCS Bucket: gs://$BUCKET_NAME"
echo ""
echo "Next steps:"
echo "1. Update frontend env var: NEXT_PUBLIC_API_URL=$BACKEND_URL"
echo "2. Deploy frontend to Vercel or Cloud Run"
echo "3. Test the application"
echo ""
echo "To execute a worker job manually:"
echo "gcloud run jobs execute podcast-editor-worker \\"
echo "  --region $REGION \\"
echo "  --args='--job-id=test-123'"
echo ""
