import os

import psycopg
from dotenv import load_dotenv
from sentence_transformers import SentenceTransformer

load_dotenv()

sentence = "Where can I park my car?"
model = SentenceTransformer("all-MiniLM-L6-v2")
embedding = model.encode(sentence)
vector_text = "[" + ",".join(str(value) for value in embedding) + "]"

with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
    connection.execute("CREATE EXTENSION IF NOT EXISTS vector")
    connection.execute("""
        CREATE TABLE IF NOT EXISTS sentence_embeddings (
            sentence TEXT PRIMARY KEY,
            embedding VECTOR(384) NOT NULL
        )
    """)
    connection.execute("""
        INSERT INTO sentence_embeddings (sentence, embedding)
        VALUES (%s, %s::vector)
        ON CONFLICT (sentence)
        DO UPDATE SET embedding = EXCLUDED.embedding
    """, (sentence, vector_text))

print(f"Saved the sentence and its {len(embedding)}-number embedding.")