import { useState } from 'react';
import axios from 'axios';

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:3001';

export default function UploadForm({ onUploadComplete, onError }) {
  const [cameraBoth, setCameraBoth] = useState(null);
  const [cameraHost, setCameraHost] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);

  const handleFileChange = (e, setFile) => {
    const file = e.target.files[0];
    if (file) {
      // Validate file type
      const validTypes = ['video/mp4', 'video/quicktime', 'video/x-msvideo', 'video/x-matroska'];
      if (!validTypes.includes(file.type)) {
        onError('Invalid file type. Please upload MP4, MOV, AVI, or MKV files.');
        return;
      }
      setFile(file);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();

    if (!cameraBoth || !cameraHost) {
      onError('Please select both video files');
      return;
    }

    setUploading(true);
    setUploadProgress(0);

    try {
      const formData = new FormData();
      formData.append('camera_both', cameraBoth);
      formData.append('camera_host', cameraHost);

      console.log('Uploading files...');

      // Upload files
      const uploadResponse = await axios.post(`${API_URL}/upload`, formData, {
        headers: {
          'Content-Type': 'multipart/form-data',
        },
        onUploadProgress: (progressEvent) => {
          const percentCompleted = Math.round(
            (progressEvent.loaded * 100) / progressEvent.total
          );
          setUploadProgress(percentCompleted);
        },
      });

      const { jobId } = uploadResponse.data;
      console.log('Upload complete, jobId:', jobId);

      // Start processing
      console.log('Starting job...');
      await axios.post(`${API_URL}/start-job`, { jobId });

      onUploadComplete(jobId);
    } catch (error) {
      console.error('Upload error:', error);
      const errorMessage =
        error.response?.data?.error || error.message || 'Upload failed';
      onError(errorMessage);
      setUploading(false);
    }
  };

  return (
    <div className="upload-form">
      <form onSubmit={handleSubmit}>
        <div className="file-input-group">
          <label htmlFor="camera-both">
            <strong>Camera Both (with audio)</strong>
            <span className="file-desc">Main camera showing both guest and host, with audio</span>
          </label>
          <input
            id="camera-both"
            type="file"
            accept="video/mp4,video/quicktime,video/x-msvideo,video/x-matroska"
            onChange={(e) => handleFileChange(e, setCameraBoth)}
            disabled={uploading}
            required
          />
          {cameraBoth && (
            <div className="file-info">
              Selected: {cameraBoth.name} ({(cameraBoth.size / 1024 / 1024).toFixed(2)} MB)
            </div>
          )}
        </div>

        <div className="file-input-group">
          <label htmlFor="camera-host">
            <strong>Camera Host (silent)</strong>
            <span className="file-desc">Host-only camera, silent or with scratch audio</span>
          </label>
          <input
            id="camera-host"
            type="file"
            accept="video/mp4,video/quicktime,video/x-msvideo,video/x-matroska"
            onChange={(e) => handleFileChange(e, setCameraHost)}
            disabled={uploading}
            required
          />
          {cameraHost && (
            <div className="file-info">
              Selected: {cameraHost.name} ({(cameraHost.size / 1024 / 1024).toFixed(2)} MB)
            </div>
          )}
        </div>

        {uploading && (
          <div className="progress-bar">
            <div className="progress-fill" style={{ width: `${uploadProgress}%` }}>
              {uploadProgress}%
            </div>
          </div>
        )}

        <button
          type="submit"
          className="btn btn-primary"
          disabled={uploading || !cameraBoth || !cameraHost}
        >
          {uploading ? 'Uploading...' : 'PROCESS'}
        </button>
      </form>

      <style jsx>{`
        .upload-form {
          padding: 2rem 0;
        }

        .file-input-group {
          margin-bottom: 2rem;
        }

        label {
          display: block;
          margin-bottom: 0.5rem;
          color: #2d3748;
        }

        .file-desc {
          display: block;
          font-size: 0.875rem;
          color: #718096;
          font-weight: normal;
          margin-top: 0.25rem;
        }

        input[type='file'] {
          display: block;
          width: 100%;
          padding: 0.75rem;
          border: 2px dashed #cbd5e0;
          border-radius: 8px;
          background: #f7fafc;
          cursor: pointer;
          transition: all 0.2s;
        }

        input[type='file']:hover:not(:disabled) {
          border-color: #667eea;
          background: #edf2f7;
        }

        input[type='file']:disabled {
          opacity: 0.5;
          cursor: not-allowed;
        }

        .file-info {
          margin-top: 0.5rem;
          font-size: 0.875rem;
          color: #4a5568;
          padding: 0.5rem;
          background: #e6fffa;
          border-radius: 4px;
          border-left: 3px solid #38b2ac;
        }

        .progress-bar {
          width: 100%;
          height: 40px;
          background: #edf2f7;
          border-radius: 8px;
          overflow: hidden;
          margin-bottom: 1.5rem;
        }

        .progress-fill {
          height: 100%;
          background: linear-gradient(90deg, #667eea 0%, #764ba2 100%);
          display: flex;
          align-items: center;
          justify-content: center;
          color: white;
          font-weight: bold;
          transition: width 0.3s ease;
        }

        .btn {
          padding: 1rem 2rem;
          font-size: 1.125rem;
          font-weight: 600;
          border: none;
          border-radius: 8px;
          cursor: pointer;
          transition: all 0.2s;
          width: 100%;
        }

        .btn-primary {
          background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
          color: white;
        }

        .btn-primary:hover:not(:disabled) {
          transform: translateY(-2px);
          box-shadow: 0 10px 20px rgba(102, 126, 234, 0.4);
        }

        .btn:disabled {
          opacity: 0.5;
          cursor: not-allowed;
          transform: none;
        }
      `}</style>
    </div>
  );
}
