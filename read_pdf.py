import os

import psycopg
from dotenv import load_dotenv
from pypdf import PdfReader
from sentence_transformers import SentenceTransformer

load_dotenv()

model = SentenceTransformer("all-MiniLM-L6-v2")


def index_pdf(pdf_file, filename):
    reader = PdfReader(pdf_file)
    chunk_size = 40
    saved_count = 0

    with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS pdf_chunks (
                filename TEXT NOT NULL,
                page_number INTEGER NOT NULL,
                word_start INTEGER NOT NULL,
                chunk_text TEXT NOT NULL,
                embedding VECTOR(384) NOT NULL,
                PRIMARY KEY (filename, page_number, word_start)
            )
        """)

        for page_number, page in enumerate(reader.pages, start=1):
            words = (page.extract_text() or "").split()

            for start in range(0, len(words), chunk_size):
                chunk = " ".join(words[start:start + chunk_size])
                embedding = model.encode(chunk)
                vector_text = "[" + ",".join(str(value) for value in embedding) + "]"

                connection.execute("""
                    INSERT INTO pdf_chunks (
                        filename, page_number, word_start, chunk_text, embedding
                    )
                    VALUES (%s, %s, %s, %s, %s::vector)
                    ON CONFLICT (filename, page_number, word_start)
                    DO UPDATE SET
                        chunk_text = EXCLUDED.chunk_text,
                        embedding = EXCLUDED.embedding
                """, (filename, page_number, start, chunk, vector_text))

                saved_count += 1

    return saved_count


if __name__ == "__main__":
    filename = "OmniRAG_Sample_Document.pdf"
    saved_count = index_pdf(filename, filename)
    print(f"Saved {saved_count} chunks from {filename}.")