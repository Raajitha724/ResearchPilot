    return [w for w in words if w not in STOPWORDS]


def retrieve_relevant_chunks(
    query: str,
    documents: List[Any],
    top_k: int = 6,
) -> List[Dict[str, Any]]:
    """
    Hybrid BM25 + Cosine TF-IDF retrieval over uploaded PDF chunks.
    Returns ranked chunks with document metadata, page number, and score.
    """
    query_tokens = _tokenize(query)
    if not query_tokens:
        query_tokens = re.findall(r"[a-z0-9]+", query.lower())

    all_chunks: List[Dict[str, Any]] = []
    for doc in documents:
        for ch in (doc.chunks_json or []):
            all_chunks.append(
                {
                    "document_id": doc.id,
                    "document_name": doc.original_filename,
                    "page_number": ch.get("page_number", 1),
                    "chunk_index": ch.get("chunk_index", 0),
                    "text": ch.get("text", ""),
                    "token_counts": ch.get("token_counts") or dict(Counter(_tokenize(ch.get("text", "")))),
                    "token_len": ch.get("token_len") or max(1, len(_tokenize(ch.get("text", "")))),
                }
            )

    if not all_chunks:
        return []

    n_docs = len(all_chunks)
    avg_dl = sum(c["token_len"] for c in all_chunks) / max(n_docs, 1)

    # Document frequency for query terms
    df: Dict[str, int] = {}
    for term in set(query_tokens):
        df[term] = sum(1 for c in all_chunks if term in c["token_counts"])

    k1 = 1.5
    b = 0.75
    query_lower = query.lower().strip()

    scored: List[Dict[str, Any]] = []
    for ch in all_chunks:
        tf_map = ch["token_counts"]
        dl = max(1, ch["token_len"])
        bm25 = 0.0
        for term in query_tokens:
            tf = tf_map.get(term, 0)
            if tf == 0:
                continue
            idf = math.log(1 + (n_docs - df.get(term, 0) + 0.5) / (df.get(term, 0) + 0.5))
            denom = tf + k1 * (1 - b + b * (dl / avg_dl))
            bm25 += idf * ((tf * (k1 + 1)) / max(denom, 1e-6))

        # Exact phrase / multi-word bonus
        text_lower = ch["text"].lower()
        phrase_bonus = 0.0
        if len(query_lower) > 5 and query_lower in text_lower:
            phrase_bonus = 2.0

        # Coverage ratio bonus
        matched_terms = sum(1 for t in set(query_tokens) if tf_map.get(t, 0) > 0)
        coverage = matched_terms / max(len(set(query_tokens)), 1)

        total_score = bm25 + phrase_bonus + (coverage * 1.5)
        scored.append({**ch, "score": round(total_score, 4)})

    scored.sort(key=lambda x: x["score"], reverse=True)
    # If all scores are 0 (e.g., generic overview question like "what is this paper about?"),
    # return the opening chunks from each document so the model has grounded context.
    if scored and scored[0]["score"] == 0.0:
        intro_chunks = sorted(all_chunks, key=lambda c: (c["document_id"], c["page_number"], c["chunk_index"]))
        return [{**c, "score": 0.1} for c in intro_chunks[:top_k]]

    return [
        {
            "document_id": c["document_id"],
            "document_name": c["document_name"],
            "page_number": c["page_number"],
            "chunk_index": c["chunk_index"],
            "text": c["text"],
            "score": c["score"],
        }
        for c in scored[:top_k]
    ]
