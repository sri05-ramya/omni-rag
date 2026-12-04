import json
import re
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen

API_URL = "http://127.0.0.1:8002"
CASES_PATH = Path(__file__).with_name("cases.json")


def normalize(text):
    return " ".join(re.findall(r"[a-z0-9]+", text.lower().replace(".", "")))


def answer_matches(case, answer):
    text = normalize(answer)

    if case["should_refuse"]:
        return any(
            phrase in text
            for phrase in (
                "couldn t find",
                "could not find",
                "does not contain",
                "doesn t contain",
                "not mentioned",
                "not provided",
                "insufficient evidence",
            )
        )

    if case["id"] == "pdf_parking":
        return "lot b" in text and "behind the office" in text

    if case["id"] == "audio_meeting":
        return "monday" in text and bool(
            re.search(r"\b(?:10|ten)\s*a\s*m\b", text)
        )

    return text == normalize(case["expected_answer"])


def run_case(case):
    payload = {
        "question": case["question"],
        "filename": case["filename"],
    }
    request = Request(
        API_URL + case["endpoint"],
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    with urlopen(request, timeout=60) as response:
        result = json.load(response)

    answer = result["answer"]
    source = result.get("source")
    answer_ok = answer_matches(case, answer)
    source_ok = source == case["expected_source"]
    passed = answer_ok and source_ok

    print(f"{'PASS' if passed else 'FAIL'} {case['id']}")
    print(f"  Answer: {'OK' if answer_ok else 'FAIL'} | {answer}")
    print(f"  Source: {'OK' if source_ok else 'FAIL'} | {source}")
    return passed


def main():
    cases = json.loads(CASES_PATH.read_text(encoding="utf-8"))
    passed = 0

    for case in cases:
        try:
            passed += run_case(case)
        except (URLError, TimeoutError, ValueError, KeyError) as error:
            print(f"ERROR {case['id']}: {error}")

    print(f"\nResult: {passed}/{len(cases)} passed")
    return 0 if passed == len(cases) else 1


if __name__ == "__main__":
    raise SystemExit(main())