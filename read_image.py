import os

import psycopg
import pytesseract
from PIL import Image

from read_pdf import model

pytesseract.pytesseract.tesseract_cmd = (
    r"C:\Program Files\Tesseract-OCR\tesseract.exe"
)


def read_image_text(image_file):
    with Image.open(image_file) as image:
        return pytesseract.image_to_string(image, lang="eng").strip()


def index_image(image_file, filename):
    text = read_image_text(image_file)
    if not text:
        return 0

    embedding = model.encode(text)
    vector_text = "[" + ",".join(str(value) for value in embedding) + "]"

    with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS image_text (
                filename TEXT PRIMARY KEY,
                extracted_text TEXT NOT NULL,
                embedding VECTOR(384) NOT NULL
            )
        """)
        connection.execute("""
            INSERT INTO image_text (filename, extracted_text, embedding)
            VALUES (%s, %s, %s::vector)
            ON CONFLICT (filename)
            DO UPDATE SET
                extracted_text = EXCLUDED.extracted_text,
                embedding = EXCLUDED.embedding
        """, (filename, text, vector_text))

    return 1

def find_image_text(question, filename=None):
    embedding = model.encode(question)
    vector_text = "[" + ",".join(str(value) for value in embedding) + "]"

    with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
        return connection.execute("""
            SELECT filename, extracted_text
            FROM image_text
            WHERE (%s::text IS NULL OR filename = %s)
            ORDER BY embedding <-> %s::vector, filename
            LIMIT 1
        """, (filename, filename, vector_text)).fetchone()


if __name__ == "__main__":
    print(read_image_text("omni_ragsample_ocr.png"))