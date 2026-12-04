from faster_whisper import WhisperModel

model = WhisperModel("base.en", device="cpu", compute_type="int8")


def read_audio_segments(audio_file):
    segments, info = model.transcribe(audio_file, language="en")

    for segment in segments:
        text = segment.text.strip()
        end = min(segment.end, info.duration)

        if text and segment.start < end:
            yield segment.start, end, text


if __name__ == "__main__":
    for start, end, text in read_audio_segments("sample_meeting.wav"):
        print(f"{start:.2f}s–{end:.2f}s: {text}")