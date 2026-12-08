import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { FileUp, Loader2, MessageSquareText, Send, Trash2 } from 'lucide-react';
import ErrorBanner from '../components/ErrorBanner';
import ProjectSelector from '../components/ProjectSelector';
import { useActiveProject } from '../hooks/useActiveProject';
import { chatAPI, extractErrorMessage, summarizationAPI } from '../services/api';

const QUICK_PROMPTS = [
  'What is the main objective of this paper?',
  'Explain the proposed methodology.',
  'What algorithms or models were used?',
  'What are the major limitations noted by the authors?',
  'What is the difference between these two papers?',
];

export default function ResearchChatbotPage() {
  const { activeProjectId } = useActiveProject();
  const [documents, setDocuments] = useState([]);
  const [selectedDocIds, setSelectedDocIds] = useState([]);
  const [messages, setMessages] = useState([]);
  const [question, setQuestion] = useState('');
  const [asking, setAsking] = useState(false);
  const [error, setError] = useState('');

  const loadData = async () => {
    if (!activeProjectId) return;
    try {
      const [dRes, cRes] = await Promise.all([
        summarizationAPI.listDocuments(activeProjectId),
        chatAPI.history(activeProjectId),
      ]);
      const docs = dRes.data || [];
      setDocuments(docs);
      setSelectedDocIds(docs.map((d) => d.id));
      setMessages(cRes.data || []);
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  useEffect(() => {
    loadData();
  }, [activeProjectId]);

  const toggleDoc = (id) => {
    setSelectedDocIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
    );
  };

  const handleAsk = async (textOverride) => {
    const q = (textOverride ?? question).trim();
    if (!q || !activeProjectId) return;
    setError('');
    setAsking(true);

    const optimisticUser = {
      id: `temp-${Date.now()}`,
      role: 'user',
      content: q,
      sources_json: [],
    };
    setMessages((prev) => [...prev, optimisticUser]);
    if (!textOverride) setQuestion('');

    try {
      const res = await chatAPI.ask({
        project_id: activeProjectId,
        question: q,
        document_ids: selectedDocIds,
      });
      setMessages((prev) => [...prev, res.data]);
    } catch (err) {
      setError(extractErrorMessage(err));
      setMessages((prev) => prev.filter((m) => m.id !== optimisticUser.id));
    } finally {
      setAsking(false);
    }
  };

  const handleClear = async () => {
    if (!activeProjectId) return;
    try {
      await chatAPI.clear(activeProjectId);
      setMessages([]);
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Chat With Research Papers</h1>
          <p className="page-subtitle">
            Retrieval-grounded Q&A over your uploaded PDFs with cited page numbers and source
            excerpts.
          </p>
        </div>
        {messages.length > 0 && (
          <button type="button" className="btn btn-outline btn-sm" onClick={handleClear}>
            <Trash2 size={14} /> Clear History
          </button>
        )}
      </div>

      <ProjectSelector />
      <ErrorBanner error={error} onDismiss={() => setError('')} />

      {activeProjectId && documents.length === 0 ? (
        <div className="card" style={{ textAlign: 'center', padding: 44 }}>
          <FileUp size={34} color="var(--primary)" style={{ marginBottom: 10 }} />
          <h3>No Uploaded PDFs in This Project</h3>
          <p style={{ color: 'var(--text-muted)', marginBottom: 16 }}>
            Upload one or more research paper PDFs first to chat with their contents.
          </p>
          <Link to="/upload" className="btn btn-primary">
            <FileUp size={15} /> Go to PDF Upload
          </Link>
        </div>
      ) : (
        <div className="grid-2" style={{ gridTemplateColumns: '300px 1fr', alignItems: 'start' }}>
          {/* Document Filter */}
          <div className="card">
            <h2 style={{ fontSize: '1.05rem', marginBottom: 12 }}>Grounded PDF Sources</h2>
            <div className="stack-sm">
              {documents.map((doc) => (
                <label
                  key={doc.id}
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    gap: 8,
                    fontSize: '0.85rem',
                    cursor: 'pointer',
                  }}
                >
                  <input
                    type="checkbox"
                    checked={selectedDocIds.includes(doc.id)}
                    onChange={() => toggleDoc(doc.id)}
                  />
                  <span>
                    {doc.original_filename} ({doc.page_count}p)
                  </span>
                </label>
              ))}
            </div>

            <div style={{ marginTop: 18, paddingTop: 14, borderTop: '1px solid var(--border)' }}>
              <div style={{ fontSize: '0.78rem', fontWeight: 700, color: 'var(--text-light)', marginBottom: 8 }}>
                SUGGESTED QUESTIONS
              </div>
              <div className="stack-sm">
                {QUICK_PROMPTS.map((qp) => (
                  <button
                    key={qp}
                    type="button"
                    className="btn btn-sm btn-secondary"
                    style={{ justifyContent: 'flex-start', textAlign: 'left', fontWeight: 500 }}
                    disabled={asking}
                    onClick={() => handleAsk(qp)}
                  >
                    {qp}
                  </button>
                ))}
              </div>
            </div>
          </div>

          {/* Chat Window */}
          <div className="card">
            <div className="chat-container" style={{ marginBottom: 14 }}>
              {messages.length === 0 ? (
                <div style={{ textAlign: 'center', color: 'var(--text-muted)', margin: 'auto' }}>
                  <MessageSquareText size={30} style={{ marginBottom: 8, opacity: 0.7 }} />
                  <div>Ask any question about the selected PDF documents.</div>
                </div>
              ) : (
                messages.map((m) => (
                  <div key={m.id} className={`chat-msg ${m.role}`}>
                    <div>{m.content}</div>
                    {m.role === 'assistant' && (m.sources_json || []).length > 0 && (
                      <div
                        style={{
                          marginTop: 10,
                          paddingTop: 8,
                          borderTop: '1px solid var(--border)',
                          fontSize: '0.78rem',
                          color: 'var(--text-muted)',
                        }}
                      >
                        <strong>Grounded Sources:</strong>
                        {m.sources_json.map((src, i) => (
                          <div key={i} style={{ marginTop: 4 }}>
                            • <strong>{src.document_name}</strong> (Page {src.page_number}):{' '}
                            <em>"{src.snippet}"</em>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                ))
              )}
              {asking && (
                <div className="chat-msg assistant">
                  <span className="row-gap">
                    <Loader2 size={14} className="spin" /> Retrieving document chunks & answering...
                  </span>
                </div>
              )}
            </div>

            <form
              onSubmit={(e) => {
                e.preventDefault();
                handleAsk();
              }}
              className="row-gap"
            >
              <input
                className="form-input"
                style={{ flex: 1 }}
                placeholder="Ask a question grounded in your uploaded PDFs..."
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                disabled={asking}
              />
              <button
                type="submit"
                className="btn btn-primary"
                disabled={asking || !question.trim()}
              >
                <Send size={15} /> Ask
              </button>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
