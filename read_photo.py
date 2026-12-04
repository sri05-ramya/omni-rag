import base64
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()


def answer_photo_question(photo_path, question):
    path = Path(photo_path)
    mime_types = {
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
    }
    mime_type = mime_types.get(path.suffix.lower())
    if mime_type is None:
        raise ValueError("Choose a PNG or JPEG photo.")

    encoded_photo = base64.b64encode(path.read_bytes()).decode("ascii")
    image_url = f"data:{mime_type};base64,{encoded_photo}"

    with OpenAI() as client:
        response = client.responses.create(
            model="gpt-4.1-mini",
            input=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "input_text",
                            "text": (
                                "Answer using only what is visible in the photo. "
                                "If you cannot tell, say so.\n"
                                f"Question: {question}"
                            ),
                        },
                        {"type": "input_image", "image_url": image_url},
                    ],
                }
            ],
        )

    return response.output_text