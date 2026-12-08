import React from 'react';
import { AlertCircle, RefreshCw } from 'lucide-react';

export default function ErrorBanner({ error, onRetry, onDismiss }) {
  if (!error) return null;
  return (
    <div className="alert alert-error" role="alert">
      <div className="row-gap" style={{ alignItems: 'flex-start' }}>
        <AlertCircle size={18} style={{ flexShrink: 0, marginTop: 2 }} />
        <div>
          <strong style={{ display: 'block', marginBottom: 2 }}>Action Could Not Be Completed</strong>
          <span>{error}</span>
        </div>
      </div>
      <div className="row-gap">
        {onRetry && (
          <button type="button" className="btn btn-sm btn-outline" onClick={onRetry}>
            <RefreshCw size={13} /> Retry
          </button>
        )}
        {onDismiss && (
          <button type="button" className="btn btn-sm btn-secondary" onClick={onDismiss}>
            Dismiss
          </button>
        )}
      </div>
    </div>
  );
}
