import { useEffect, useState } from 'react';
import axios from 'axios';

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:3001';

const STAGE_LABELS = {
  uploaded: 'Uploaded',
  initializing: 'Initializing...',
  downloading: 'Downloading videos...',
  extracting_audio: 'Extracting audio...',
  denoising: 'Denoising audio...',
  transcribing: 'Transcribing & diarizing...',
  face_detection: 'Detecting faces & gaze...',
  edit_planning: 'Generating edit plan with AI...',
  rendering_master: 'Rendering master video...',
  rendering_shorts: 'Rendering short clips...',
  uploading: 'Uploading to cloud storage...',
  finalizing: 'Finalizing...',
  completed: 'Completed!',
  failed: 'Failed'
};

export default function Progress({ jobId, onComplete, onError }) {
  const [progress, setProgress] = useState(0);
  const [stage, setStage] = useState('initializing');
  const [logs, setLogs] = useState([]);

  useEffect(() => {
    if (!jobId) return;

    const pollStatus = async () => {
      try {
        const response = await axios.get(`${API_URL}/status/${jobId}`);
        const { status, progress: prog, stage: stg, error } = response.data;

        setProgress(prog || 0);
        setStage(stg || 'processing');

        // Add stage changes to logs
        if (stg && stg !== stage) {
          setLogs(prev => [...prev, {
            timestamp: new Date().toLocaleTimeString(),
            message: STAGE_LABELS[stg] || stg
          }]);
        }

        if (status === 'completed') {
          // Fetch final results
          const resultResponse = await axios.get(`${API_URL}/result/${jobId}`);
          onComplete(resultResponse.data);
          return true; // Stop polling
        }

        if (status === 'failed') {
          onError(error || 'Processing failed');
          return true; // Stop polling
        }

        return false; // Continue polling
      } catch (error) {
        console.error('Status poll error:', error);
        // Don't fail on single poll error, keep trying
        return false;
      }
    };

    // Initial poll
    pollStatus();

    // Poll every 2 seconds
    const interval = setInterval(async () => {
      const shouldStop = await pollStatus();
      if (shouldStop) {
        clearInterval(interval);
      }
    }, 2000);

    return () => clearInterval(interval);
  }, [jobId, stage, onComplete, onError]);

  return (
    <div className="progress-container">
      <h2>Processing Your Podcast</h2>
      <p className="job-id">Job ID: {jobId}</p>

      <div className="progress-bar-container">
        <div className="progress-bar">
          <div
            className="progress-fill"
            style={{ width: `${progress}%` }}
          />
        </div>
        <div className="progress-text">{progress}%</div>
      </div>

      <div className="current-stage">
        <div className="spinner" />
        <span>{STAGE_LABELS[stage] || stage}</span>
      </div>

      <div className="logs">
        <h3>Activity Log</h3>
        <div className="log-entries">
          {logs.length === 0 ? (
            <div className="log-entry">
              <span className="log-time">--:--:--</span>
              <span className="log-message">Waiting for updates...</span>
            </div>
          ) : (
            logs.map((log, index) => (
              <div key={index} className="log-entry">
                <span className="log-time">{log.timestamp}</span>
                <span className="log-message">{log.message}</span>
              </div>
            ))
          )}
        </div>
      </div>

      <style jsx>{`
        .progress-container {
          padding: 2rem 0;
        }

        h2 {
          text-align: center;
          color: #2d3748;
          margin-bottom: 0.5rem;
        }

        .job-id {
          text-align: center;
          font-size: 0.875rem;
          color: #718096;
          font-family: monospace;
          margin-bottom: 2rem;
        }

        .progress-bar-container {
          position: relative;
          margin-bottom: 2rem;
        }

        .progress-bar {
          width: 100%;
          height: 30px;
          background: #edf2f7;
          border-radius: 15px;
          overflow: hidden;
        }

        .progress-fill {
          height: 100%;
          background: linear-gradient(90deg, #667eea 0%, #764ba2 100%);
          transition: width 0.5s ease;
          border-radius: 15px;
        }

        .progress-text {
          text-align: center;
          margin-top: 0.5rem;
          font-weight: 600;
          color: #4a5568;
        }

        .current-stage {
          display: flex;
          align-items: center;
          justify-content: center;
          gap: 1rem;
          padding: 1.5rem;
          background: #f7fafc;
          border-radius: 8px;
          margin-bottom: 2rem;
          font-size: 1.125rem;
          font-weight: 500;
          color: #2d3748;
        }

        .spinner {
          width: 24px;
          height: 24px;
          border: 3px solid #e2e8f0;
          border-top-color: #667eea;
          border-radius: 50%;
          animation: spin 1s linear infinite;
        }

        @keyframes spin {
          to {
            transform: rotate(360deg);
          }
        }

        .logs {
          background: #1a202c;
          border-radius: 8px;
          padding: 1.5rem;
          color: #e2e8f0;
        }

        .logs h3 {
          margin-top: 0;
          margin-bottom: 1rem;
          font-size: 1rem;
          color: #a0aec0;
          text-transform: uppercase;
          letter-spacing: 0.05em;
        }

        .log-entries {
          max-height: 200px;
          overflow-y: auto;
        }

        .log-entry {
          display: flex;
          gap: 1rem;
          padding: 0.5rem 0;
          border-bottom: 1px solid #2d3748;
          font-size: 0.875rem;
          font-family: monospace;
        }

        .log-entry:last-child {
          border-bottom: none;
        }

        .log-time {
          color: #4fd1c5;
          flex-shrink: 0;
        }

        .log-message {
          color: #e2e8f0;
        }

        .log-entries::-webkit-scrollbar {
          width: 8px;
        }

        .log-entries::-webkit-scrollbar-track {
          background: #2d3748;
        }

        .log-entries::-webkit-scrollbar-thumb {
          background: #4a5568;
          border-radius: 4px;
        }
      `}</style>
    </div>
  );
}
