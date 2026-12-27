"""The tests need no Ollama, no model downloads and no internet: small stand-ins take their place."""
import hashlib
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


@pytest.fixture(autouse=True)
def workspace(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("USE_CLOUD_SETUP", "false")
    (tmp_path / "static").mkdir()

    import rag
    import store
    from langchain_core.embeddings import Embeddings

    class WordEmbeddings(Embeddings):
        """Texts that share words get similar vectors."""
        def __init__(self, **_):
            pass

        def embed_query(self, text):
            vector = [0.0] * 256
            for word in store.tokenize(text):
                vector[int(hashlib.md5(word.encode()).hexdigest(), 16) % 256] += 1.0
            size = sum(v * v for v in vector) ** 0.5 or 1.0
            return [v / size for v in vector]

        def embed_documents(self, texts):
            return [self.embed_query(text) for text in texts]

    class WordOverlap(rag.HuggingFaceCrossEncoder):
        def __init__(self, **_):
            super(rag.HuggingFaceCrossEncoder.__mro__[1], self).__init__()

        def score(self, pairs):
            return [len(set(store.tokenize(q)) & set(store.tokenize(t))) for q, t in pairs]

    # Chroma remembers open databases by their path, so every test needs its own.
    monkeypatch.setattr(store, "DB_DIR", str(tmp_path / "vector_db"))
    monkeypatch.setattr(store, "NomicEmbeddings", WordEmbeddings)
    monkeypatch.setattr(rag, "HuggingFaceCrossEncoder", WordOverlap)
    rag.get_reranker.cache_clear()
    rag._keyword_index.cache_clear()
    yield tmp_path
    rag.get_reranker.cache_clear()
