from sentence_transformers import SentenceTransformer
from sentence_transformers.util import cos_sim

# Load a small, free embedding model (downloads about 90 MB the first time)
model = SentenceTransformer("all-MiniLM-L6-v2")

sentences = [
    "The vehicle was repaired on Monday.",
    "I ate a banana for breakfast.",
    "Our revenue grew 20% this quarter.",
]
question = "When was the car fixed?"

# Turn the text into vectors
sentence_vectors = model.encode(sentences)
question_vector = model.encode(question)

print("Vector length:", len(question_vector))
print("First 5 numbers:", question_vector[:5])

# How similar is the question to each sentence?
scores = cos_sim(question_vector, sentence_vectors)[0]
for sentence, score in zip(sentences, scores):
    print(round(float(score), 2), sentence)