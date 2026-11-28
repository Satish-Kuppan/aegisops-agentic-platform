from sqlalchemy import text
from app.db.database import engine
from app.rag.ingest import get_embedder


def hybrid_search(query: str, top_k: int = 3):
    # combine semantic vector similarity (70%) + postgres keyword match (30%)
    embedder = get_embedder()
    q_vec = embedder.embed_query(query)
    vec_str = "[" + ",".join(str(x) for x in q_vec) + "]"

    sql = text("""
        SELECT
            source_file,
            section_title,
            content,
            (
                0.7 * (1 - (embedding <=> CAST(:emb AS vector))) +
                0.3 * COALESCE(ts_rank(fts, plainto_tsquery('english', :q)), 0)
            ) AS hybrid_score
        FROM runbook_chunks
        ORDER BY hybrid_score DESC
        LIMIT :k;
    """)

    with engine.connect() as conn:
        rows = conn.execute(sql, {"emb": vec_str, "q": query, "k": top_k}).mappings().all()

    return [dict(r) for r in rows]


if __name__ == "__main__":
    # quick sanity check from terminal
    results = hybrid_search("auth-service pod exit code 137 OOMKilled")
    for r in results:
        print(f"[{r['hybrid_score']:.3f}] {r['source_file']} -> {r['section_title']}")
