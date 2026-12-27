"""Where document chunks are kept: a vector store for meaning, and a keyword index for exact words."""
import os
import pickle
import re

from dotenv import load_dotenv
from langchain_chroma import Chroma
from langchain_ollama import OllamaEmbeddings

load_dotenv()

DB_DIR = "vector_db"


def use_cloud() -> bool:
    return os.getenv("USE_CLOUD_SETUP", "false").lower() == "true"


class NomicEmbeddings(OllamaEmbeddings):
    """nomic-embed-text is trained with a prefix that says what the text is for, and Ollama doesn't add it."""

    def embed_documents(self, texts):
        return super().embed_documents([f"search_document: {text}" for text in texts])

    def embed_query(self, text):
        return super().embed_documents([f"search_query: {text}"])[0]


def get_vector_store():
    if not use_cloud():
        return Chroma(persist_directory=DB_DIR, embedding_function=NomicEmbeddings(model="nomic-embed-text"))

    from langchain_openai import OpenAIEmbeddings
    from langchain_pinecone import PineconeVectorStore

    api_key, index_name, openai_key = (os.getenv(k) for k in ("PINECONE_API_KEY", "PINECONE_INDEX_NAME", "OPENAI_API_KEY"))
    if not all([api_key, index_name, openai_key]):
        raise ValueError("Missing Cloud API keys. Please configure your .env file or set USE_CLOUD_SETUP=false.")
    embeddings = OpenAIEmbeddings(model="text-embedding-3-small", openai_api_key=openai_key)
    return PineconeVectorStore(index_name=index_name, embedding=embeddings, pinecone_api_key=api_key)


def keyword_store_path() -> str:
    # One index per mode, so that a search in one mode never returns the other mode's documents.
    return os.path.join(DB_DIR, "bm25_docs_cloud.pkl" if use_cloud() else "bm25_docs.pkl")


def load_keyword_chunks() -> list:
    try:
        with open(keyword_store_path(), "rb") as f:
            return pickle.load(f)
    except FileNotFoundError:
        return []
    except Exception as e:
        print(f"Failed to load the keyword index: {e}")
        return []


def tokenize(text: str) -> list:
    """Words in lower case and without punctuation, so "Constitution?" matches "constitution"."""
    return re.findall(r"\w+", text.lower())


def replace_document(vector_store, source: str, chunks: list) -> None:
    """Store the chunks of one document in both indexes, in place of any earlier version of it."""
    same_source = {"source": source}
    if use_cloud():
        vector_store.delete(filter=same_source)
    else:
        vector_store.delete(where=same_source)
    for i in range(0, len(chunks), 100):
        vector_store.add_documents(chunks[i:i + 100])

    kept = [doc for doc in load_keyword_chunks() if doc.metadata.get("source") != source]
    os.makedirs(DB_DIR, exist_ok=True)
    path = keyword_store_path()
    with open(path + ".tmp", "wb") as f:
        pickle.dump(kept + chunks, f)
    os.replace(path + ".tmp", path)
