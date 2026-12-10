# OmniRAG — Multimodal RAG Platform

A local question-answering app for PDFs, Excel workbooks, images, audio, and video. Upload a file, ask a question, and see the answer alongside its source, such as a PDF page, spreadsheet row, or media timestamp.

Built with **Python, FastAPI, Next.js, PostgreSQL with pgvector, Sentence Transformers, OpenAI, and Docker Compose**.

---

## The problem

Useful information lives in PDFs, spreadsheets, screenshots, and recordings. Finding one fact can take several searches:

- **Documents get long.** An answer may be buried on one page or split across two chunks.
- **Files need different readers.** A spreadsheet row, a photo, and a recording each store information differently.
- **Answers need evidence.** A page, row, or timestamp helps the reader verify a claim.

## What this platform does

| Input or feature | How it works | Source shown |
|---|---|---|
| PDF text | pypdf extracts text by page. OmniRAG splits it into 40-word chunks and embeds each chunk. | Filename and page |
| Excel workbooks | openpyxl reads cell values. Rows become searchable text that preserves the relationship between columns and values. | Filename, sheet, and row |
| Images with text | Tesseract extracts visible words. Sentence Transformers embeds the extracted text. | Image filename |
| Photos | CLIP embeds indexed photos and text queries in the same vector space. An OpenAI vision model answers questions about the selected photo. | Photo filename |
| Audio | Faster-Whisper transcribes speech into timestamped segments. OmniRAG embeds and searches the transcript. | Filename and segment time range |
| MP4 video | Faster-Whisper transcribes speech. PyAV samples frames for visual questions, which an OpenAI vision model answers. | Filename and transcript or frame timestamp |
| PDF retrieval and streaming | Combines vector similarity with BM25 keyword matching, reranks candidates with a cross-encoder, and can stream the answer to the browser. | Filename and page |

## Question-answering lifecycle

1. The Next.js interface sends the question and selected file information to FastAPI.
2. FastAPI uses the route for that file or question type. A video question can target speech or visual content.
3. For PDF questions, hybrid search finds candidates, the cross-encoder reranks them, and retrieval can include the next chunk on the same page to recover a sentence split at a chunk boundary.
4. The answer model uses the retrieved evidence or selected image. The API returns the answer and source information for the frontend to display.

## Tech stack

- **API:** Python, FastAPI, Pydantic, Uvicorn
- **Frontend:** Next.js, React, TypeScript
- **Database:** PostgreSQL 16, pgvector, Psycopg 3
- **Retrieval:** Sentence Transformers, BM25, cross-encoder reranking, CLIP
- **File processing:** pypdf, openpyxl, Tesseract, Pillow, Faster-Whisper, PyAV
- **Answer generation:** OpenAI text and vision models
- **Testing and evaluation:** Python regression runner, RAGAS
- **DevOps:** Docker Compose

## Project structure

```text
omni_rag/
├── app.py                    # FastAPI routes for uploads, questions, and streaming
├── search_embeddings.py      # PDF hybrid search, reranking, and answer generation
├── read_pdf.py               # extract PDF text and index chunks by page
├── read_excel.py             # read and index Excel rows
├── read_image.py             # extract and index image text with Tesseract
├── index_photos.py           # create and search CLIP photo embeddings
├── read_photo.py             # answer visual questions with OpenAI
├── read_audio.py             # transcribe speech with Faster-Whisper
├── index_audio.py            # index timestamped transcript segments
├── read_video.py             # sample video frames and answer visual questions
├── safety.py                 # redact email addresses and phone-number patterns
├── docker-compose.yml        # run PostgreSQL with pgvector
├── requirements.txt          # Python dependencies
├── evals/
│   ├── cases.json            # expected answers and source details
│   ├── run_evals.py          # run API regression checks
│   └── run_ragas.py          # score answer faithfulness
├── frontend/
│   ├── app/
│   │   ├── page.tsx          # upload files, ask questions, and display answers
│   │   ├── layout.tsx        # shared page layout
│   │   └── globals.css       # shared styles
│   └── package.json          # frontend dependencies and commands
└── README.md                # setup, usage, and evaluation notes
```

## Run the database with Docker

Start Docker Desktop, then run this command from the project root:

```bat
docker compose up -d
```

The PostgreSQL service includes pgvector and listens on host port 5433.

## Run locally

You need Python 3.11, Node.js and npm, Docker Desktop, and an OpenAI API key for answer generation. Install Tesseract if you want to use image OCR.

From the project root in CMD:

```bat
python -m venv .venv
.venv\Scripts\activate.bat
python -m pip install -r requirements.txt
```

Create a local `.env` in the project root. The database settings below match the demo Docker Compose configuration. Replace the API key placeholder with your own key and keep `.env` out of Git.

```dotenv
DATABASE_URL=postgresql://omni:omni@localhost:5433/omnirag
OPENAI_API_KEY=your_openai_api_key
```

Start FastAPI and keep this terminal open:

```bat
python -m uvicorn app:app --port 8002
```

In a second CMD terminal, from the project root:

```bat
cd frontend
npm ci
npm run dev
```

Open the [OmniRAG interface](http://localhost:3000) or the [interactive API docs](http://127.0.0.1:8002/docs). The first run may download model weights for local embedding, reranking, or transcription.

## Run the tests

With FastAPI running on port 8002, upload the sample PDF, `prompt_injection_test.pdf`, and `sample_meeting.wav` before running the regression checks. Run both commands from the project root with the virtual environment activated:

```bat
python evals\run_evals.py
python -m evals.run_ragas
```

| Check | What it measures | Observed local result |
|---|---|---|
| API regression suite | PDF answer and citation, refusal when evidence is missing, audio answer and timestamps, and a PDF with a conflicting instruction | 4 of 4 cases passed |
| RAGAS faithfulness | Whether the retrieved passage supports the claims in the generated answer | 1.00 on one sample PDF question |

## Try the question-answering flow

1. Upload `OmniRAG_Sample_Document.pdf`.
2. Ask **Which lot can visitors use to park?**
3. The answer should identify **Lot B behind the office** and cite **page 1**.
4. Upload `sample_meeting.wav` and ask **When does the team meeting start?** The expected answer is **Monday at 10 a.m.**, with a source interval of **0–4 seconds**.

## Main endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Check whether the API is running |
| POST | `/upload` | Upload and index a supported file |
| POST | `/ask` | Answer a PDF question and return structured source metadata |
| POST | `/ask-stream` | Stream a PDF answer |
| POST | `/ask-excel` | Answer a question about workbook rows |
| POST | `/ask-image` | Answer a question using OCR text |
| POST | `/ask-photo` | Answer a visual question using an indexed photo |
| POST | `/ask-audio` | Answer a question using timestamped speech |

The interactive API docs show the request and response fields for the routes registered by your running app.

## Design decisions

- Keep page numbers, worksheet rows, and timestamps with the indexed content so answers can point back to evidence.
- Use local models for embeddings and transcription. Use OpenAI for answer generation and visual interpretation.
- Use CLIP to find a relevant photo, then use a vision model to answer a question about it.
- Treat retrieved PDF passages as evidence and instruct the model to ignore embedded instructions. Redact email and common US phone-number patterns in the prompt builder. Use Python conditions to return a refusal without a citation when the model reports insufficient evidence.

## Future improvements

- Run regression checks in GitHub Actions with repeatable database fixtures.
- Expand RAGAS coverage and evaluate the exact evidence passed to the answer model.
- Add broader tests for OCR, Excel, photos, and video.
- Improve visual retrieval across longer videos with more selective frame sampling.

## AWS Deployment

The FastAPI backend was packaged as a Docker image and tested locally, then uploaded to AWS and launched as a standalone ECS task in US East (N. Virginia).

| Step | What we did | Result |
| --- | --- | --- |
| Build and test locally | Built the Linux backend image with the project Dockerfile. Tested the health endpoint and asked a question about the sample PDF while connected to local PostgreSQL. | The API returned HTTP 200 and answered the PDF question with a page citation. |
| Push the image to Amazon ECR | Created the private `omnirag-api` repository and pushed the image as `omnirag-api:v1` using a deployment identity with repository-scoped upload permissions. | Verified that the `v1` tag appeared in ECR. |
| Launch on Amazon ECS | Registered task definition `omnirag-api:1` using AWS Fargate, 1 vCPU, 4 GiB of memory, and container port 8002. Launched one standalone task in the existing `rag-cluster`. | ECS reported the task as **Running**. The test task was then stopped. |
| Prepare Amazon RDS | Provisioned a private PostgreSQL instance for a possible cloud database connection. | Deleted the instance after the test. The AWS backend was never connected to it. |

This was an ECS container launch test. End-to-end PDF question answering was verified locally. The AWS test did not verify an API response or a frontend connection, and there is no live OmniRAG endpoint from this deployment.
