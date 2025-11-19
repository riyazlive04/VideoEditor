require('dotenv').config();
const express = require('express');
const cors = require('cors');
const fileUpload = require('express-fileupload');
const { v4: uuidv4 } = require('uuid');
const path = require('path');
const gcs = require('./gcs');
const jobManager = require('./job-manager');
const axios = require('axios');

const app = express();
const PORT = process.env.PORT || 3001;
const WORKER_ENDPOINT = process.env.WORKER_ENDPOINT || 'http://localhost:8080/process';

// Middleware
app.use(cors());
app.use(express.json());
app.use(fileUpload({
  limits: { fileSize: 5 * 1024 * 1024 * 1024 }, // 5GB max
  useTempFiles: true,
  tempFileDir: '/tmp/'
}));

// Health check
app.get('/health', (req, res) => {
  res.json({ status: 'healthy', timestamp: new Date().toISOString() });
});

/**
 * POST /upload
 * Upload two video files to GCS and create a job
 * Expects: camera_both (file), camera_host (file)
 * Returns: { jobId, status, uploadedFiles }
 */
app.post('/upload', async (req, res) => {
  try {
    console.log('Received upload request');

    // Validate files
    if (!req.files || !req.files.camera_both || !req.files.camera_host) {
      return res.status(400).json({
        error: 'Both camera_both and camera_host files are required'
      });
    }

    const cameraBoth = req.files.camera_both;
    const cameraHost = req.files.camera_host;

    // Validate file types
    const validExtensions = ['.mp4', '.mov', '.avi', '.mkv'];
    const bothExt = path.extname(cameraBoth.name).toLowerCase();
    const hostExt = path.extname(cameraHost.name).toLowerCase();

    if (!validExtensions.includes(bothExt) || !validExtensions.includes(hostExt)) {
      return res.status(400).json({
        error: 'Invalid file type. Accepted: mp4, mov, avi, mkv'
      });
    }

    // Create job
    const jobId = uuidv4();
    console.log(`Created job: ${jobId}`);

    // Upload files to GCS
    console.log('Uploading files to GCS...');
    const gcsPathBoth = `jobs/${jobId}/inputs/camera_both_audio.mp4`;
    const gcsPathHost = `jobs/${jobId}/inputs/camera_host_silent.mp4`;

    await Promise.all([
      gcs.uploadFile(cameraBoth.tempFilePath, gcsPathBoth),
      gcs.uploadFile(cameraHost.tempFilePath, gcsPathHost)
    ]);

    console.log('Files uploaded successfully');

    // Initialize job status
    jobManager.createJob(jobId, {
      inputFiles: {
        camera_both: gcsPathBoth,
        camera_host: gcsPathHost
      },
      status: 'uploaded',
      progress: 0,
      stage: 'uploaded',
      createdAt: new Date().toISOString()
    });

    res.json({
      jobId,
      status: 'uploaded',
      uploadedFiles: {
        camera_both: gcsPathBoth,
        camera_host: gcsPathHost
      }
    });

  } catch (error) {
    console.error('Upload error:', error);
    res.status(500).json({
      error: 'Upload failed',
      message: error.message
    });
  }
});

/**
 * POST /start-job
 * Trigger worker to process the job
 * Body: { jobId }
 * Returns: { jobId, status }
 */
app.post('/start-job', async (req, res) => {
  try {
    const { jobId } = req.body;

    if (!jobId) {
      return res.status(400).json({ error: 'jobId is required' });
    }

    const job = jobManager.getJob(jobId);
    if (!job) {
      return res.status(404).json({ error: 'Job not found' });
    }

    if (job.status === 'processing' || job.status === 'completed') {
      return res.status(400).json({
        error: `Job already ${job.status}`,
        jobId,
        status: job.status
      });
    }

    console.log(`Starting job: ${jobId}`);
    jobManager.updateJob(jobId, {
      status: 'processing',
      stage: 'initializing',
      progress: 5
    });

    // Trigger worker (async, don't wait for completion)
    triggerWorker(jobId, job.inputFiles).catch(error => {
      console.error(`Worker error for job ${jobId}:`, error);
      jobManager.updateJob(jobId, {
        status: 'failed',
        error: error.message
      });
    });

    res.json({
      jobId,
      status: 'processing',
      message: 'Job started successfully'
    });

  } catch (error) {
    console.error('Start job error:', error);
    res.status(500).json({
      error: 'Failed to start job',
      message: error.message
    });
  }
});

/**
 * GET /status/:jobId
 * Get current job status and progress
 * Returns: { jobId, status, progress, stage, ... }
 */
app.get('/status/:jobId', (req, res) => {
  try {
    const { jobId } = req.params;
    const job = jobManager.getJob(jobId);

    if (!job) {
      return res.status(404).json({ error: 'Job not found' });
    }

    res.json({
      jobId,
      status: job.status,
      progress: job.progress || 0,
      stage: job.stage || 'unknown',
      error: job.error,
      createdAt: job.createdAt,
      completedAt: job.completedAt
    });

  } catch (error) {
    console.error('Status error:', error);
    res.status(500).json({
      error: 'Failed to get status',
      message: error.message
    });
  }
});

/**
 * GET /result/:jobId
 * Get final results with signed URLs
 * Returns: { jobId, status, outputs: { master, shorts, signedUrls } }
 */
app.get('/result/:jobId', async (req, res) => {
  try {
    const { jobId } = req.params;
    const job = jobManager.getJob(jobId);

    if (!job) {
      return res.status(404).json({ error: 'Job not found' });
    }

    if (job.status !== 'completed') {
      return res.status(400).json({
        error: 'Job not completed',
        status: job.status,
        progress: job.progress
      });
    }

    // Generate signed URLs for outputs (valid 7 days)
    const signedUrls = {};
    const expiresIn = 7 * 24 * 60 * 60 * 1000; // 7 days in ms

    if (job.outputs) {
      for (const [key, gcsPath] of Object.entries(job.outputs)) {
        signedUrls[key] = await gcs.getSignedUrl(gcsPath, expiresIn);
      }
    }

    res.json({
      jobId,
      status: job.status,
      outputs: job.outputs,
      signedUrls,
      metadata: job.metadata,
      completedAt: job.completedAt
    });

  } catch (error) {
    console.error('Result error:', error);
    res.status(500).json({
      error: 'Failed to get result',
      message: error.message
    });
  }
});

/**
 * POST /worker-callback
 * Callback endpoint for worker to update job status
 * Body: { jobId, status, progress, stage, outputs, metadata, error }
 */
app.post('/worker-callback', (req, res) => {
  try {
    const { jobId, status, progress, stage, outputs, metadata, error } = req.body;

    if (!jobId) {
      return res.status(400).json({ error: 'jobId is required' });
    }

    const job = jobManager.getJob(jobId);
    if (!job) {
      return res.status(404).json({ error: 'Job not found' });
    }

    const updates = {
      status,
      progress,
      stage,
      error
    };

    if (outputs) {
      updates.outputs = outputs;
    }

    if (metadata) {
      updates.metadata = metadata;
    }

    if (status === 'completed' || status === 'failed') {
      updates.completedAt = new Date().toISOString();
    }

    jobManager.updateJob(jobId, updates);
    console.log(`Job ${jobId} updated: ${status} - ${stage} (${progress}%)`);

    res.json({ success: true });

  } catch (error) {
    console.error('Callback error:', error);
    res.status(500).json({
      error: 'Callback failed',
      message: error.message
    });
  }
});

/**
 * Trigger worker to process job
 * This can be adapted for Cloud Run Jobs or direct HTTP call
 */
async function triggerWorker(jobId, inputFiles) {
  console.log(`Triggering worker for job ${jobId}`);

  if (process.env.USE_CLOUD_RUN_JOBS === 'true') {
    // For Cloud Run Jobs, trigger via gcloud or API
    // This is a placeholder - implement based on your deployment
    const { exec } = require('child_process');
    const command = `gcloud run jobs execute podcast-editor-worker \
      --region us-central1 \
      --args="--job-id=${jobId}"`;

    exec(command, (error, stdout, stderr) => {
      if (error) {
        console.error(`Cloud Run Job execution error: ${error}`);
        return;
      }
      console.log(`Cloud Run Job started: ${stdout}`);
    });

  } else {
    // For local/direct HTTP worker, call the endpoint
    try {
      const response = await axios.post(WORKER_ENDPOINT, {
        jobId,
        inputFiles,
        callbackUrl: `${process.env.PUBLIC_URL || 'http://localhost:3001'}/worker-callback`
      }, {
        timeout: 5000 // Don't wait for completion
      });
      console.log('Worker triggered:', response.data);
    } catch (error) {
      // Timeout is expected for long-running jobs
      if (error.code !== 'ECONNABORTED') {
        console.error('Worker trigger error:', error.message);
      }
    }
  }
}

// Start server
app.listen(PORT, () => {
  console.log(`Backend server running on port ${PORT}`);
  console.log(`Environment: ${process.env.NODE_ENV || 'development'}`);
  console.log(`GCS Bucket: ${process.env.GCS_BUCKET_NAME}`);
});

module.exports = app;
