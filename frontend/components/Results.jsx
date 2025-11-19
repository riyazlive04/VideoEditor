import { useState } from 'react';

export default function Results({ results, onReset }) {
  const [activeVideo, setActiveVideo] = useState('master');

  const { signedUrls, metadata, outputs } = results;

  const masterUrl = signedUrls?.master_final;
  const shorts = Object.entries(signedUrls || {})
    .filter(([key]) => key.startsWith('short_'))
    .map(([key, url]) => ({
      key,
      url,
      metadata: metadata?.shorts?.find(s => s.filename === key.replace('short_', 'short_') + '.mp4')
    }));

  return (
    <div className="results-container">
      <h2>Your Podcast is Ready!</h2>

      <div className="video-player">
        <video
          key={activeVideo}
          controls
          autoPlay
          className="main-video"
          src={activeVideo === 'master' ? masterUrl : signedUrls[activeVideo]}
        >
          Your browser does not support the video tag.
        </video>
      </div>

      <div className="video-tabs">
        <button
          className={`tab ${activeVideo === 'master' ? 'active' : ''}`}
          onClick={() => setActiveVideo('master')}
        >
          Master Video (16:9)
        </button>
        {shorts.map(({ key }) => (
          <button
            key={key}
            className={`tab ${activeVideo === key ? 'active' : ''}`}
            onClick={() => setActiveVideo(key)}
          >
            {key.replace('_', ' ').toUpperCase()}
          </button>
        ))}
      </div>

      <div className="downloads">
        <h3>Download Links</h3>
        <div className="download-list">
          <div className="download-item">
            <div className="download-info">
              <strong>Master Video</strong>
              <span className="download-desc">Full edited podcast (16:9)</span>
            </div>
            <a
              href={masterUrl}
              download="master_final.mp4"
              className="btn btn-download"
              target="_blank"
              rel="noopener noreferrer"
            >
              Download
            </a>
          </div>

          {shorts.map(({ key, url, metadata: shortMeta }) => (
            <div key={key} className="download-item">
              <div className="download-info">
                <strong>{key.replace('_', ' ').toUpperCase()}.mp4</strong>
                <span className="download-desc">
                  {shortMeta?.title || 'Vertical clip for social media (9:16)'}
                </span>
                {shortMeta?.suggested_hook && (
                  <span className="hook">Hook: {shortMeta.suggested_hook}</span>
                )}
              </div>
              <a
                href={url}
                download={`${key}.mp4`}
                className="btn btn-download"
                target="_blank"
                rel="noopener noreferrer"
              >
                Download
              </a>
            </div>
          ))}
        </div>
      </div>

      {metadata?.youtube_meta && (
        <div className="metadata-section">
          <h3>YouTube Metadata</h3>
          <div className="metadata-card">
            <div className="metadata-field">
              <label>Title:</label>
              <p>{metadata.youtube_meta.title}</p>
            </div>
            <div className="metadata-field">
              <label>Description:</label>
              <p>{metadata.youtube_meta.description}</p>
            </div>
            {metadata.youtube_meta.tags && metadata.youtube_meta.tags.length > 0 && (
              <div className="metadata-field">
                <label>Tags:</label>
                <div className="tags">
                  {metadata.youtube_meta.tags.map((tag, i) => (
                    <span key={i} className="tag">{tag}</span>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {metadata?.chapters && metadata.chapters.length > 0 && (
        <div className="metadata-section">
          <h3>Chapters</h3>
          <div className="chapters-list">
            {metadata.chapters.map((chapter, i) => (
              <div key={i} className="chapter-item">
                <span className="chapter-time">{chapter.timestamp}</span>
                <span className="chapter-title">{chapter.title}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {metadata?.quality_warnings && metadata.quality_warnings.length > 0 && (
        <div className="warnings-section">
          <h3>Quality Warnings</h3>
          <ul className="warnings-list">
            {metadata.quality_warnings.map((warning, i) => (
              <li key={i}>{warning}</li>
            ))}
          </ul>
        </div>
      )}

      <button onClick={onReset} className="btn btn-secondary">
        Process Another Video
      </button>

      <style jsx>{`
        .results-container {
          padding: 2rem 0;
        }

        h2 {
          text-align: center;
          color: #2d3748;
          margin-bottom: 2rem;
        }

        h3 {
          color: #2d3748;
          margin-bottom: 1rem;
        }

        .video-player {
          margin-bottom: 1rem;
          border-radius: 12px;
          overflow: hidden;
          box-shadow: 0 10px 30px rgba(0, 0, 0, 0.2);
        }

        .main-video {
          width: 100%;
          display: block;
          background: #000;
        }

        .video-tabs {
          display: flex;
          gap: 0.5rem;
          margin-bottom: 2rem;
          flex-wrap: wrap;
        }

        .tab {
          flex: 1;
          min-width: 120px;
          padding: 0.75rem 1rem;
          border: 2px solid #e2e8f0;
          background: white;
          border-radius: 8px;
          cursor: pointer;
          transition: all 0.2s;
          font-weight: 500;
          color: #4a5568;
        }

        .tab:hover {
          border-color: #667eea;
          color: #667eea;
        }

        .tab.active {
          border-color: #667eea;
          background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
          color: white;
        }

        .downloads {
          margin: 2rem 0;
        }

        .download-list {
          display: flex;
          flex-direction: column;
          gap: 1rem;
        }

        .download-item {
          display: flex;
          justify-content: space-between;
          align-items: center;
          padding: 1rem;
          background: #f7fafc;
          border-radius: 8px;
          border: 1px solid #e2e8f0;
        }

        .download-info {
          flex: 1;
          display: flex;
          flex-direction: column;
          gap: 0.25rem;
        }

        .download-desc {
          font-size: 0.875rem;
          color: #718096;
        }

        .hook {
          font-size: 0.875rem;
          color: #667eea;
          font-style: italic;
          margin-top: 0.25rem;
        }

        .btn {
          padding: 0.75rem 1.5rem;
          font-size: 1rem;
          font-weight: 600;
          border: none;
          border-radius: 8px;
          cursor: pointer;
          transition: all 0.2s;
          text-decoration: none;
          display: inline-block;
        }

        .btn-download {
          background: #48bb78;
          color: white;
        }

        .btn-download:hover {
          background: #38a169;
          transform: translateY(-2px);
        }

        .btn-secondary {
          background: #e2e8f0;
          color: #2d3748;
          width: 100%;
          margin-top: 2rem;
        }

        .btn-secondary:hover {
          background: #cbd5e0;
        }

        .metadata-section {
          margin: 2rem 0;
        }

        .metadata-card {
          background: #f7fafc;
          padding: 1.5rem;
          border-radius: 8px;
          border: 1px solid #e2e8f0;
        }

        .metadata-field {
          margin-bottom: 1rem;
        }

        .metadata-field:last-child {
          margin-bottom: 0;
        }

        .metadata-field label {
          display: block;
          font-weight: 600;
          color: #4a5568;
          margin-bottom: 0.5rem;
        }

        .metadata-field p {
          color: #2d3748;
          margin: 0;
          line-height: 1.6;
        }

        .tags {
          display: flex;
          flex-wrap: wrap;
          gap: 0.5rem;
        }

        .tag {
          background: #667eea;
          color: white;
          padding: 0.25rem 0.75rem;
          border-radius: 16px;
          font-size: 0.875rem;
        }

        .chapters-list {
          background: #f7fafc;
          padding: 1rem;
          border-radius: 8px;
          border: 1px solid #e2e8f0;
        }

        .chapter-item {
          display: flex;
          gap: 1rem;
          padding: 0.75rem;
          border-bottom: 1px solid #e2e8f0;
        }

        .chapter-item:last-child {
          border-bottom: none;
        }

        .chapter-time {
          font-weight: 600;
          color: #667eea;
          font-family: monospace;
        }

        .chapter-title {
          color: #2d3748;
        }

        .warnings-section {
          margin: 2rem 0;
        }

        .warnings-list {
          background: #fffbeb;
          border: 1px solid #fbbf24;
          border-radius: 8px;
          padding: 1rem 1rem 1rem 2rem;
          margin: 0;
        }

        .warnings-list li {
          color: #92400e;
          margin: 0.5rem 0;
        }

        @media (max-width: 768px) {
          .download-item {
            flex-direction: column;
            align-items: stretch;
            gap: 1rem;
          }

          .video-tabs {
            flex-direction: column;
          }

          .tab {
            flex: none;
          }
        }
      `}</style>
    </div>
  );
}
