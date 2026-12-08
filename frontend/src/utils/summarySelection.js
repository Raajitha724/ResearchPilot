/**
 * Build a stable selection key separating discovered papers from uploaded PDFs.
 */
export function getSelectionKey(targetType, selectedId) {
  if (!selectedId) return null;
  return `${targetType}:${Number(selectedId)}`;
}

/**
 * Find the saved summary strictly associated with the selected paper or uploaded PDF ID.
 * Never matches by title alone, and separates document_id vs paper_id associations.
 */
export function findSummaryForSelection(targetType, selectedId, summaries) {
  if (!selectedId || !Array.isArray(summaries)) return null;
  const numericId = Number(selectedId);
  if (!Number.isFinite(numericId) || numericId <= 0) return null;

  if (targetType === 'document') {
    return summaries.find((s) => s.document_id === numericId) || null;
  }

  return summaries.find((s) => s.paper_id === numericId) || null;
}

/**
 * Resolve whether an async summarization request is still relevant for the active UI state,
 * and merge the returned summary into state by unique summary ID.
 */
export function mergeSummaryIntoList(summaries, createdSummary) {
  if (!createdSummary) return summaries || [];
  const filtered = (summaries || []).filter((s) => s.id !== createdSummary.id);
  return [createdSummary, ...filtered];
}
