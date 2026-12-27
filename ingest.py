import os
import tempfile

# Unstructured reports usage to its makers unless it is told not to. Documents stay private here.
os.environ.setdefault("DO_NOT_TRACK", "true")

from langchain_community.document_loaders import (
    UnstructuredPDFLoader,
    UnstructuredPowerPointLoader,
    UnstructuredWordDocumentLoader,
)
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from store import get_vector_store, replace_document, use_cloud

DATA_DIR = "data"
CHUNK_SIZE = 800
CHUNK_OVERLAP = 150
SUPPORTED = (".txt", ".pdf", ".docx", ".pptx")


def read_text(filepath):
    """Reads a text file. Files saved by older Windows programs are not UTF-8."""
    with open(filepath, "rb") as f:
        data = f.read()
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


def load_document(filepath):
    """Reads a file into parts. Returns None if the file can't be read, and [] if it holds no text."""
    ext = os.path.splitext(filepath)[1].lower()
    # "elements" keeps the parts that by_title makes, one per section. In the default mode the
    # loader joins them into one long text again.
    sections = {"mode": "elements", "chunking_strategy": "by_title",
                "max_characters": CHUNK_SIZE, "combine_text_under_n_chars": 200}
    try:
        if ext == ".pdf":
            docs = UnstructuredPDFLoader(filepath, strategy="fast", **sections).load()
        elif ext == ".pptx":
            docs = UnstructuredPowerPointLoader(filepath, **sections).load()
        elif ext == ".docx":
            docs = UnstructuredWordDocumentLoader(filepath, **sections).load()
        elif ext == ".txt":
            docs = [Document(page_content=read_text(filepath))]
        else:
            print(f"Unsupported file extension {ext} for {filepath}")
            return None
    except Exception as e:
        print(f"Error loading {filepath}: {e}")
        return None
    return [doc for doc in docs if doc.page_content.strip()]


def make_chunks(docs, source):
    """Cuts parts that are still too long, and keeps only the details that search and citations need."""
    splitter = RecursiveCharacterTextSplitter(chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP)
    for doc in docs:
        page = doc.metadata.get("page_number")
        doc.metadata = {"source": source, **({"page": page} if page else {})}
    return splitter.split_documents(docs)


def ingest_file(filepath, source, vector_store=None):
    """Indexes one file, in place of any earlier version of it. Returns True, False (unreadable) or "NO_TEXT"."""
    docs = load_document(filepath)
    if docs is None:
        return False
    chunks = make_chunks(docs, source)
    if not chunks:
        return "NO_TEXT"
    replace_document(vector_store or get_vector_store(), source, chunks)
    print(f"  -> Indexed {len(chunks)} chunks of {source}")
    return True


def s3_client():
    import boto3
    return boto3.client(
        "s3",
        aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID"),
        aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY"),
        region_name=os.getenv("AWS_REGION"),
    )


def create_local_vector_database():
    print("Running in LOCAL MODE...")
    if not os.path.exists(DATA_DIR):
        os.makedirs(DATA_DIR)
        print(f"Created {DATA_DIR}/ directory. Please place your large files there.")
        return

    files = sorted(f for f in os.listdir(DATA_DIR) if f.lower().endswith(SUPPORTED))
    if not files:
        print(f"No supported documents found in {DATA_DIR}/ directory.")
        return

    vector_store = get_vector_store()
    done = 0
    for filename in files:
        print(f"Processing {filename} locally...")
        done += ingest_file(os.path.join(DATA_DIR, filename), filename, vector_store) is True
    print(f"\nLocal Vector database ingestion completed! {done} of {len(files)} files indexed.")


def create_cloud_vector_database():
    print("Running in ENTERPRISE CLOUD MODE...")
    needed = ["AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "S3_BUCKET_NAME",
              "PINECONE_API_KEY", "PINECONE_INDEX_NAME", "OPENAI_API_KEY"]
    missing = [name for name in needed if not os.getenv(name)]
    if missing:
        print(f"Error: Missing required cloud settings: {', '.join(missing)}. Please configure your .env file.")
        return

    print("Connecting to Pinecone and Amazon S3...")
    bucket = os.getenv("S3_BUCKET_NAME")
    client = s3_client()
    try:
        # S3 lists at most 1,000 files at a time, so go through every page.
        pages = client.get_paginator("list_objects_v2").paginate(Bucket=bucket)
        files = [item["Key"] for page in pages for item in page.get("Contents", [])
                 if item["Key"].lower().endswith(SUPPORTED)]
    except Exception as e:
        print(f"Error accessing S3 bucket: {e}")
        return
    if not files:
        print(f"No supported documents found in S3 Bucket: {bucket}")
        return

    vector_store = get_vector_store()
    done = 0
    for filename in files:
        print(f"Streaming {filename} from Amazon S3...")
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "document" + os.path.splitext(filename)[1].lower())
            client.download_file(bucket, filename, path)
            done += ingest_file(path, filename, vector_store) is True
    print(f"\nCloud Vector database ingestion completed! {done} of {len(files)} files indexed.")


if __name__ == "__main__":
    if use_cloud():
        create_cloud_vector_database()
    else:
        create_local_vector_database()
