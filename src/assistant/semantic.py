"""Build vector snapshots and rank current passages by exact cosine similarity."""

import heapq
import math
from typing import Protocol

from .embeddings import MODEL_KEY, VECTOR
from .knowledge import PASSAGE_LIMIT, KnowledgeError, KnowledgeIndex, Passage


EMBEDDING_BATCH_SIZE = 8


class PassageEncoder(Protocol):
    def embed(self, texts: list[str]) -> list[bytes]: ...


def build_embeddings(index: KnowledgeIndex, encoder: PassageEncoder) -> int:
    after = written = 0
    while snapshots := index.pending_embeddings(MODEL_KEY, after=after, limit=EMBEDDING_BATCH_SIZE):
        vectors = encoder.embed([f"{snapshot.source_name}\n{snapshot.text}" for snapshot in snapshots])
        written += index.store_embeddings(MODEL_KEY, snapshots, vectors)
        after = snapshots[-1].id
    return written


def rank_passages(index: KnowledgeIndex, query: bytes) -> list[Passage]:
    query_values = VECTOR.unpack(query)

    def score(candidate: tuple[int, Passage, bytes]) -> tuple[float, int]:
        rowid, _, vector = candidate
        if not isinstance(vector, bytes) or len(vector) != VECTOR.size:
            raise KnowledgeError("The semantic index contains an invalid vector.")
        similarity = math.sumprod(query_values, VECTOR.unpack(vector))
        if not math.isfinite(similarity):
            raise KnowledgeError("The semantic index contains a non-finite vector.")
        return similarity, -rowid

    candidates = index.embedding_candidates(MODEL_KEY)
    return [passage for _, passage, _ in heapq.nlargest(PASSAGE_LIMIT, candidates, key=score)]
