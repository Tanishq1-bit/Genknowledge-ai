from typing import List, Literal

from fastapi import FastAPI, File, HTTPException, UploadFile
from pydantic import BaseModel, Field

import main

app = FastAPI(title="GenKnowledge AI API")


class Message(BaseModel):
    role: Literal["user", "assistant"]  # only these two, so nobody can inject a "system" message
    content: str


class ChatRequest(BaseModel):
    doc_id: str
    question: str = Field(min_length=1, max_length=2000)
    history: List[Message] = []


class QuizRequest(BaseModel):
    doc_id: str
    topic: str = ""
    n: int = Field(default=5, ge=3, le=10)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/upload")
def upload(file: UploadFile = File(...)):
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(400, "Only PDF files are supported.")
    try:
        return main.index_pdf(file.file.read(), file.filename)
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.post("/chat")
def chat(req: ChatRequest):
    history = [m.model_dump() for m in req.history]
    try:
        return main.answer(req.doc_id, req.question, history)
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.post("/quiz")
def quiz(req: QuizRequest):
    try:
        return main.make_quiz(req.doc_id, req.topic, req.n)
    except ValueError as e:
        raise HTTPException(400, str(e))