import os
import psycopg
from dotenv import load_dotenv

load_dotenv()
conn = psycopg.connect(os.environ["DATABASE_URL"])

rows = conn.execute("""
    SELECT word, embedding <-> '[0.9, 0.1, 0.0]' AS distance
    FROM items
    ORDER BY distance
""").fetchall()

for word, distance in rows:
    print(word, round(distance, 2))

conn.close()