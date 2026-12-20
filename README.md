# 🎓 GenKnowledge AI

A study assistant built on **Retrieval-Augmented Generation (RAG)**. Upload a PDF, ask questions and get answers
with the **file name and page number** they came from, or generate a **multiple-choice quiz** from the same document.

**Live demo:** https://genknowledge-ai-dqjfz7zqlcv6byrvxwxnle.streamlit.app/

## Features
- **Chat with a PDF.** Answers use only the document and say so when the answer isn't there.
- **Page-numbered sources** for every answer, so you can check them.
- **Quiz generator.** Multiple-choice questions with scoring and explanations.
- **Isolated documents.** Each upload gets its own vector index, so a new PDF never shows old results.
- **Two ways to use it. A Streamlit web app, and a FastAPI REST API for the same logic. Docker support included.
## How it works
```
PDF → split into chunks (1000 chars, 200 overlap) → embeddings → Chroma index (one per upload)
Question → MMR retrieval (k=3 of 10 candidates) → prompt with page-labelled context → LLM → answer + sources
```

| File | Job |
|---|---|
| `main.py` | The RAG logic: index a PDF, answer with sources, generate quizzes. Also a terminal chat: `python main.py` |
| `app.py` | Streamlit web app (chat and quiz). Uses `main.py` directly |
| `api.py` | FastAPI REST endpoints for the same logic: `/upload`, `/chat`, `/quiz`, `/health` |

**Stack:** Python, LangChain, ChromaDB, FastEmbed (ONNX, `all-MiniLM-L6-v2`), OpenRouter LLM, FastAPI, Streamlit, Docker.

## Run locally
```bash
python -m venv .venv
.venv\Scripts\activate            # Windows  (macOS/Linux: source .venv/bin/activate)
python -m pip install -r requirements.txt
copy .env.example .env            # then put your OPENROUTER_API_KEY in .env
python -m streamlit run app.py
```

To use the REST API instead (interactive docs at http://127.0.0.1:8000/docs):
```bash
python -m uvicorn api:app --reload
```

To chat with a PDF in the terminal: `python main.py`

## Docker
```bash
docker compose up --build
```
Streamlit app at http://localhost:8501 and API docs at http://localhost:8000/docs. The API key is read from `.env` at runtime
and is never baked into the image.

## Deploy on Streamlit Community Cloud
1. Push this repo to GitHub (never commit `.env`).
2. On share.streamlit.io, create an app with main file `app.py`.
3. Under **Advanced settings → Secrets** add `OPENROUTER_API_KEY = "..."`. 

## Design decisions
- **Per-upload index.** A shared index mixed old and new PDFs, so each upload now gets its own collection.
- **MMR retrieval** returns varied chunks rather than near-duplicates.
- **FastEmbed instead of PyTorch** keeps the app small enough for free hosting.
- **Context-only prompt** reduces hallucination. The model must say when it can't find the answer.
- **Validated quiz output.** Free models often return broken JSON, so it is repaired, checked and retried.

## Limitations
- Scanned (image-only) PDFs are not supported, only PDFs with a text layer.
- Indexes live in memory and are cleared when the app restarts.
- The free OpenRouter model can be slow at busy times.
