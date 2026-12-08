import React, { useEffect, useMemo, useRef, useState } from 'react';
import { FileSearch, Loader2 } from 'lucide-react';
import ErrorBanner from '../components/ErrorBanner';
import ProjectSelector from '../components/ProjectSelector';
import { useActiveProject } from '../hooks/useActiveProject';
import { extractErrorMessage, literatureAPI, summarizationAPI } from '../services/api';
import {
  findSummaryForSelection,
  getSelectionKey,
  mergeSummaryIntoList,
} from '../utils/summarySelection';

const SECTIONS = [
  ['research_objective', '1. Research Objective'],
  ['problem_statement', '2. Problem Statement'],
  ['methodology', '3. Methodology'],
  ['dataset', '4. Dataset'],
  ['algorithms', '5. Algorithms / Techniques'],
  ['key_findings', '6. Key Findings'],
  ['results', '7. Results'],
  ['limitations', '8. Limitations'],
  ['conclusion', '9. Conclusion'],
];

export default function PaperSummarizationPage() {
  const { activeProjectId } = useActiveProject();
  const [papers, setPapers] = useState([]);
  const [documents, setDocuments] = useState([]);
  const [summaries, setSummaries] = useState([]);
  const [targetType, setTargetType] = useState('paper');
  const [selectedId, setSelectedId] = useState('');
  const [loading, setLoading] = useState(false);
  const [summarizingKeys, setSummarizingKeys] = useState({});
  const [errorByKey, setErrorByKey] = useState({});
  const [globalError, setGlobalError] = useState('');

  const activeProjectRef = useRef(activeProjectId);
  activeProjectRef.current = activeProjectId;

  const loadData = async () => {
    if (!activeProjectId) return;
    const reqProjectId = activeProjectId;
    setLoading(true);
    setGlobalError('');
    try {
      const [pRes, dRes, sRes] = await Promise.all([
        literatureAPI.listByProject(reqProjectId),
        summarizationAPI.listDocuments(reqProjectId),
        summarizationAPI.listSummaries(reqProjectId),
      ]);
      if (activeProjectRef.current !== reqProjectId) return;

      const pList = pRes.data || [];
      const dList = dRes.data || [];
      setPapers(pList);
      setDocuments(dList);
      setSummaries(sRes.data || []);

      if (targetType === 'paper' && pList.length) {
        setSelectedId((prev) =>
          prev && pList.some((p) => String(p.id) === prev) ? prev : String(pList[0].id)
        );
      } else if (targetType === 'document' && dList.length) {
        setSelectedId((prev) =>
          prev && dList.some((d) => String(d.id) === prev) ? prev : String(dList[0].id)
        );
      } else {
        setSelectedId('');
      }
    } catch (err) {
      if (activeProjectRef.current !== reqProjectId) return;
      setGlobalError(extractErrorMessage(err));
    } finally {
      if (activeProjectRef.current === reqProjectId) {
        setLoading(false);
      }
    }
  };

  useEffect(() => {
    setSelectedId('');
    setSummarizingKeys({});
    setErrorByKey({});
    setGlobalError('');
    loadData();
  }, [activeProjectId]);

  const currentKey = getSelectionKey(targetType, selectedId);

  const activeSummary = useMemo(
    () => findSummaryForSelection(targetType, selectedId, summaries),
    [targetType, selectedId, summaries]
  );

  const isSummarizing = Boolean(currentKey && summarizingKeys[currentKey]);
  const selectedError = currentKey ? errorByKey[currentKey] || '' : '';

  const selectedLabel = useMemo(() => {
    if (!selectedId) return '';
    if (targetType === 'document') {
      const doc = documents.find((d) => String(d.id) === String(selectedId));
      return doc ? doc.original_filename : '';
    }
    const paper = papers.find((p) => String(p.id) === String(selectedId));
    return paper ? paper.title : '';
  }, [targetType, selectedId, papers, documents]);

  const handleSummarize = async (e) => {
    e.preventDefault();
    if (!activeProjectId || !selectedId || !currentKey) return;

    // Reuse existing summary if already available for this exact paper/PDF ID
    const existing = findSummaryForSelection(targetType, selectedId, summaries);
    if (existing) return;

    const reqProjectId = activeProjectId;
    const reqKey = currentKey;
    const reqType = targetType;
    const reqNumericId = Number(selectedId);

    setErrorByKey((prev) => ({ ...prev, [reqKey]: '' }));
    setSummarizingKeys((prev) => ({ ...prev, [reqKey]: true }));

    try {
      const payload =
        reqType === 'document'
          ? { project_id: reqProjectId, document_id: reqNumericId }
          : { project_id: reqProjectId, paper_id: reqNumericId };
      const res = await summarizationAPI.summarize(payload);
      if (activeProjectRef.current !== reqProjectId) return;
      setSummaries((prev) => mergeSummaryIntoList(prev, res.data));
    } catch (err) {
      if (activeProjectRef.current !== reqProjectId) return;
      setErrorByKey((prev) => ({ ...prev, [reqKey]: extractErrorMessage(err) }));
    } finally {
      if (activeProjectRef.current === reqProjectId) {
        setSummarizingKeys((prev) => {
          const next = { ...prev };
          delete next[reqKey];
          return next;
        });
      }
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Paper Summarization Agent</h1>
          <p className="page-subtitle">
            Generate structured academic summaries with hierarchical chunking for long PDFs.
          </p>
        </div>
      </div>

      <ProjectSelector />
      <ErrorBanner error={globalError} onDismiss={() => setGlobalError('')} />
      <ErrorBanner
        error={selectedError}
        onDismiss={() =>
          currentKey && setErrorByKey((prev) => ({ ...prev, [currentKey]: '' }))
        }
      />

      {activeProjectId && (
        <div className="card" style={{ marginBottom: 24 }}>
          <form onSubmit={handleSummarize}>
            <div className="row-gap">
              <select
                className="form-select"
                style={{ width: 200 }}
                value={targetType}
                onChange={(e) => {
                  const next = e.target.value;
                  setTargetType(next);
                  if (next === 'paper' && papers.length) setSelectedId(String(papers[0].id));
                  else if (next === 'document' && documents.length)
                    setSelectedId(String(documents[0].id));
                  else setSelectedId('');
                }}
              >
                <option value="paper">Discovered Paper</option>
                <option value="document">Uploaded PDF</option>
              </select>

              <select
                className="form-select"
                style={{ flex: 1, minWidth: 260 }}
                value={selectedId}
                onChange={(e) => setSelectedId(e.target.value)}
              >
                <option value="">
                  {targetType === 'paper'
                    ? '-- Select a discovered paper --'
                    : '-- Select an uploaded PDF --'}
                </option>
                {(targetType === 'paper' ? papers : documents).map((item) => (
                  <option key={item.id} value={item.id}>
                    {targetType === 'paper' ? item.title : item.original_filename}
                  </option>
                ))}
              </select>

              <button
                type="submit"
                className="btn btn-primary"
                disabled={isSummarizing || !selectedId || Boolean(activeSummary)}
              >
                {isSummarizing ? <Loader2 size={16} className="spin" /> : <FileSearch size={16} />}
                {isSummarizing ? 'Summarizing via Groq...' : 'Generate Summary'}
              </button>
            </div>
          </form>
        </div>
      )}

      {loading ? (
        <div className="card row-gap" style={{ justifyContent: 'center', padding: 40 }}>
          <Loader2 size={18} className="spin" /> Loading summaries...
        </div>
      ) : !selectedId ? (
        <div className="card" style={{ textAlign: 'center', padding: 44 }}>
          <FileSearch size={34} color="var(--primary)" style={{ marginBottom: 10 }} />
          <h3>Select a Paper</h3>
          <p style={{ color: 'var(--text-muted)', fontSize: '0.9rem' }}>
            Please select a discovered paper or uploaded PDF above to view or generate its summary.
          </p>
        </div>
      ) : isSummarizing ? (
        <div className="card row-gap" style={{ justifyContent: 'center', padding: 44 }}>
          <Loader2 size={20} className="spin" />
          <span>Summarizing "{selectedLabel}" via Groq...</span>
        </div>
      ) : !activeSummary ? (
        <div className="card" style={{ textAlign: 'center', padding: 44 }}>
          <FileSearch size={34} color="var(--primary)" style={{ marginBottom: 10 }} />
          <h3>No Summary Yet for Selected {targetType === 'document' ? 'PDF' : 'Paper'}</h3>
          <p style={{ color: 'var(--text-muted)', fontSize: '0.9rem' }}>
            <strong>{selectedLabel}</strong> has not been summarized yet. Click{' '}
            <strong>Generate Summary</strong> above to generate its structured summary.
          </p>
        </div>
      ) : (
        <div className="stack-md">
          <div key={activeSummary.id} className="card">
            <div className="row-between" style={{ marginBottom: 14 }}>
              <h3 style={{ fontSize: '1.18rem' }}>{activeSummary.title}</h3>
              {activeSummary.raw_structured_json?.hierarchical_chunking_used && (
                <span className="badge badge-accent">Hierarchical Long-PDF Summary</span>
              )}
            </div>
            <div className="grid-2" style={{ gap: 14 }}>
              {SECTIONS.map(([key, label]) => (
                <div
                  key={key}
                  style={{
                    padding: 12,
                    borderRadius: 'var(--radius-sm)',
                    background: 'var(--bg)',
                    border: '1px solid var(--border)',
                  }}
                >
                  <div
                    style={{
                      fontSize: '0.78rem',
                      fontWeight: 700,
                      color: 'var(--primary)',
                      marginBottom: 4,
                    }}
                  >
                    {label}
                  </div>
                  <div style={{ fontSize: '0.88rem', color: 'var(--text)' }}>
                    {activeSummary[key]}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
