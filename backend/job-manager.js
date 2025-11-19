/**
 * In-memory job manager for tracking job status
 * For production, replace with Redis, Firestore, or PostgreSQL
 */

const jobs = new Map();

/**
 * Create a new job
 * @param {string} jobId - Unique job identifier
 * @param {Object} data - Job data
 */
function createJob(jobId, data) {
  jobs.set(jobId, {
    ...data,
    createdAt: new Date().toISOString()
  });
  console.log(`Job created: ${jobId}`);
}

/**
 * Get job by ID
 * @param {string} jobId - Job identifier
 * @returns {Object|null} Job data or null if not found
 */
function getJob(jobId) {
  return jobs.get(jobId) || null;
}

/**
 * Update job data
 * @param {string} jobId - Job identifier
 * @param {Object} updates - Fields to update
 */
function updateJob(jobId, updates) {
  const job = jobs.get(jobId);
  if (!job) {
    console.error(`Job not found: ${jobId}`);
    return;
  }

  jobs.set(jobId, {
    ...job,
    ...updates,
    updatedAt: new Date().toISOString()
  });
}

/**
 * Delete a job
 * @param {string} jobId - Job identifier
 */
function deleteJob(jobId) {
  const deleted = jobs.delete(jobId);
  if (deleted) {
    console.log(`Job deleted: ${jobId}`);
  }
}

/**
 * Get all jobs (for debugging/admin)
 * @returns {Array} Array of all jobs
 */
function getAllJobs() {
  return Array.from(jobs.entries()).map(([id, data]) => ({
    jobId: id,
    ...data
  }));
}

/**
 * Clean up old jobs (older than X days)
 * @param {number} daysOld - Age threshold in days
 */
function cleanupOldJobs(daysOld = 7) {
  const cutoffDate = new Date();
  cutoffDate.setDate(cutoffDate.getDate() - daysOld);

  let cleaned = 0;
  for (const [jobId, job] of jobs.entries()) {
    const createdAt = new Date(job.createdAt);
    if (createdAt < cutoffDate) {
      jobs.delete(jobId);
      cleaned++;
    }
  }

  if (cleaned > 0) {
    console.log(`Cleaned up ${cleaned} old jobs`);
  }

  return cleaned;
}

// Auto-cleanup old jobs every 24 hours
if (process.env.NODE_ENV !== 'test') {
  setInterval(() => {
    cleanupOldJobs(7);
  }, 24 * 60 * 60 * 1000);
}

module.exports = {
  createJob,
  getJob,
  updateJob,
  deleteJob,
  getAllJobs,
  cleanupOldJobs
};
