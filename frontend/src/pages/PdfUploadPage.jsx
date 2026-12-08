import React, { useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  AlertTriangle,
  FileSearch,
  FileText,
  FileUp,
  Loader2,
  MessageSquareText,
  Sparkles,
  Trash2,
} from 'lucide-react';
import ErrorBanner from '../components/ErrorBanner';
import ProjectSelector from '../components/ProjectSelector';
import { useActiveProject } from '../hooks/useActiveProject';
import {
  extractErrorMessage,
  gapsAPI,
  summarizationAPI,
} from '../services/api';
import { formatToIST } from '../utils/dateTime';

export default function PdfUploadPage() {
  const { activeProjectId } = useActiveProject();
  const navigate = useNavigate();
  const fileInputRef = useRef(null);

  const [documents, setDocuments] = useState([]);
  const [selectedDoc, setSelectedDoc] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [actionBusy, setActionBusy] = useState('');
  const [docToDelete, setDocToDelete] = useState(null);
  const [deletingId, setDeletingId] = useState(null);
  const [error, setError] = useState('');
  const [successMsg, setSuccessMsg] = useState('');

  const loadDocuments = async (autoSelectFirst = false) => {
    if (!activeProjectId) return;
    try {
      const res = await summarizationAPI.listDocuments(activeProjectId);
      const list = res.data || [];
      setDocuments(list);
      if (autoSelectFirst) {
        setSelectedDoc(list[0] || null);
      } else {
        setSelectedDoc((prev) =>
          prev ? list.find((d) => d.id === prev.id) || null : null
        );
      }
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  useEffect(() => {
    setSelectedDoc(null);
    setDocToDelete(null);
    setSuccessMsg('');
    setError('');
    loadDocuments(true);
  }, [activeProjectId]);

  const handleFileSelected = async (file) => {
    if (!file || !activeProjectId) return;
    if (!file.name.toLowerCase().endsWith('.pdf')) {
      setError('Only .pdf files are supported.');
      return;
    }
    if (file.size > 20 * 1024 * 1024) {
      setError('File exceeds 20 MB limit.');
      return;
    }

    setError('');
    setSuccessMsg('');
    setUploading(true);
    try {
      const res = await summarizationAPI.uploadPdf(activeProjectId, file);
      setDocuments((prev) => [res.data, ...prev]);
      setSelectedDoc(res.data);
      setSuccessMsg(
        `Uploaded "${res.data.original_filename}" (${res.data.page_count} pages extracted) on ${formatToIST(res.data.created_at)}.`
      );
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setUploading(false);
    }
  };

  const handleSummarizeDoc = async (docId) => {
    setActionBusy('summarize');
    setError('');
    try {
      await summarizationAPI.summarize({ project_id: activeProjectId, document_id: docId });
      navigate('/summarization');
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setActionBusy('');
    }
  };

  const handleAnalyzeGaps = async () => {
    setActionBusy('gaps');
    setError('');
    try {
      await gapsAPI.analyze({ project_id: activeProjectId });
      navigate('/gaps');
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setActionBusy('');
    }
  };

  const handleConfirmDelete = async () => {
    if (!docToDelete) return;
    const target = docToDelete;
    setError('');
    setSuccessMsg('');
    setDeletingId(target.id);
    try {
      const res = await summarizationAPI.deleteDocument(target.id);
      if (selectedDoc?.id === target.id) {
        setSelectedDoc(null);
      }
      setDocToDelete(null);
      await loadDocuments(false);

      const warning = res.data?.warning ? ` (${res.data.warning})` : '';
      setSuccessMsg(
        `Deleted "${target.original_filename}" and its extracted records.${warning}`
      );
    } catch (err) {
      setDocToDelete(null);
      setError(extractErrorMessage(err));
    } finally {
      setDeletingId(null);
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">PDF Upload & Extraction</h1>
          <p className="page-subtitle">
            Upload research papers in PDF format for PyMuPDF text extraction, hierarchical
            summarization, and document-grounded Q&A.
          </p>
        </div>
      </div>

      <ProjectSelector />
      <ErrorBanner error={error} onDismiss={() => setError('')} />
      {successMsg && <div className="alert alert-success">{successMsg}</div>}

      {activeProjectId && (
        <div className="card" style={{ marginBottom: 24 }}>
          <div
            className="dropzone"
            onClick={() => fileInputRef.current?.click()}
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => {
              e.preventDefault();
              if (e.dataTransfer.files?.[0]) {
                handleFileSelected(e.dataTransfer.files[0]);
              }
            }}
          >
            <input
              ref={fileInputRef}
              type="file"
              accept=".pdf,application/pdf"
              style={{ display: 'none' }}
              onChange={(e) => {
                if (e.target.files?.[0]) handleFileSelected(e.target.files[0]);
                e.target.value = '';
              }}
            />
            {uploading ? (
              <div className="row-gap" style={{ justifyContent: 'center' }}>
                <Loader2 size={22} className="spin" /> Extracting PDF pages & indexing chunks...
              </div>
            ) : (
              <>
                <FileUp size={34} color="var(--primary)" style={{ marginBottom: 10 }} />
                <div style={{ fontWeight: 600, marginBottom: 4 }}>
                  Click to upload or drag & drop a research paper PDF
                </div>
                <div style={{ fontSize: '0.84rem', color: 'var(--text-muted)' }}>
                  Maximum file size: 20 MB • Extracts page-indexed chunks for summarization and
                  chatbot Q&A
                </div>
              </>
            )}
          </div>
        </div>
      )}

      <div className="grid-2" style={{ alignItems: 'start' }}>
        <div className="card">
          <h2 style={{ fontSize: '1.15rem', marginBottom: 14 }}>Uploaded PDF Documents</h2>
          {documents.length === 0 ? (
            <p style={{ color: 'var(--text-muted)', fontSize: '0.9rem' }}>
              No PDFs uploaded to this project yet.
            </p>
          ) : (
            <div className="stack-sm">
              {documents.map((doc) => (
                <div
                  key={doc.id}
                  onClick={() => setSelectedDoc(doc)}
                  style={{
                    padding: 12,
                    borderRadius: 'var(--radius-sm)',
                    border:
                      selectedDoc?.id === doc.id
                        ? '1px solid var(--primary)'
                        : '1px solid var(--border)',
                    background: selectedDoc?.id === doc.id ? 'var(--primary-soft)' : 'var(--bg)',
                    cursor: 'pointer',
                  }}
                >
                  <div className="row-between">
                    <div className="row-gap" style={{ minWidth: 0, flex: 1 }}>
                      <FileText size={16} color="var(--primary)" style={{ flexShrink: 0 }} />
                      <span
                        style={{
                          fontWeight: 600,
                          fontSize: '0.9rem',
                          overflow: 'hidden',
                          textOverflow: 'ellipsis',
                          whiteSpace: 'nowrap',
                        }}
                      >
                        {doc.original_filename}
                      </span>
                    </div>
                    <div className="row-gap" style={{ flexShrink: 0 }}>
                      <span className="badge badge-neutral">{doc.page_count} pages</span>
                      <button
                        type="button"
                        className="btn-icon-danger"
                        title={`Delete ${doc.original_filename}`}
                        aria-label={`Delete ${doc.original_filename}`}
                        disabled={deletingId === doc.id}
                        onClick={(e) => {
                          e.stopPropagation();
                          setDocToDelete(doc);
                        }}
                      >
                        {deletingId === doc.id ? (
                          <Loader2 size={15} className="spin" />
                        ) : (
                          <Trash2 size={15} />
                        )}
                      </button>
                    </div>
                  </div>
                  <div style={{ fontSize: '0.78rem', color: 'var(--text-light)', marginTop: 4 }}>
                    {(doc.file_size / 1024).toFixed(1)} KB • Uploaded {formatToIST(doc.created_at)}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="card">
          <div className="row-between" style={{ marginBottom: 12 }}>
            <h2 style={{ fontSize: '1.15rem' }}>Extracted Document Preview</h2>
            {selectedDoc && (
              <div className="row-gap">
                <button
                  type="button"
                  className="btn btn-sm btn-primary"
                  disabled={Boolean(actionBusy)}
                  onClick={() => handleSummarizeDoc(selectedDoc.id)}
                >
                  {actionBusy === 'summarize' ? (
                    <Loader2 size={13} className="spin" />
                  ) : (
                    <FileSearch size={13} />
                  )}
                  Summarize PDF
                </button>
                <button
                  type="button"
                  className="btn btn-sm btn-secondary"
                  onClick={() => navigate('/chat')}
                >
                  <MessageSquareText size={13} /> Chat
                </button>
                <button
                  type="button"
                  className="btn btn-sm btn-outline"
                  disabled={Boolean(actionBusy)}
                  onClick={handleAnalyzeGaps}
                >
                  <Sparkles size={13} /> Gaps
                </button>
              </div>
            )}
          </div>

          {!selectedDoc ? (
            <p style={{ color: 'var(--text-muted)', fontSize: '0.9rem' }}>
              Select an uploaded PDF on the left to preview extracted text.
            </p>
          ) : (
            <div>
              <div
                style={{
                  fontSize: '0.8rem',
                  color: 'var(--text-muted)',
                  marginBottom: 10,
                  padding: '8px 12px',
                  borderRadius: 'var(--radius-sm)',
                  background: 'var(--bg-subtle)',
                  border: '1px solid var(--border)',
                }}
              >
                <strong>{selectedDoc.original_filename}</strong> • {selectedDoc.page_count} pages •{' '}
                {(selectedDoc.file_size / 1024).toFixed(1)} KB • Uploaded{' '}
                {formatToIST(selectedDoc.created_at)}
              </div>
              <div
                style={{
                  maxHeight: 420,
                  overflowY: 'auto',
                  padding: 14,
                  borderRadius: 'var(--radius-sm)',
                  background: 'var(--bg)',
                  border: '1px solid var(--border)',
                  fontSize: '0.84rem',
                  whiteSpace: 'pre-wrap',
                  fontFamily: 'inherit',
                }}
              >
                {selectedDoc.extracted_text.slice(0, 12000)}
                {selectedDoc.extracted_text.length > 12000 && '\n\n... [Preview truncated]'}
              </div>
            </div>
          )}
        </div>
      </div>

      {docToDelete && (
        <div
          className="modal-overlay"
          role="dialog"
          aria-modal="true"
          aria-labelledby="delete-pdf-modal-title"
          onClick={() => {
            if (!deletingId) setDocToDelete(null);
          }}
        >
          <div className="modal-card" onClick={(e) => e.stopPropagation()}>
            <div className="row-gap" style={{ marginBottom: 12 }}>
              <div
                style={{
                  width: 38,
                  height: 38,
                  borderRadius: 'var(--radius-sm)',
                  background: 'var(--danger-soft)',
                  color: 'var(--danger)',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  flexShrink: 0,
                }}
              >
                <AlertTriangle size={20} />
              </div>
              <div>
                <h3 id="delete-pdf-modal-title" style={{ fontSize: '1.1rem' }}>
                  Delete Uploaded PDF
                </h3>
                <div style={{ fontSize: '0.82rem', color: 'var(--text-light)' }}>
                  This action cannot be undone.
                </div>
              </div>
            </div>

            <p style={{ fontSize: '0.92rem', color: 'var(--text-muted)', marginBottom: 18 }}>
              Are you sure you want to delete{' '}
              <strong style={{ color: 'var(--text)' }}>{docToDelete.original_filename}</strong>?
              This will permanently remove the PDF file, extracted text, page-indexed chunks, and
              any summaries generated specifically from this document.
            </p>

            <div className="row-gap" style={{ justifyContent: 'flex-end' }}>
              <button
                type="button"
                className="btn btn-secondary"
                disabled={Boolean(deletingId)}
                onClick={() => setDocToDelete(null)}
              >
                Cancel
              </button>
              <button
                type="button"
                className="btn btn-danger"
                disabled={Boolean(deletingId)}
                onClick={handleConfirmDelete}
              >
                {deletingId ? (
                  <>
                    <Loader2 size={15} className="spin" /> Deleting...
                  </>
                ) : (
                  <>
                    <Trash2 size={15} /> Delete PDF
                  </>
                )}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
