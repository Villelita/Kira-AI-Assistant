"""Local Qwen encoder and normalized float32 vector encoding."""

import hashlib
import math
import struct
from typing import Self

from .chat import InferenceError
from .llama import LOCAL_ROOT, LlamaServer, _json_object


EMBEDDING_PATH = LOCAL_ROOT / "models" / "Qwen3-Embedding-0.6B-Q8_0.gguf"
EMBEDDING_SHA256 = "06507c7b42688469c4e7298b0a1e16deff06caf291cf0a5b278c308249c3e439"
DIMENSIONS = 1024
VECTOR = struct.Struct(f"<{DIMENSIONS}f")
EMBEDDING_CONTEXT = 8192
QUERY_INSTRUCTION = "Retrieve a passage that answers the question, including relevant passages using different wording."
MODEL_KEY = (
    f"qwen3-embedding:{EMBEDDING_SHA256}:last:normalized-f32le:{DIMENSIONS}:filename-stem:{QUERY_INSTRUCTION}"
)


def encode_vector(values: object) -> bytes:
    if (not isinstance(values, list) or len(values) != DIMENSIONS
            or any(type(value) not in (int, float) for value in values)):
        raise InferenceError("The embedding engine returned an invalid vector shape or element type.")
    try:
        norm = math.hypot(*values)
    except OverflowError as error:
        raise InferenceError("The embedding engine returned an invalid vector value.") from error
    if not math.isfinite(norm) or norm == 0:
        raise InferenceError("The embedding engine returned a non-finite or zero vector.")
    return VECTOR.pack(*(value / norm for value in values))


class LocalEmbeddings(LlamaServer):
    def __init__(self) -> None:
        super().__init__(
            EMBEDDING_PATH, "local-embeddings",
            (
                "--embedding", "--pooling", "last", "--ctx-size", str(EMBEDDING_CONTEXT),
                "--batch-size", str(EMBEDDING_CONTEXT), "--ubatch-size", str(EMBEDDING_CONTEXT),
            ),
            "Run scripts/setup-llama.ps1 -IncludeEmbeddings to prepare the local embedding model.",
        )

    def __enter__(self) -> Self:
        if self.model_path.is_file():
            with self.model_path.open("rb") as weights:
                digest = hashlib.file_digest(weights, "sha256").hexdigest()
            if digest != EMBEDDING_SHA256:
                raise InferenceError("The local embedding model does not match the published SHA-256.")
        return super().__enter__()

    def embed(self, texts: list[str]) -> list[bytes]:
        if not texts:
            return []
        if any(len(text.encode("utf-8")) > EMBEDDING_CONTEXT - 32 for text in texts):
            raise InferenceError("An embedding input exceeds the local encoder's size limit.")

        payload = {"model": self.alias, "input": texts, "encoding_format": "float"}
        with self._request("/v1/embeddings", payload) as response:
            data = _json_object(response.read()).get("data")
        if not isinstance(data, list) or len(data) != len(texts):
            raise InferenceError("The embedding engine returned an incomplete batch.")

        vectors: dict[int, bytes] = {}
        for item in data:
            index = item.get("index") if isinstance(item, dict) else None
            if type(index) is not int or not 0 <= index < len(texts) or index in vectors:
                raise InferenceError("The embedding engine returned an invalid batch index.")
            vectors[index] = encode_vector(item.get("embedding"))
        return [vectors[index] for index in range(len(texts))]

    def query(self, question: str) -> bytes:
        return self.embed([f"Instruct: {QUERY_INSTRUCTION}\nQuery:{question.strip()}"])[0]
