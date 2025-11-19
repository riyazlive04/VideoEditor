import { useState } from 'react';
import Head from 'next/head';
import UploadForm from '../components/UploadForm';
import Progress from '../components/Progress';
import Results from '../components/Results';

export default function Home() {
  const [jobId, setJobId] = useState(null);
  const [status, setStatus] = useState('idle'); // idle, uploading, processing, completed, failed
  const [results, setResults] = useState(null);
  const [error, setError] = useState(null);

  const handleUploadComplete = (newJobId) => {
    setJobId(newJobId);
    setStatus('processing');
    setError(null);
  };

  const handleProcessingComplete = (resultData) => {
    setStatus('completed');
    setResults(resultData);
  };

  const handleError = (errorMessage) => {
    setStatus('failed');
    setError(errorMessage);
  };

  const handleReset = () => {
    setJobId(null);
    setStatus('idle');
    setResults(null);
    setError(null);
  };

  return (
    <div className="container">
      <Head>
        <title>Automatic Podcast Editor</title>
        <meta name="description" content="AI-powered podcast video editor" />
        <link rel="icon" href="/favicon.ico" />
      </Head>

      <main>
        <div className="header">
          <h1>Automatic Podcast Editor</h1>
          <p className="subtitle">
            Upload two camera angles, get a professionally edited video + social media clips
          </p>
        </div>

        {status === 'idle' && (
          <UploadForm
            onUploadComplete={handleUploadComplete}
            onError={handleError}
          />
        )}

        {(status === 'uploading' || status === 'processing') && (
          <Progress
            jobId={jobId}
            onComplete={handleProcessingComplete}
            onError={handleError}
          />
        )}

        {status === 'completed' && results && (
          <Results
            results={results}
            onReset={handleReset}
          />
        )}

        {status === 'failed' && (
          <div className="error-container">
            <h2>Processing Failed</h2>
            <p className="error-message">{error || 'An unknown error occurred'}</p>
            <button onClick={handleReset} className="btn btn-primary">
              Try Again
            </button>
          </div>
        )}

        <div className="info-box">
          <h3>How it works</h3>
          <ol>
            <li><strong>Upload</strong> two videos: one with audio (both cameras) and one silent (host camera)</li>
            <li><strong>Process</strong> automatically extracts audio, transcribes, detects faces, and generates edit plan</li>
            <li><strong>Download</strong> master video (16:9) and 2-5 short clips (9:16) for social media</li>
          </ol>
        </div>
      </main>

      <style jsx>{`
        .container {
          min-height: 100vh;
          padding: 2rem;
          background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        }

        main {
          max-width: 900px;
          margin: 0 auto;
          background: white;
          border-radius: 12px;
          padding: 3rem;
          box-shadow: 0 20px 60px rgba(0, 0, 0, 0.3);
        }

        .header {
          text-align: center;
          margin-bottom: 3rem;
        }

        h1 {
          font-size: 2.5rem;
          color: #333;
          margin-bottom: 0.5rem;
        }

        .subtitle {
          font-size: 1.1rem;
          color: #666;
        }

        .error-container {
          text-align: center;
          padding: 2rem;
        }

        .error-message {
          color: #e53e3e;
          background: #fff5f5;
          padding: 1rem;
          border-radius: 8px;
          margin: 1rem 0;
          border: 1px solid #feb2b2;
        }

        .info-box {
          margin-top: 3rem;
          padding: 2rem;
          background: #f7fafc;
          border-radius: 8px;
          border-left: 4px solid #667eea;
        }

        .info-box h3 {
          margin-top: 0;
          color: #2d3748;
        }

        .info-box ol {
          margin: 1rem 0 0 1.5rem;
        }

        .info-box li {
          margin: 0.75rem 0;
          color: #4a5568;
          line-height: 1.6;
        }

        @media (max-width: 768px) {
          main {
            padding: 1.5rem;
          }

          h1 {
            font-size: 2rem;
          }
        }
      `}</style>
    </div>
  );
}
