import json
import sqlite3

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client(workspace):
    import db
    import main
    db.init_db()
    return TestClient(main.app)


def events(response):
    return [json.loads(line[6:]) for line in response.text.split("\n\n") if line]


def test_status_names_the_mode(client, monkeypatch):
    assert client.get("/status").json() == {"mode": "local"}
    monkeypatch.setenv("USE_CLOUD_SETUP", "true")
    assert client.get("/status").json() == {"mode": "cloud"}


def test_an_upload_can_not_leave_the_data_folder(client, workspace):
    response = client.post("/upload", files={"file": ("../../escape.txt", b"Some text.")})
    assert response.status_code == 200
    assert (workspace / "data" / "escape.txt").exists()
    assert not (workspace.parent / "escape.txt").exists()


def test_uploads_that_can_not_be_used_say_why(client, workspace):
    unsupported = client.post("/upload", files={"file": ("a.exe", b"x")})
    assert unsupported.status_code == 415 and not (workspace / "data" / "a.exe").exists()
    broken = client.post("/upload", files={"file": ("a.docx", b"x")})
    assert broken.status_code == 422 and broken.json()["detail"].startswith("a.docx could not be read")
    assert client.post("/upload", files={"file": ("a.txt", b" ")}).json()["status"] == "warning"


def test_an_answer_streams_with_its_sources(client, monkeypatch):
    import rag
    from langchain_core.language_models.fake import FakeListLLM
    client.post("/upload", files={"file": ("leave.txt", b"Casual leaves per year: 12.")})
    monkeypatch.setattr(rag, "llm", FakeListLLM(responses=["Twelve."]))
    got = events(client.post("/chat/rag", json={"question": "How many casual leaves?"}))
    assert got[0]["type"] == "sources" and got[0]["data"] == ["leave.txt"]
    assert "".join(e["data"] for e in got if e["type"] == "chunk") == "Twelve."
    assert got[-1] == {"type": "end"}


def test_an_error_in_the_middle_of_an_answer_is_reported(client, monkeypatch):
    import main

    def broken(_):
        yield "Half an ans"
        raise ConnectionError("Ollama is not running")

    monkeypatch.setattr(main, "stream_base_model", broken)
    assert [e["type"] for e in events(client.post("/chat/base", json={"question": "Hi"}))] == ["chunk", "error", "end"]


def test_a_database_from_the_first_version_still_saves_chats(workspace):
    import db
    with sqlite3.connect(db.DB_FILE) as conn:
        conn.execute("CREATE TABLE history (id INTEGER PRIMARY KEY AUTOINCREMENT, timestamp TEXT NOT NULL, "
                     "question TEXT NOT NULL, base_answer TEXT NOT NULL, rag_answer TEXT NOT NULL, sources TEXT)")
    db.init_db()
    db.save_interaction("q", "b", "r", ["a.txt"], "ctx")
    assert db.get_all_history()[0]["context"] == "ctx"
