# DocuMind AI


**🌐 [Try the Live Demo →](https://mantavyamaan.github.io/DocuMind-AI/static_demo)**

## Overview

This project demonstrates how a general-purpose, open-source Large Language Model (LLM) can be optimized for a specific use case—a **DocuMind AI** for your private documents. 

Instead of relying on computationally expensive fine-tuning, this project utilizes **Retrieval-Augmented Generation (RAG)** to ground the LLM in your uploaded documents. This approach significantly improves factual accuracy, reduces hallucinations, allows for explicit source citations, and keeps data private by running the model locally (in Local Mode).

## Features
* **Multi-Modal Document Parsing:** Seamlessly ingest and parse complex file formats including **PDFs (`.pdf`)**, **Word Documents (`.docx`)**, **PowerPoint (`.pptx`)**, and plain text (`.txt`).
* **Automated UI Ingestion:** Upload documents in the web UI. The backend parses them, cuts Word, PowerPoint and PDF files at their headings, and indexes them right away, without terminal commands. Uploading a new version of a file replaces the old one.
* **Hybrid Search + Reranking:** Every question is searched by meaning (vectors) and by exact words (BM25), 15 chunks each. A cross-encoder then reads all of them and keeps the best 4.
* **Dual-Mode Architecture:** Run the entire system locally on your laptop, or flip a switch to keep files and vectors in the cloud (Amazon S3 + Pinecone + OpenAI Embeddings). In both modes the answers are written by the local Qwen model.
* **Local Open-Source AI:** Uses `Qwen2.5:7b` via Ollama for fast, secure, and private on-device text generation.
* **Real-time UI Streaming:** Answers are streamed word-by-word into the UI (just like ChatGPT).
* **Strict Guardrails & Graceful Pivoting:** The prompt tells the model to turn down off-topic questions, to answer only from your documents, and to offer related information if the exact answer is missing. If nothing has been indexed yet, the model isn't asked at all.
* **Source Citation:** The UI lists the documents that each answer was based on, the most relevant first, and the model is told to name them.
* **Chat Logging:** All questions, generated answers, and source citations are logged to an SQLite database (`chat_history.db`) for auditing.
* **Automated Evaluation Matrix:** Includes a benchmarking script that asks the base model and the RAG model the same 13 questions and grades both by the same rules: Factual Accuracy, Hallucination Rate and Source Grounding. The Streamlit page (`app.py`) shows the results of the last run.

## Tech Stack
* **Language:** Python 3.10+
* **LLM Engine:** Ollama (`qwen2.5:7b`)
* **Orchestration:** LangChain
* **Document Parsing:** `unstructured`
* **Search:** `rank_bm25`, `BAAI/bge-reranker-base`
* **Backend:** FastAPI
* **Frontend:** Custom HTML/CSS/Vanilla JS and WebGL2 for the 3D scene, without libraries
* **Local Mode Stack:** ChromaDB, `nomic-embed-text`
* **Enterprise Cloud Stack:** Amazon S3, Pinecone, OpenAI (`text-embedding-3-small`)

---

## 🚀 Setup & Installation Guide

Follow these steps to get the project running on your local machine.

### 1. Prerequisites
Before you begin, you must have [Ollama](https://ollama.com/) installed on your machine.
Once Ollama is installed, open your terminal and pull the required models:
```bash
ollama pull qwen2.5:7b
ollama pull nomic-embed-text
```

### 2. Clone the Repository
```bash
git clone https://github.com/mantavyamaan/DocuMind-AI.git
cd DocuMind-AI
```

### 3. Create a Virtual Environment
It is highly recommended to use a virtual environment to manage dependencies.
```bash
# On Windows
python -m venv venv
venv\Scripts\activate

# On macOS/Linux
python3 -m venv venv
source venv/bin/activate
```

### 4. Install Dependencies
Install the required Python packages using the provided requirements file:
```bash
pip install -r requirements.txt
```

---

## ⚙️ Architecture Selection (Local vs. Cloud)
This project supports two modes. You configure them via a `.env` file.
Copy the `.env.example` file to a new file named `.env`:

### Option A: Local Mode (Default)
Runs 100% locally on your laptop using ChromaDB and Ollama.
* Leave `USE_CLOUD_SETUP=false` in your `.env` file.
* Upload documents directly via the Web UI.

### Option B: Enterprise Cloud Mode (For Larger Collections)
Keeps the files in Amazon S3, embeds with OpenAI, and stores the vectors in Pinecone. The keyword (BM25) index stays in one file on the server and is loaded into memory, so that index sets the limit on how much text one server can search.
* Set `USE_CLOUD_SETUP=true` in your `.env` file.
* Fill in your AWS, Pinecone, and OpenAI API keys in the `.env` file.
* The Pinecone index needs 1,536 dimensions, the size of an OpenAI `text-embedding-3-small` vector.
* Upload documents directly via the Web UI (which will automatically pipe them into S3), or run `python ingest.py` to index everything that is already in the bucket.

---

## 🏃‍♂️ Running the Application

### 1. Launch the Web Server
Start the FastAPI server to interact with DocuMind AI:
```bash
uvicorn main:app
```
*This will open a local web server (usually at `http://localhost:8000`). Navigate to this URL in your browser.*

There is also a simpler Streamlit page, which shows the evaluation results too: `streamlit run app.py`.

### 2. Ingest the Data (Fully Automated)
Simply open the Web UI, open the **Documents** tab, and drag-and-drop a `.pdf`, `.docx`, `.pptx`, or `.txt` file. The backend processes and indexes your file right away.

To index every file in the `data/` folder at once, including the sample documents, run `python ingest.py`. Do this once after an update of the project too, so that all documents are indexed the same way.

### 3. View Logs
All chats are securely logged in the local `chat_history.db` file.

---

## 📊 Running Evaluations (Optional)
To benchmark the accuracy of the Base Model versus the RAG Model against a predefined set of questions, index the sample documents and run the evaluation script:
```bash
python ingest.py
python evaluate.py
```
*This will output the accuracy percentages directly in the terminal and save detailed results to `eval/results.json`. The answers are graded by looking for key facts and for ways of saying "not found", so read through the details before you quote a number.*

## 🧪 Running the Tests
```bash
pytest
```
*The tests use small stand-ins for the AI models, so they need no Ollama and no internet.*
