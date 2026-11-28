import glob
import os
from sqlalchemy import text
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from app.config import GEMINI_API_KEY, EMBEDDING_MODEL, EMBEDDING_DIM
from app.db.database import engine, init_db


def get_embedder():
    if not GEMINI_API_KEY or "your_google" in GEMINI_API_KEY:
        raise ValueError("Please put your real GEMINI_API_KEY inside .env file first!")
    return GoogleGenerativeAIEmbeddings(
        model=EMBEDDING_MODEL,
        google_api_key=GEMINI_API_KEY,
        output_dimensionality=EMBEDDING_DIM,
    )


def chunk_markdown(filepath: str):
    filename = os.path.basename(filepath)
    with open(filepath, "r", encoding="utf-8") as f:
        raw = f.read()

    # split by ## headings so each section stays together with its title
    parts = raw.split("\n## ")
    doc_title = parts[0].replace("# ", "").strip()
    chunks = []
    for part in parts[1:]:
        lines = part.strip().splitlines()
        sec_title = f"{doc_title} - {lines[0].strip()}"
        body = "\n".join(lines[1:]).strip()
        if body:
            chunks.append((filename, sec_title, body))
    return chunks


def run_ingestion():
    init_db()
    embedder = get_embedder()
    files = glob.glob("data/runbooks/*.md")

    with engine.begin() as conn:
        # clear old chunks so re-running ingest stays clean
        conn.execute(text("TRUNCATE TABLE runbook_chunks RESTART IDENTITY;"))

        total = 0
        for fp in files:
            for filename, sec_title, body in chunk_markdown(fp):
                vec = embedder.embed_query(f"{sec_title}\n{body}")
                vec_str = "[" + ",".join(str(x) for x in vec) + "]"
                conn.execute(
                    text("""
                        INSERT INTO runbook_chunks (source_file, section_title, content, embedding)
                        VALUES (:src, :title, :content, CAST(:emb AS vector))
                    """),
                    {"src": filename, "title": sec_title, "content": body, "emb": vec_str},
                )
                total += 1
    print(f"Done! Loaded {total} chunks from {len(files)} runbook files into Postgres.")


if __name__ == "__main__":
    run_ingestion()
