import os

import psycopg
from openpyxl import load_workbook

from read_pdf import model


def read_excel_rows(excel_file):
    workbook = load_workbook(excel_file, read_only=True, data_only=True)

    try:
        for sheet in workbook.worksheets:
            for row_number, cells in enumerate(sheet.values, start=1):
                values = [str(value) for value in cells if value is not None]
                if values:
                    yield sheet.title, row_number, " | ".join(values)
    finally:
        workbook.close()


def index_excel(excel_file, filename):
    saved_count = 0

    with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS excel_chunks (
                filename TEXT NOT NULL,
                sheet_name TEXT NOT NULL,
                row_number INTEGER NOT NULL,
                row_text TEXT NOT NULL,
                embedding VECTOR(384) NOT NULL,
                PRIMARY KEY (filename, sheet_name, row_number)
            )
        """)

        for sheet_name, row_number, row_text in read_excel_rows(excel_file):
            embedding = model.encode(row_text)
            vector_text = "[" + ",".join(str(value) for value in embedding) + "]"

            connection.execute("""
                INSERT INTO excel_chunks (
                    filename, sheet_name, row_number, row_text, embedding
                )
                VALUES (%s, %s, %s, %s, %s::vector)
                ON CONFLICT (filename, sheet_name, row_number)
                DO UPDATE SET
                    row_text = EXCLUDED.row_text,
                    embedding = EXCLUDED.embedding
            """, (filename, sheet_name, row_number, row_text, vector_text))

            saved_count += 1

    return saved_count


def find_excel_row(question, filename=None):
    embedding = model.encode(question)
    vector_text = "[" + ",".join(str(value) for value in embedding) + "]"

    with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
        return connection.execute("""
            SELECT filename, sheet_name, row_number, row_text
            FROM excel_chunks
            WHERE (%s::text IS NULL OR filename = %s)
            ORDER BY embedding <-> %s::vector
            LIMIT 1
        """, (filename, filename, vector_text)).fetchone()