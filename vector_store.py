import numpy as np

EMBEDDING_MODEL = "text-embedding-3-small"
BATCH = 100


def split_text(text, size=1000, overlap=200):
    text = text.strip()
    return [text[start:start + size] for start in range(0, max(len(text) - overlap, 1), size - overlap)]


def embed(client, texts):
    vectors = []
    for start in range(0, len(texts), BATCH):
        response = client.embeddings.create(model=EMBEDDING_MODEL, input=texts[start:start + BATCH])
        vectors += [item.embedding for item in response.data]
    return np.array(vectors)


class VectorStore:
    """Keeps the passages in memory. OpenAI's vectors have length 1, so a dot product is the similarity."""

    def __init__(self, client, documents):
        self.client = client
        self.passages = [{"source": name, "text": part} for name, text in documents.items() for part in split_text(text)]
        self.vectors = embed(client, [passage["text"] for passage in self.passages])

    def search(self, query, count=5):
        scores = self.vectors @ embed(self.client, [query])[0]
        return [self.passages[i] for i in np.argsort(-scores)[:count]]
