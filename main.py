import json
import os
import tempfile

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

import db
from ingest import DATA_DIR, SUPPORTED, ingest_file, s3_client
from rag import stream_base_model, stream_rag_model
from store import use_cloud

app = FastAPI(title="DocuMind AI API")

# Setup CORS for frontend to communicate if separated, though we will serve from static
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# The endpoints below are plain functions, not async: reading files and waiting for the model
# would otherwise stop the server from answering anyone else.


@app.get("/status")
def status():
    return {"mode": "cloud" if use_cloud() else "local"}


# Endpoint to handle document uploads
@app.post("/upload")
def upload_file(file: UploadFile = File(...)):
    # Only the name counts. A path in it could write outside the data folder.
    filename = os.path.basename((file.filename or "").replace("\\", "/"))
    if not filename.lower().endswith(SUPPORTED):
        raise HTTPException(status_code=415, detail=f"This file type is not supported. Use {', '.join(SUPPORTED)}.")
    content = file.file.read()

    try:
        if use_cloud():
            with tempfile.TemporaryDirectory() as folder:
                path = os.path.join(folder, "document" + os.path.splitext(filename)[1].lower())
                with open(path, "wb") as f:
                    f.write(content)
                s3_client().upload_file(path, os.getenv("S3_BUCKET_NAME"), filename)
                result = ingest_file(path, filename)
        else:
            os.makedirs(DATA_DIR, exist_ok=True)
            path = os.path.join(DATA_DIR, filename)
            with open(path, "wb") as f:
                f.write(content)
            result = ingest_file(path, filename)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) from e

    if result == "NO_TEXT":
        return {"status": "warning", "message": f"{filename} has no text in it. If it is a scan, it needs OCR first."}
    if not result:
        raise HTTPException(status_code=422, detail=f"{filename} could not be read. Is the file damaged?")
    return {"status": "success", "message": f"Successfully ingested {filename}"}


class ChatRequest(BaseModel):
    question: str


def _event(kind, **fields):
    return f"data: {json.dumps({'type': kind, **fields})}\n\n"


def _stream(chunks, first=None):
    if first:
        yield first
    try:
        for chunk in chunks:
            yield _event("chunk", data=chunk)
    except Exception as e:
        # The answer has already started, so the error has to travel in the stream.
        yield _event("error", data=str(e))
    yield _event("end")


# RAG Chat Stream
@app.post("/chat/rag")
def chat_rag(request: ChatRequest):
    try:
        rag_result = stream_rag_model(request.question)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) from e
    # Send the sources and context first so the UI can display them in an expander
    sources = _event("sources", data=rag_result["sources"], context=rag_result["retrieved_context"])
    return StreamingResponse(_stream(rag_result["answer_stream"], sources), media_type="text/event-stream")


# Base Chat Stream
@app.post("/chat/base")
def chat_base(request: ChatRequest):
    try:
        base_stream = stream_base_model(request.question)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) from e
    return StreamingResponse(_stream(base_stream), media_type="text/event-stream")


@app.get("/history")
def get_history():
    history = db.get_all_history()
    return {"history": history}

class SaveHistoryRequest(BaseModel):
    question: str
    base_answer: str
    rag_answer: str
    sources: list
    context: str = ""

@app.post("/history/save")
def save_history(request: SaveHistoryRequest):
    try:
        db.save_interaction(request.question, request.base_answer, request.rag_answer, request.sources, request.context)
        return {"status": "success"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# Serve the static frontend
if not os.path.exists("static"):
    os.makedirs("static")
app.mount("/", StaticFiles(directory="static", html=True), name="static")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
