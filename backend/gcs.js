const { Storage } = require('@google-cloud/storage');
const fs = require('fs');
const path = require('path');

// Initialize GCS client
const storage = new Storage({
  keyFilename: process.env.GOOGLE_APPLICATION_CREDENTIALS
});

const bucketName = process.env.GCS_BUCKET_NAME;

if (!bucketName) {
  console.error('ERROR: GCS_BUCKET_NAME environment variable not set');
  process.exit(1);
}

const bucket = storage.bucket(bucketName);

/**
 * Upload a file to GCS
 * @param {string} localFilePath - Path to local file
 * @param {string} gcsFilePath - Destination path in GCS bucket
 * @returns {Promise<void>}
 */
async function uploadFile(localFilePath, gcsFilePath) {
  try {
    console.log(`Uploading ${localFilePath} to gs://${bucketName}/${gcsFilePath}`);

    await bucket.upload(localFilePath, {
      destination: gcsFilePath,
      metadata: {
        cacheControl: 'public, max-age=31536000',
      },
      resumable: true, // For large files
    });

    console.log(`Upload complete: ${gcsFilePath}`);
  } catch (error) {
    console.error(`Upload failed: ${error.message}`);
    throw error;
  }
}

/**
 * Download a file from GCS
 * @param {string} gcsFilePath - Source path in GCS bucket
 * @param {string} localFilePath - Destination local path
 * @returns {Promise<void>}
 */
async function downloadFile(gcsFilePath, localFilePath) {
  try {
    console.log(`Downloading gs://${bucketName}/${gcsFilePath} to ${localFilePath}`);

    const options = {
      destination: localFilePath,
    };

    await bucket.file(gcsFilePath).download(options);
    console.log(`Download complete: ${localFilePath}`);
  } catch (error) {
    console.error(`Download failed: ${error.message}`);
    throw error;
  }
}

/**
 * Generate a signed URL for a GCS file
 * @param {string} gcsFilePath - Path in GCS bucket
 * @param {number} expiresIn - Expiration time in milliseconds
 * @returns {Promise<string>} Signed URL
 */
async function getSignedUrl(gcsFilePath, expiresIn = 7 * 24 * 60 * 60 * 1000) {
  try {
    const file = bucket.file(gcsFilePath);

    const options = {
      version: 'v4',
      action: 'read',
      expires: Date.now() + expiresIn,
    };

    const [url] = await file.getSignedUrl(options);
    return url;
  } catch (error) {
    console.error(`Failed to generate signed URL: ${error.message}`);
    throw error;
  }
}

/**
 * Check if a file exists in GCS
 * @param {string} gcsFilePath - Path in GCS bucket
 * @returns {Promise<boolean>}
 */
async function fileExists(gcsFilePath) {
  try {
    const [exists] = await bucket.file(gcsFilePath).exists();
    return exists;
  } catch (error) {
    console.error(`Error checking file existence: ${error.message}`);
    return false;
  }
}

/**
 * Delete a file from GCS
 * @param {string} gcsFilePath - Path in GCS bucket
 * @returns {Promise<void>}
 */
async function deleteFile(gcsFilePath) {
  try {
    await bucket.file(gcsFilePath).delete();
    console.log(`Deleted: ${gcsFilePath}`);
  } catch (error) {
    console.error(`Delete failed: ${error.message}`);
    throw error;
  }
}

/**
 * List files in a GCS directory
 * @param {string} prefix - Directory prefix
 * @returns {Promise<Array>} Array of file names
 */
async function listFiles(prefix) {
  try {
    const [files] = await bucket.getFiles({ prefix });
    return files.map(file => file.name);
  } catch (error) {
    console.error(`List files failed: ${error.message}`);
    throw error;
  }
}

/**
 * Upload buffer to GCS
 * @param {Buffer} buffer - File buffer
 * @param {string} gcsFilePath - Destination path in GCS
 * @param {string} contentType - MIME type
 * @returns {Promise<void>}
 */
async function uploadBuffer(buffer, gcsFilePath, contentType = 'application/octet-stream') {
  try {
    const file = bucket.file(gcsFilePath);

    await file.save(buffer, {
      metadata: {
        contentType,
      },
      resumable: false,
    });

    console.log(`Buffer uploaded: ${gcsFilePath}`);
  } catch (error) {
    console.error(`Buffer upload failed: ${error.message}`);
    throw error;
  }
}

/**
 * Get file metadata
 * @param {string} gcsFilePath - Path in GCS bucket
 * @returns {Promise<Object>} File metadata
 */
async function getMetadata(gcsFilePath) {
  try {
    const file = bucket.file(gcsFilePath);
    const [metadata] = await file.getMetadata();
    return metadata;
  } catch (error) {
    console.error(`Get metadata failed: ${error.message}`);
    throw error;
  }
}

module.exports = {
  uploadFile,
  downloadFile,
  getSignedUrl,
  fileExists,
  deleteFile,
  listFiles,
  uploadBuffer,
  getMetadata,
  bucket,
  bucketName
};
