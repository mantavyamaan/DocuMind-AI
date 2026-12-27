import os
from functools import lru_cache

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import PromptTemplate
from langchain_ollama import OllamaLLM

# Hybrid and Reranking imports
from langchain_community.cross_encoders import HuggingFaceCrossEncoder
from langchain_community.retrievers import BM25Retriever
from langchain_classic.retrievers import ContextualCompressionRetriever, EnsembleRetriever
from langchain_classic.retrievers.document_compressors.cross_encoder_rerank import CrossEncoderReranker

from store import get_vector_store, keyword_store_path, load_keyword_chunks, tokenize

CANDIDATES = 15  # chunks that each search brings back
KEEP = 4         # chunks that the reranker keeps for the answer

llm = OllamaLLM(
    model="qwen2.5:7b",
    temperature=0.1
)

NOT_FOUND = "I could not find this information in the provided documents."

RAG_PROMPT = PromptTemplate(
    input_variables=["context", "question"],
    template="""
You are an expert DocuMind AI Assistant.

Answer the user's question using only the provided context.

Rules:
1. If the exact answer is present in the context, answer clearly.
2. If the exact answer is not present, state clearly that you cannot find the exact information. However, if the context contains closely related topics, you MUST summarize this related information to be helpful.
3. If neither the exact answer nor related information is in the context, say: "I could not find this information in the provided documents."
4. GUARDRAIL: If the user asks a question that is completely unrelated to the provided documents, politely inform them that you are a specialized DocuMind AI Assistant and cannot answer off-topic questions.
5. Do not use outside knowledge. Do not guess.
6. Mention the source document names used.
7. Keep the answer concise and user-friendly.

Context:
{context}

Question:
{question}

Answer:
"""
)

def ask_base_model(question: str) -> str:
    prompt = f"""
You are a helpful assistant.

Answer the following question:

Question:
{question}
"""
    return llm.invoke(prompt)

def stream_base_model(question: str):
    """Returns a generator that yields the base model's answer in chunks."""
    prompt = f"""
You are a helpful assistant.

Answer the following question:

Question:
{question}
"""
    return llm.stream(prompt)


def get_base_vector_retriever():
    """Returns just the vector store retriever."""
    return get_vector_store().as_retriever(search_kwargs={"k": CANDIDATES})


@lru_cache(maxsize=1)
def _keyword_index(path, version):
    docs = load_keyword_chunks()
    # The same word splitting is used for the chunks and for the question.
    return BM25Retriever.from_documents(docs, preprocess_func=tokenize, k=CANDIDATES) if docs else None


def get_bm25_retriever():
    """Returns the BM25 keyword retriever, or None if nothing is indexed. Rebuilt only when the index changes."""
    path = keyword_store_path()
    if not os.path.exists(path):
        return None
    info = os.stat(path)
    return _keyword_index(path, (info.st_mtime_ns, info.st_size))


@lru_cache(maxsize=1)
def get_reranker():
    """A fast and accurate local BAAI model. Loaded once, because loading it takes seconds."""
    return CrossEncoderReranker(model=HuggingFaceCrossEncoder(model_name="BAAI/bge-reranker-base"), top_n=KEEP)


def get_advanced_retriever():
    """Builds the hybrid search + reranking pipeline."""
    base_retriever = get_base_vector_retriever()
    bm25_retriever = get_bm25_retriever()

    # 1. Hybrid Search (Ensemble): each list gives a chunk points for its rank, 60% semantic and 40% keyword
    if bm25_retriever:
        base_retriever = EnsembleRetriever(retrievers=[base_retriever, bm25_retriever], weights=[0.6, 0.4])

    # 2. Reranker (Cross Encoder) keeps the most relevant chunks
    return ContextualCompressionRetriever(base_compressor=get_reranker(), base_retriever=base_retriever)


def retrieve(question: str) -> tuple:
    """Returns the context for the prompt and its source documents, the most relevant first."""
    docs = get_advanced_retriever().invoke(question)
    names = [doc.metadata.get("source", "Unknown") for doc in docs]
    context = "\n\n".join(f"Document Source: {name}\nContent: {doc.page_content}" for name, doc in zip(names, docs))
    return context, list(dict.fromkeys(names))


def stream_rag_model(question: str) -> dict:
    """Returns a dictionary containing a generator for the streaming answer, plus sources and context."""
    context, sources = retrieve(question)
    if not context:
        return {"answer_stream": iter([NOT_FOUND]), "sources": [], "retrieved_context": ""}
    chain = RAG_PROMPT | llm | StrOutputParser()
    return {
        "answer_stream": chain.stream({"context": context, "question": question}),
        "sources": sources,
        "retrieved_context": context
    }


def ask_rag_model(question: str) -> dict:
    result = stream_rag_model(question)
    return {
        "answer": "".join(result["answer_stream"]),
        "sources": result["sources"],
        "retrieved_context": result["retrieved_context"]
    }


if __name__ == "__main__":
    question = "What are the key capabilities outlined in the project overview?"

    print("Base Model Answer:")
    for chunk in stream_base_model(question):
        print(chunk, end="", flush=True)
    print("\n")

    print("RAG Optimized Answer (Hybrid + Reranked):")
    try:
        result = stream_rag_model(question)
        for chunk in result["answer_stream"]:
            print(chunk, end="", flush=True)
        print("\nSources:", result["sources"])
    except Exception as e:
        print(f"Error: {e}")
