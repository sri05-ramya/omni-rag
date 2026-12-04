import base64
import json
from io import BytesIO

import av
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()


def sample_video_frames(video_path):
    frames = []
    next_sample_time = 0.0

    with av.open(str(video_path)) as video:
        for frame in video.decode(video=0):
            timestamp = frame.time
            if timestamp is None or timestamp < next_sample_time:
                continue

            frames.append((timestamp, frame.to_image()))
            next_sample_time = timestamp + 2.0

            if len(frames) == 3:
                break

    return frames


def frame_to_image_url(image):
    with BytesIO() as buffer:
        image.save(buffer, format="PNG")
        encoded = base64.b64encode(buffer.getvalue()).decode("ascii")

    return f"data:image/png;base64,{encoded}"


def answer_video_question(video_path, question):
    frames = sample_video_frames(video_path)
    if not frames:
        raise ValueError("No video frame with a timestamp was found.")

    content = [
        {
            "type": "input_text",
            "text": (
                "Answer using only what is visible in the numbered frames. "
                "Choose one frame that supports your answer. "
                "If no frame supports an answer, say you cannot tell "
                "and set frame_number to null.\n"
                f"Question: {question}"
            ),
        }
    ]

    for frame_number, (timestamp, image) in enumerate(frames, start=1):
        content.append(
            {
                "type": "input_text",
                "text": f"Frame {frame_number} at {timestamp:.2f} seconds",
            }
        )
        content.append(
            {
                "type": "input_image",
                "image_url": frame_to_image_url(image),
            }
        )

    with OpenAI() as client:
        response = client.responses.create(
            model="gpt-4.1-mini",
            input=[{"role": "user", "content": content}],
            text={
                "format": {
                    "type": "json_schema",
                    "name": "video_answer",
                    "strict": True,
                    "schema": {
                        "type": "object",
                        "properties": {
                            "answer": {"type": "string"},
                            "frame_number": {
                                "type": ["integer", "null"],
                                "enum": [None, *range(1, len(frames) + 1)],
                            },
                        },
                        "required": ["answer", "frame_number"],
                        "additionalProperties": False,
                    },
                }
            },
        )

    if not response.output_text:
        return "I couldn't get an answer from the sampled frames.", None

    result = json.loads(response.output_text)
    frame_number = result["frame_number"]
    timestamp = None if frame_number is None else frames[frame_number - 1][0]

    return result["answer"], timestamp