import pytest
from langchain_core.language_models.fake import FakeListLLM

import ingest
import rag
import store


def write(folder, name, text, encoding="utf-8"):
    path = folder / name
    path.write_bytes(text.encode(encoding))
    return str(path)


def stored(source):
    in_vectors = store.get_vector_store().get(where={"source": source})["documents"]
    in_keywords = [d.page_content for d in store.load_keyword_chunks() if d.metadata["source"] == source]
    return in_vectors, in_keywords


def test_a_new_version_of_a_document_replaces_the_old_one(workspace):
    ingest.ingest_file(write(workspace, "leave.txt", "Employees get 12 casual leaves."), "leave.txt")
    ingest.ingest_file(write(workspace, "travel.txt", "Fly economy class."), "travel.txt")
    ingest.ingest_file(write(workspace, "leave.txt", "Employees get 15 casual leaves."), "leave.txt")
    for texts in stored("leave.txt"):
        assert texts == ["Employees get 15 casual leaves."]
    for texts in stored("travel.txt"):
        assert texts == ["Fly economy class."]


def test_keyword_search_ignores_case_and_punctuation(workspace):
    ingest.ingest_file(write(workspace, "a.txt", "The Constitution, as amended."), "a.txt")
    ingest.ingest_file(write(workspace, "b.txt", "Lunch is at noon every day."), "b.txt")
    ingest.ingest_file(write(workspace, "c.txt", "Parking is behind the building."), "c.txt")
    assert rag.get_bm25_retriever().invoke("CONSTITUTION?")[0].metadata["source"] == "a.txt"


def test_each_section_of_a_word_file_is_its_own_chunk(workspace):
    docx = pytest.importorskip("docx")
    document = docx.Document()
    for title, line in (("Leave policy", "Employees get 12 casual leaves per year. "), ("Travel policy", "Fly economy class under six hours. ")):
        document.add_heading(title, 1)
        document.add_paragraph(line * 8)
    document.save(workspace / "policy.docx")
    assert ingest.ingest_file(str(workspace / "policy.docx"), "policy.docx") is True
    chunks = [d.page_content for d in store.load_keyword_chunks()]
    assert [c.split("\n")[0] for c in chunks] == ["Leave policy", "Travel policy"]


def test_files_without_text_and_unreadable_files_are_told_apart(workspace):
    assert ingest.ingest_file(write(workspace, "empty.txt", "  \n "), "empty.txt") == "NO_TEXT"
    assert ingest.ingest_file(write(workspace, "broken.docx", "not a word file"), "broken.docx") is False
    assert store.load_keyword_chunks() == []


def test_a_text_file_from_older_windows_programs_is_read(workspace):
    ingest.ingest_file(write(workspace, "old.txt", "The manager’s approval is needed.", "cp1252"), "old.txt")
    assert store.load_keyword_chunks()[0].page_content == "The manager’s approval is needed."


def test_the_answer_gets_the_best_chunk_first_and_names_each_source_once(workspace, monkeypatch):
    for i in range(6):
        ingest.ingest_file(write(workspace, f"other{i}.txt", f"Office number {i} opens at nine."), f"other{i}.txt")
    ingest.ingest_file(write(workspace, "leave.txt", "Casual leaves per year: 12."), "leave.txt")
    monkeypatch.setattr(rag, "llm", FakeListLLM(responses=["12, says leave.txt."]))
    result = rag.ask_rag_model("How many casual leaves per year?")
    assert result["answer"] == "12, says leave.txt."
    assert result["sources"][0] == "leave.txt"
    assert len(result["sources"]) == len(set(result["sources"])) == rag.KEEP
    assert result["retrieved_context"].startswith("Document Source: leave.txt\nContent: Casual leaves")


def test_with_no_documents_the_model_is_not_asked(monkeypatch):
    monkeypatch.setattr(rag, "llm", None)
    assert rag.ask_rag_model("What is the leave policy?") == {"answer": rag.NOT_FOUND, "sources": [], "retrieved_context": ""}


def test_each_mode_has_its_own_keyword_index(workspace, monkeypatch):
    ingest.ingest_file(write(workspace, "private.txt", "Local only."), "private.txt")
    monkeypatch.setenv("USE_CLOUD_SETUP", "true")
    assert store.load_keyword_chunks() == []


def test_embeddings_carry_the_prefix_the_model_needs(monkeypatch):
    from langchain_ollama import OllamaEmbeddings
    monkeypatch.undo()
    monkeypatch.setattr(OllamaEmbeddings, "embed_documents", lambda self, texts: texts)
    model = store.NomicEmbeddings(model="nomic-embed-text")
    assert model.embed_documents(["a"]) == ["search_document: a"]
    assert model.embed_query("a") == "search_query: a"


def test_every_page_of_a_large_bucket_is_indexed(monkeypatch):
    moto = pytest.importorskip("moto")
    monkeypatch.setenv("USE_CLOUD_SETUP", "true")
    for name in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "PINECONE_API_KEY", "PINECONE_INDEX_NAME", "OPENAI_API_KEY"):
        monkeypatch.setenv(name, "test")
    monkeypatch.setenv("AWS_REGION", "us-east-1")
    monkeypatch.setenv("S3_BUCKET_NAME", "docs")
    seen = []
    monkeypatch.setattr(ingest, "get_vector_store", lambda: "store")
    monkeypatch.setattr(ingest, "replace_document", lambda _, source, chunks: seen.append((source, chunks[0].page_content)))
    with moto.mock_aws():
        client = ingest.s3_client()
        client.create_bucket(Bucket="docs")
        for i in range(1005):
            client.put_object(Bucket="docs", Key=f"folder/{i}.txt", Body=f"file {i}".encode())
        ingest.create_cloud_vector_database()
    assert len(seen) == 1005 and ("folder/1004.txt", "file 1004") in seen
