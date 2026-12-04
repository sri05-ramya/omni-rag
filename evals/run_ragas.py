import asyncio

from dotenv import load_dotenv
from openai import AsyncOpenAI
from ragas.llms import llm_factory
from ragas.metrics.collections import Faithfulness

from safety import redact_pii
from search_embeddings import answer_question, find_passage

load_dotenv()


async def main():
    question = "Which lot can visitors use to park?"
    filename = "OmniRAG_Sample_Document.pdf"

    match = find_passage(question, filename)
    if match is None:
        raise SystemExit("The sample PDF has no indexed passages.")

    _, _, passage = match

    result = answer_question(question, filename)
    if result["source"] is None:
        raise SystemExit("OmniRAG did not return a supported answer to score.")

    answer = result["answer"]

    async with AsyncOpenAI() as client:
        scorer = Faithfulness(llm=llm_factory("gpt-4.1-mini", client=client))
        score = await scorer.ascore(
            user_input=redact_pii(question),
            response=redact_pii(answer),
            retrieved_contexts=[redact_pii(passage)],
        )

    print(f"Answer: {answer}")
    print(f"Faithfulness: {score.value:.2f}")


if __name__ == "__main__":
    asyncio.run(main())