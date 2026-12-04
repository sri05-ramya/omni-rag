from fastapi import FastAPI, HTTPException, UploadFile
from pydantic import BaseModel
from pypdf.errors import PdfReadError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from read_excel import find_excel_row, index_excel
from search_embeddings import answer_question, build_prompt, stream_answer
from search_embeddings import answer_question, stream_answer
from openai import OpenAI
from read_image import find_image_text, index_image
from pathlib import Path
from index_photos import find_photo
from read_photo import answer_photo_question
from index_audio import find_audio_segment, index_audio
from read_video import answer_video_question
from shutil import copyfileobj
from uuid import uuid4
from read_pdf import index_pdf

app = FastAPI(title="OmniRAG")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_methods=["POST"],
    allow_headers=["Content-Type"],
)


@app.get("/")
def home():
    return {"message": "Welcome to OmniRAG"}


class AskRequest(BaseModel):
    question: str
    filename: str | None = None


@app.post("/ask")
def ask(request: AskRequest):
    return answer_question(request.question, request.filename)



@app.post("/upload")
def upload_pdf(file: UploadFile):
    filename = file.filename
    if filename and filename.lower().endswith(".mp4"):
        saved_filename = f"video-{uuid4().hex}.mp4"
        video_path = Path(__file__).resolve().parent / saved_filename

        try:
            with video_path.open("xb") as destination:
                copyfileobj(file.file, destination)

            saved_count = index_audio(str(video_path), saved_filename)
        except Exception:
            video_path.unlink(missing_ok=True)
            raise

        return {
            "filename": saved_filename,
            "segments_saved": saved_count,
        }
    if filename and filename.lower().endswith((".wav", ".mp3", ".m4a")):
        saved_count = index_audio(file.file, filename)
        if saved_count == 0:
            raise HTTPException(
                status_code=422,
                detail="No speech was found in this audio file.",
            )
        return {"filename": filename, "segments_saved": saved_count}
    if filename and filename.lower().endswith((".png", ".jpg", ".jpeg")):
        saved_count = index_image(file.file, filename)
        if saved_count == 0:
            raise HTTPException(
                status_code=422,
                detail="No readable text was found in this image.",
            )
        return {"filename": filename, "images_saved": saved_count}

    if filename and filename.lower().endswith(".xlsx"):
        saved_count = index_excel(file.file, filename)
        return {"filename": filename, "rows_saved": saved_count}
    if not filename or not filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Please upload a PDF file.")

    try:
        saved_count = index_pdf(file.file, filename)
    except PdfReadError as exc:
        raise HTTPException(
            status_code=400, detail="The uploaded PDF could not be read."
        ) from exc

    return {"filename": filename, "chunks_saved": saved_count}

@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/stream-test")
def stream_test():
    def generate():
        yield "First piece\n"
        yield "Second piece\n"
        yield "Third piece\n"

    return StreamingResponse(generate(), media_type="text/plain")

@app.post("/ask-stream")
def ask_stream(request: AskRequest):
    return StreamingResponse(
        stream_answer(request.question, request.filename),
        media_type="text/plain",
    )

@app.post("/ask-excel")
def ask_excel(request: AskRequest):
    result = find_excel_row(request.question,request.filename)
    if result is None:
        return {"answer": "No Excel rows are indexed yet.", "source": None}

    filename, sheet_name, row_number, row_text = result
    prompt = build_prompt(request.question, row_text)

    with OpenAI() as client:
        response = client.responses.create(model="gpt-4.1-mini", input=prompt)

    return {
        "answer": response.output_text,
        "source": {
            "filename": filename,
            "sheet": sheet_name,
            "row": row_number,
        },
    }

@app.post("/ask-image")
def ask_image(request: AskRequest):
    result = find_image_text(request.question, request.filename)
    if result is None:
        return {"answer": "No matching image text was found.", "source": None}

    filename, extracted_text = result
    prompt = build_prompt(request.question, extracted_text)

    with OpenAI() as client:
        response = client.responses.create(model="gpt-4.1-mini", input=prompt)

    return {
        "answer": response.output_text,
        "source": {"filename": filename},
    }

class PhotoAskRequest(BaseModel):
    description: str
    question: str


@app.post("/ask-photo")
def ask_photo(request: PhotoAskRequest):
    match = find_photo(request.description)
    if match is None:
        return {"answer": "No photos are indexed yet.", "source": None}

    photo_path = Path(match[0])
    if not photo_path.is_file():
        raise HTTPException(
            status_code=404,
            detail="The indexed photo could not be opened.",
        )

    return {
        "answer": answer_photo_question(photo_path, request.question),
        "source": {"filename": photo_path.name},
    }

@app.post("/ask-audio")
def ask_audio(request: AskRequest):
    result = find_audio_segment(request.question, request.filename)
    if result is None:
        return {"answer": "No matching audio transcript was found.", "source": None}

    filename, start, end, transcript = result
    prompt = build_prompt(request.question, transcript)

    with OpenAI() as client:
        response = client.responses.create(model="gpt-4.1-mini", input=prompt)

    return {
        "answer": response.output_text,
        "source": {
            "filename": filename,
            "start_seconds": start,
            "end_seconds": end,
        },
    }

@app.post("/ask-video")
def ask_video(request: AskRequest):
    filename = request.filename or ""
    if Path(filename).name != filename or not filename.lower().endswith(".mp4"):
        raise HTTPException(status_code=400, detail="Enter an MP4 filename.")

    project_folder = Path(__file__).resolve().parent
    video_path = (project_folder / filename).resolve()

    if video_path.parent != project_folder or not video_path.is_file():
        raise HTTPException(status_code=404, detail="Video file not found.")

    answer, timestamp = answer_video_question(video_path, request.question)

    return {
        "answer": answer,
        "source": {
            "filename": video_path.name,
            "timestamp_seconds": timestamp,
        },
    }