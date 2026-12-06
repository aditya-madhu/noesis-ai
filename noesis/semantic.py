"""Local Sentence Transformers embeddings, persisted in workspace-scoped Qdrant."""
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from .retrieval import VERSION, chunks


def search(request):
    from qdrant_client import QdrantClient, models
    from sentence_transformers import SentenceTransformer
    import torch

    path = Path(request["model"])
    if not (path/".revision").is_file():
        raise ValueError("Install the local embedding model using scripts/setup_embeddings.py.")
    revision = (path/".revision").read_text().strip()
    torch.set_num_threads(2)
    encoder = SentenceTransformer(str(path), device="cpu", local_files_only=True, trust_remote_code=False)
    client = QdrantClient(path=request["index"])
    query = encoder.encode(request["question"], normalize_embeddings=True)
    candidates = []
    try:
        for doc in request["documents"]:
            collection = f"minilm_v{VERSION}_{doc['pages'][0].get('version', 1)}_" + revision[:10] + "_" + doc["id"]
            records = list(chunks(doc))
            if not client.collection_exists(collection):
                client.create_collection(collection, vectors_config=models.VectorParams(
                    size=len(query), distance=models.Distance.COSINE))
            if client.count(collection, exact=True).count != len(records):
                for start in range(0, len(records), 32):
                    batch = records[start:start+32]
                    vectors = encoder.encode([r["text"] for r in batch], normalize_embeddings=True)
                    client.upsert(collection, [models.PointStruct(
                        id=str(uuid5(NAMESPACE_URL, collection + str(start+i))),
                        vector=v.tolist(), payload=r) for i, (r, v) in enumerate(zip(batch, vectors))])
            for hit in client.query_points(collection, query=query.tolist(), limit=40, with_payload=True).points:
                if hit.score >= 0.22:
                    candidates.append((hit.score, dict(hit.payload, score=hit.score)))
    finally:
        client.close()
    return [item for _, item in sorted(candidates, key=lambda pair: -pair[0])[:40]]

