import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from PIL import Image
from sentence_transformers import SentenceTransformer

load_dotenv()

clip_model = SentenceTransformer("sentence-transformers/clip-ViT-B-32")


def index_photo(photo_path):
    path = Path(photo_path).resolve()

    with Image.open(path) as image:
        embedding = clip_model.encode(
            image.convert("RGB"),
            normalize_embeddings=True,
        )

    vector_text = "[" + ",".join(str(value) for value in embedding) + "]"

    with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS photo_embeddings (
                photo_path TEXT PRIMARY KEY,
                embedding VECTOR(512) NOT NULL
            )
        """)

        connection.execute("""
            INSERT INTO photo_embeddings (photo_path, embedding)
            VALUES (%s, %s::vector)
            ON CONFLICT (photo_path)
            DO UPDATE SET embedding = EXCLUDED.embedding
        """, (str(path), vector_text))

    return path.name


def find_photo(description):
    embedding = clip_model.encode(description, normalize_embeddings=True)
    vector_text = "[" + ",".join(str(value) for value in embedding) + "]"

    with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
        return connection.execute("""
            SELECT photo_path
            FROM photo_embeddings
            ORDER BY embedding <=> %s::vector
            LIMIT 1
        """, (vector_text,)).fetchone()