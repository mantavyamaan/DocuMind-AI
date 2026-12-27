import os
import streamlit as st
import db
import json
from rag import stream_base_model, stream_rag_model
from ingest import ingest_file, s3_client

st.set_page_config(
    page_title="DocuMind AI",
    page_icon="⚖️",
    layout="wide"
)

# Detect Mode
use_cloud = os.getenv("USE_CLOUD_SETUP", "false").lower() == "true"

st.title("DocuMind AI")
st.subheader("DocuMind AI (Qwen + RAG)")

if use_cloud:
    st.success("☁️ **Running in Enterprise Cloud Mode** (Amazon S3 + Pinecone + OpenAI)")
else:
    st.info("💻 **Running in Local Mode** (Local Folder + ChromaDB + Ollama)")

st.write(
    """
This project compares a base open-source LLM with a RAG-optimized version.
The optimized version retrieves relevant documents from your private knowledge base before answering.
"""
)

def show_result(name, result):
    if result == "NO_TEXT":
        st.warning(f"⚠️ `{name}` has no text in it. If it is a scan, it needs OCR first.")
    elif result:
        st.success(f"✅ Automated Ingestion Complete for `{name}`!")
    else:
        st.error(f"`{name}` could not be read.")


# --- Sidebar: Document Management ---
with st.sidebar:
    st.header("📄 Document Management")
    st.write("Upload your documents here. The AI will automatically ingest them.")
    
    if "processed_files" not in st.session_state:
        st.session_state.processed_files = set()

    if use_cloud:
        st.info("💡 **Enterprise Cloud Setup**\nDocuments are now securely managed via Amazon S3. Configure your `.env` file.")
        
        uploaded_file = st.file_uploader("Upload Document", type=["txt", "pdf", "docx", "pptx"])
        if uploaded_file is not None and uploaded_file.file_id not in st.session_state.processed_files:
            import tempfile
            st.session_state.processed_files.add(uploaded_file.file_id)
            st.info("Uploading and indexing to Cloud...")
            try:
                with tempfile.TemporaryDirectory() as folder:
                    filepath = os.path.join(folder, "document" + os.path.splitext(uploaded_file.name)[1].lower())
                    with open(filepath, "wb") as f:
                        f.write(uploaded_file.getbuffer())
                    s3_client().upload_file(filepath, os.getenv("S3_BUCKET_NAME"), uploaded_file.name)
                    with st.spinner(f"Ingesting {uploaded_file.name} to Pinecone..."):
                        show_result(uploaded_file.name, ingest_file(filepath, uploaded_file.name))
            except Exception as e:
                st.error(f"Cloud ingestion failed: {e}")

        st.markdown("---")
        st.subheader("📚 Currently Stored Documents")
        st.write("Fetching documents directly from Amazon S3 is disabled in the UI for performance. Please check your S3 bucket directly.")
    else:
        
        uploaded_file = st.file_uploader("Upload Document", type=["txt", "pdf", "docx", "pptx"])
        if uploaded_file is not None and uploaded_file.file_id not in st.session_state.processed_files:
            st.session_state.processed_files.add(uploaded_file.file_id)
            os.makedirs("data", exist_ok=True)
            filepath = os.path.join("data", os.path.basename(uploaded_file.name))
            with open(filepath, "wb") as f:
                f.write(uploaded_file.getbuffer())
            with st.spinner(f"Ingesting {uploaded_file.name} into local knowledge base..."):
                try:
                    show_result(uploaded_file.name, ingest_file(filepath, uploaded_file.name))
                except Exception as e:
                    st.error(f"Ingestion failed: {e}")

        st.markdown("---")
        st.subheader("📚 Currently Stored Documents")
        if os.path.exists("data"):
            files = [f for f in os.listdir("data") if f.lower().endswith(('.txt', '.pdf', '.docx', '.pptx'))]
            if files:
                for f in files:
                    st.write(f"- {f}")
            else:
                st.write("No documents in data/ yet.")
        else:
            st.write("Directory data/ does not exist.")

    st.markdown("---")
    st.subheader("📜 Chat Logs")
    
    history = db.get_all_history()
    if history:
        with st.expander("View Past Conversations"):
            for entry in history:
                st.markdown(f"**Q: {entry['question']}**")
                st.markdown(f"*A: {entry['rag_answer']}*")
                st.caption(f"Sources: {entry['sources']} | {entry['timestamp']}")
                st.divider()
    else:
        st.write("No history yet.")

    st.markdown("---")
    st.subheader("📊 Evaluation Matrix")
    try:
        with open("eval/results.json", "r", encoding="utf-8") as f:
            eval_data = json.load(f)
        
        matrix = eval_data.get("matrix", {})
        if matrix:
            import pandas as pd
            df = pd.DataFrame({
                "Metric": ["Accuracy", "Hallucinations", "Sourced"],
                "Base": [
                    matrix.get("Factual_Accuracy", {}).get("Base", "0%"),
                    matrix.get("Hallucination_Rate", {}).get("Base", "0%"),
                    matrix.get("Source_Grounding", {}).get("Base", "0%")
                ],
                "RAG": [
                    matrix.get("Factual_Accuracy", {}).get("RAG", "0%"),
                    matrix.get("Hallucination_Rate", {}).get("RAG", "0%"),
                    matrix.get("Source_Grounding", {}).get("RAG", "0%")
                ]
            })
            st.table(df.set_index("Metric"))
        else:
            st.caption("No matrix data found.")
    except Exception:
        st.caption("Run evaluate.py to generate matrix.")

# --- Main App ---
with st.form("chat_form"):
    question = st.text_input(
        "Ask a question about your documents:",
        placeholder="Example: What are the key capabilities outlined in the project overview?"
    )
    submitted = st.form_submit_button("Ask")

if submitted and question:
    col1, col2 = st.columns(2)

    with col1:
        st.markdown("### RAG-Optimized LLM")
        spinner_text = "Retrieving context from Pinecone..." if use_cloud else "Retrieving context from Local ChromaDB..."
        with st.spinner(spinner_text):
            try:
                rag_result = stream_rag_model(question)
                rag_answer = st.write_stream(rag_result["answer_stream"])

                st.markdown("### Sources")
                for source in rag_result["sources"]:
                    st.write(f"- {source}")
            except ValueError as e:
                st.error(f"Configuration Error: {e}")
                st.stop()
            except Exception as e:
                st.error(f"An error occurred: {e}")
                st.stop()

    with col2:
        st.markdown("### Base Open-source LLM")
        base_answer = st.write_stream(stream_base_model(question))

    with st.expander("Retrieved Context"):
        st.text(rag_result["retrieved_context"])
        
    db.save_interaction(
        question=question,
        base_answer=base_answer,
        rag_answer=rag_answer,
        sources=rag_result["sources"],
        context=rag_result["retrieved_context"]
    )
