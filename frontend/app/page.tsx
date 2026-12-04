"use client";

import { useEffect, useState, type FormEvent } from "react";

const API_URL = "http://127.0.0.1:8002";
const SOURCE_MARKER = "\n\nSource: ";

const ASK_ENDPOINTS = {
  pdf: "ask-stream",
  excel: "ask-excel",
  image: "ask-image",
  audio: "ask-audio",
  video: "ask-audio",
};

type DocumentType = keyof typeof ASK_ENDPOINTS;

type UploadResult =
  | { filename: string; chunks_saved: number }
  | { filename: string; rows_saved: number }
  | { filename: string; images_saved: number }
  | { filename: string; segments_saved: number };

type Answer<Source> = {
  answer: string;
  source: Source | null;
};

type ImageSource = { filename: string };

type ExcelSource = {
  filename: string;
  sheet: string;
  row: number;
};

type AudioSource = {
  filename: string;
  start_seconds: number;
  end_seconds: number;
};

type VideoSource = {
  filename: string;
  timestamp_seconds: number | null;
};

export default function Home() {
  const [question, setQuestion] = useState("");
  const [photoDescription, setPhotoDescription] = useState("");
  const [answer, setAnswer] = useState("");
  const [error, setError] = useState("");
  const [isAsking, setIsAsking] = useState(false);
  const [uploadStatus, setUploadStatus] = useState("");
  const [isUploading, setIsUploading] = useState(false);
  const [documentType, setDocumentType] = useState<DocumentType>("pdf");
  const [videoMode, setVideoMode] = useState<"speech" | "visual">("speech");
  const [activeFilename, setActiveFilename] = useState<string | null>(null);
  const [preview, setPreview] = useState<{ name: string; url: string } | null>(
    null,
  );

  const previewUrl = preview?.url;

  useEffect(() => {
    return () => {
      if (previewUrl) URL.revokeObjectURL(previewUrl);
    };
  }, [previewUrl]);

  const sourceStart = answer.lastIndexOf(SOURCE_MARKER);
  const answerText = sourceStart === -1 ? answer : answer.slice(0, sourceStart);
  const citation =
    sourceStart === -1
      ? ""
      : answer.slice(sourceStart + SOURCE_MARKER.length).trim();
  const pdfSource = citation.match(/^(.+), page (\d+)$/);

  async function uploadFile(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (isUploading || isAsking) return;

    const formData = new FormData(event.currentTarget);
    setIsUploading(true);
    setUploadStatus("Uploading and indexing…");

    try {
      const response = await fetch(`${API_URL}/upload`, {
        method: "POST",
        body: formData,
      });

      if (!response.ok) {
        const body = await response.json().catch(() => null);
        const message =
          typeof body?.detail === "string"
            ? body.detail
            : `Upload failed (HTTP ${response.status}).`;
        throw new Error(message);
      }

      const result: UploadResult = await response.json();
      setActiveFilename(result.filename);

      if ("segments_saved" in result) {
        const isVideo = result.filename.toLowerCase().endsWith(".mp4");
        setDocumentType(isVideo ? "video" : "audio");
        setPhotoDescription("");
        setUploadStatus(
          `Indexed ${result.segments_saved} transcript segment(s) from ${result.filename}.`,
        );
      } else if ("images_saved" in result) {
        setDocumentType("image");
        setUploadStatus(
          `Indexed ${result.images_saved} image from ${result.filename}.`,
        );
      } else if ("rows_saved" in result) {
        setDocumentType("excel");
        setUploadStatus(
          `Indexed ${result.rows_saved} rows from ${result.filename}.`,
        );
      } else {
        setDocumentType("pdf");
        setUploadStatus(
          `Indexed ${result.chunks_saved} chunks from ${result.filename}.`,
        );
      }

      setAnswer("");
      setError("");
    } catch (error) {
      setUploadStatus(error instanceof Error ? error.message : "Upload failed.");
    } finally {
      setIsUploading(false);
    }
  }

  async function askQuestion() {
    const text = question.trim();
    if (!text || isAsking || isUploading) return;

    const description = photoDescription.trim();
    const usePhotoSearch = description.length > 0;
    const useVideoVision =
      !usePhotoSearch && documentType === "video" && videoMode === "visual";

    const endpoint = usePhotoSearch
      ? "ask-photo"
      : useVideoVision
        ? "ask-video"
        : ASK_ENDPOINTS[documentType];

    setAnswer("");
    setError("");
    setIsAsking(true);

    try {
      const response = await fetch(`${API_URL}/${endpoint}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(
          usePhotoSearch
            ? { description, question: text }
            : { question: text, filename: activeFilename },
        ),
      });

      if (!response.ok) {
        const body = await response.json().catch(() => null);
        const message =
          typeof body?.detail === "string"
            ? body.detail
            : `FastAPI returned HTTP ${response.status}.`;
        throw new Error(message);
      }

      if (usePhotoSearch || documentType === "image") {
        const result: Answer<ImageSource> = await response.json();
        const sourceText = result.source
          ? `${SOURCE_MARKER}${result.source.filename}`
          : "";

        setAnswer(result.answer + sourceText);
        return;
      }

      if (useVideoVision) {
        const result: Answer<VideoSource> = await response.json();
        const source = result.source;
        const sourceText = source
          ? `${SOURCE_MARKER}${source.filename}, ${
              source.timestamp_seconds === null
                  ? "no supporting frame found"
                : `frame at ${source.timestamp_seconds} seconds`
            }`
          : "";

        setAnswer(result.answer + sourceText);
        return;
      }

      if (documentType === "audio" || documentType === "video") {
        const result: Answer<AudioSource> = await response.json();
        const source = result.source;
        const sourceText = source
          ? `${SOURCE_MARKER}${source.filename}, ${source.start_seconds}–${source.end_seconds} seconds`
          : "";

        setAnswer(result.answer + sourceText);
        return;
      }

      if (documentType === "excel") {
        const result: Answer<ExcelSource> = await response.json();
        const source = result.source;
        const sourceText = source
          ? `${SOURCE_MARKER}${source.filename}, sheet ${source.sheet}, row ${source.row}`
          : "";

        setAnswer(result.answer + sourceText);
        return;
      }

      if (!response.body) {
        throw new Error("FastAPI returned no response body.");
      }

      const reader = response.body.getReader();
      const decoder = new TextDecoder();

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        const piece = decoder.decode(value, { stream: true });
        setAnswer((previous) => previous + piece);
      }

      const remainingText = decoder.decode();
      setAnswer((previous) => previous + remainingText);
    } catch (error) {
      setError(error instanceof Error ? error.message : "The request failed.");
    } finally {
      setIsAsking(false);
    }
  }

  return (
    <main className="mx-auto max-w-xl p-6">
      <h1 className="mb-6 text-3xl font-bold">OmniRAG</h1>

      <form className="mb-6" onSubmit={uploadFile}>
        <label htmlFor="document" className="mb-2 block">
          Choose a PDF, Excel file, image, audio, or video
        </label>
        <input
          id="document"
          name="file"
          type="file"
          accept=".pdf,.xlsx,.png,.jpg,.jpeg,.wav,.mp3,.m4a,.mp4"
          required
          disabled={isUploading || isAsking}
          className="block w-full rounded-md border border-gray-500 p-3"
          onChange={(event) => {
            const file = event.target.files?.[0];
            setUploadStatus("");

            if (file && file.name.toLowerCase().endsWith(".pdf")) {
              setPreview({ name: file.name, url: URL.createObjectURL(file) });
            } else {
              setPreview(null);
            }
          }}
        />
        <button
          type="submit"
          disabled={isUploading || isAsking}
          className="mt-3 rounded-md bg-blue-700 px-4 py-2 text-white disabled:opacity-50"
        >
          {isUploading ? "Uploading…" : "Upload file"}
        </button>
        <p className="mt-2" role="status">
          {uploadStatus}
        </p>
      </form>

      <div className="mb-4">
        <label htmlFor="photo-description" className="mb-2 block">
          Find an indexed photo (optional)
        </label>
        <input
          id="photo-description"
          type="text"
          placeholder="A bus beside a red car"
          className="w-full rounded-md border border-gray-500 p-3"
          value={photoDescription}
          onChange={(event) => setPhotoDescription(event.target.value)}
        />
      </div>

      {documentType === "video" && (
        <div className="mb-4">
          <label htmlFor="video-mode" className="mb-2 block">
            What do you want to ask about?
          </label>
          <select
            id="video-mode"
            className="rounded-md border border-gray-500 bg-transparent p-2"
            value={videoMode}
            onChange={(event) =>
              setVideoMode(event.target.value === "visual" ? "visual" : "speech")
            }
          >
            <option value="speech">What was said</option>
            <option value="visual">What was shown (sampled frames)</option>
          </select>
        </div>
      )}

      <label htmlFor="question" className="mb-2 block">
        Your question
      </label>
      <input
        id="question"
        type="text"
        placeholder="Type a question about your file"
        className="w-full rounded-md border border-gray-500 p-3"
        value={question}
        onChange={(event) => setQuestion(event.target.value)}
      />
      <button
        type="button"
        onClick={askQuestion}
        disabled={isAsking || isUploading || !question.trim()}
        className="mt-3 rounded-md bg-blue-700 px-4 py-2 text-white disabled:opacity-50"
      >
        {isAsking ? "Asking…" : "Ask"}
      </button>

      {error && <p className="mt-4 text-red-500">{error}</p>}
      {answer && (
        <div className="mt-4">
          <p className="whitespace-pre-wrap">{answerText}</p>

          {!isAsking && citation && (
            <p className="mt-2 text-sm text-gray-500">
              {pdfSource && preview && pdfSource[1] === preview.name ? (
                <a
                  href={`${preview.url}#page=${pdfSource[2]}`}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-blue-600 underline dark:text-blue-400"
                >
                  {pdfSource[1]} · Page {pdfSource[2]}
                </a>
              ) : (
                `Source: ${citation}`
              )}
            </p>
          )}
        </div>
      )}
    </main>
  );
}