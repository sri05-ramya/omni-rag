import os

import psycopg

from read_audio import read_audio_segments
from read_pdf import model as text_model


def index_audio(audio_file, filename):
    rows = []

    for segment_number, (start, end, text) in enumerate(
        read_audio_segments(audio_file), start=1
    ):
        embedding = text_model.encode(text)
        vector_text = "[" + ",".join(str(value) for value in embedding) + "]"
        rows.append((filename, segment_number, start, end, text, vector_text))

    if not rows:
        return 0

    with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS audio_segments (
                filename TEXT NOT NULL,
                segment_number INTEGER NOT NULL,
                start_seconds DOUBLE PRECISION NOT NULL,
                end_seconds DOUBLE PRECISION NOT NULL,
                transcript TEXT NOT NULL,
                embedding VECTOR(384) NOT NULL,
                PRIMARY KEY (filename, segment_number)
            )
        """)

        connection.execute(
            "DELETE FROM audio_segments WHERE filename = %s",
            (filename,),
        )

        with connection.cursor() as cursor:
            cursor.executemany("""
                INSERT INTO audio_segments (
                    filename, segment_number, start_seconds, end_seconds,
                    transcript, embedding
                )
                VALUES (%s, %s, %s, %s, %s, %s::vector)
            """, rows)

    return len(rows)


def find_audio_segment(question, filename=None):
    embedding = text_model.encode(question)
    vector_text = "[" + ",".join(str(value) for value in embedding) + "]"

    with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
        return connection.execute("""
            SELECT filename, start_seconds, end_seconds, transcript
            FROM audio_segments
            WHERE (%s::text IS NULL OR filename = %s)
            ORDER BY embedding <-> %s::vector
            LIMIT 1
        """, (filename, filename, vector_text)).fetchone()