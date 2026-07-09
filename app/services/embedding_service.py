import hashlib

DIMENSIONS = 128


def generate_embedding(text: str) -> dict:
    if not text or not text.strip():
        return {"embedding": [0.0] * DIMENSIONS, "model": "mock-v1"}

    seed = int(hashlib.sha256(text.encode()).hexdigest(), 16)
    embedding = []
    for _ in range(DIMENSIONS):
        seed = (seed * 6364136223846793005 + 1442695040888963407) & 0xFFFFFFFFFFFFFFFF
        val = ((seed >> 33) / 0x7FFFFFFF) - 1.0
        embedding.append(round(val, 6))

    return {"embedding": embedding, "model": "mock-v1"}
