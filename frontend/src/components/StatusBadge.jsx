import React from 'react';
import { CheckCircle2, Clock, Loader2, XCircle } from 'lucide-react';

export default function StatusBadge({ status }) {
  const s = (status || 'pending').toLowerCase();
  if (s === 'completed') {
    return (
      <span className="badge badge-success">
        <CheckCircle2 size={13} /> Completed
      </span>
    );
  }
  if (s === 'running') {
    return (
      <span className="badge badge-primary">
        <Loader2 size={13} className="spin" /> Running
      </span>
    );
  }
  if (s === 'failed') {
    return (
      <span className="badge badge-danger">
        <XCircle size={13} /> Failed
      </span>
    );
  }
  return (
    <span className="badge badge-neutral">
      <Clock size={13} /> Pending
    </span>
  );
}
