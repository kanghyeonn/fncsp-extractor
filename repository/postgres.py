from dotenv import load_dotenv
import os
import psycopg

from models.embeddings import embed


def get_connection():
    load_dotenv()

    conn = psycopg.connect(
        host=os.getenv("POSTGRES_HOST"),
        dbname=os.getenv("POSTGRES_DATABASE"),
        user=os.getenv("POSTGRES_USER"),
        password=os.getenv("POSTGRES_PASSWORD"),
    )

    return conn

def disconnect(conn):
    conn.close()

def insert_data(conn, model, doc):
    import json
    from models.embeddings import embed

    # 모든 텍스트를 한번에 임베딩 (성능 향상)
    texts = [d["text"] for d in doc]
    embeddings = model.encode(
        texts,
        normalize_embeddings=True,
        # show_progress_bar=False,  # 진행률 숨김
        batch_size=32  # 배치 처리
    )

    with conn.cursor() as cur:
        for i, d in enumerate(doc):
            embedding = embeddings[i].tolist()
            meta = d["metadata"]

            cur.execute(
                """
                INSERT INTO business_plan_embeddings
                (id,
                 biz_no,
                 company,
                 section,
                 doc_type,
                 content,
                 embedding,
                 metadata)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s) ON CONFLICT (id) DO NOTHING
                """,
                (
                    d["id"],
                    meta.get("biz_no"),
                    meta.get("company"),
                    meta.get("section"),
                    meta.get("doc_type"),
                    d["text"],
                    embedding,
                    json.dumps(meta)
                )
            )