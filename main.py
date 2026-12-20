import json
import os
import tempfile
import uuid

from dotenv import load_dotenv
from fastembed import TextEmbedding
from json_repair import repair_json
from langchain_chroma import Chroma
from langchain_community.document_loaders import PyPDFLoader
from langchain_core.embeddings import Embeddings
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_openrouter import ChatOpenRouter
from langchain_text_splitters import RecursiveCharacterTextSplitter

load_dotenv()


# FastEmbed runs the MiniLM model without PyTorch, so it fits on free hosting.
# LangChain wants an object with these two methods, so wrap the model in a small class.
class MiniLM(Embeddings):
    def __init__(self):
        self.model = TextEmbedding("sentence-transformers/all-MiniLM-L6-v2")

    def embed_documents(self, texts):
        return [vector.tolist() for vector in self.model.embed(texts)]

    def embed_query(self, text):
        return self.embed_documents([text])[0]


embedding_model = MiniLM()
llm = ChatOpenRouter(model="openrouter/free")

# every uploaded PDF gets its own vector store, so old PDFs never show up in new answers
stores = {}
MAX_DOCS = int(os.getenv("MAX_DOCS", "5"))  # keep only the latest few, to save memory

prompt = ChatPromptTemplate.from_messages([
    ("system", "You are a helpful AI assistant. Use only the provided context to answer the question. "
               "The context is labelled with page numbers. "
               "If the answer is not present in the context, say: \"I couldn't find the answer in the document.\""),
    MessagesPlaceholder(variable_name="history"),
    ("human", "Context:\n{context}\n\nQuestion: {question}"),
])


def get_store(doc_id):
    if doc_id not in stores:
        raise ValueError("Document expired. Please upload it again.")
    return stores[doc_id]


def index_pdf(data, filename):
    # PyPDFLoader needs a file path, so save the upload to a temp file first
    temp = tempfile.NamedTemporaryFile(suffix=".pdf", delete=False)
    temp.write(data)
    temp.close()
    try:
        pages = PyPDFLoader(temp.name).load()
    except Exception:
        raise ValueError("Could not read this PDF.")
    finally:
        os.remove(temp.name)

    splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)
    chunks = splitter.split_documents(pages)
    chunks = [c for c in chunks if c.page_content.strip()]
    if len(chunks) == 0:
        raise ValueError("No readable text found (is the PDF a scan?).")

    for c in chunks:
        c.metadata["source"] = filename

    doc_id = uuid.uuid4().hex
    stores[doc_id] = Chroma.from_documents(chunks, embedding_model, collection_name=doc_id)

    while len(stores) > MAX_DOCS:
        oldest = list(stores)[0]
        stores.pop(oldest).delete_collection()

    return {"doc_id": doc_id, "chunks": len(chunks)}


def answer(doc_id, question, history):
    retriever = get_store(doc_id).as_retriever(
        search_type="mmr",  # mmr = relevant chunks that are also different from each other
        search_kwargs={"k": 3, "fetch_k": 10, "lambda_mult": 0.5},
    )
    docs = retriever.invoke(question)

    context = ""
    sources = []
    for d in docs:
        page = d.metadata["page"] + 1  # PyPDFLoader pages start from 0
        context += f"[Page {page}]\n{d.page_content}\n\n"
        sources.append({"file": d.metadata["source"], "page": page, "text": d.page_content[:300]})

    chat_history = []
    for m in history[-8:]:  # only the last 8 messages go to the model
        chat_history.append((m["role"], m["content"]))

    final_prompt = prompt.invoke({"context": context, "question": question, "history": chat_history})
    response = llm.invoke(final_prompt)
    return {"answer": response.content, "sources": sources}


def make_quiz(doc_id, topic="", n=5):
    topic = topic.strip()
    if topic == "":
        topic = "key concepts"

    docs = get_store(doc_id).similarity_search(topic, k=8)
    context = "\n\n".join([d.page_content for d in docs])

    quiz_prompt = f"""Create exactly {n} multiple-choice questions about "{topic}".
Use ONLY this context:

{context}

Return only JSON in this format. "answer" is one letter from A to D.
{{"questions": [{{"question": "...", "options": {{"A": "...", "B": "...", "C": "...", "D": "..."}}, "answer": "B", "explanation": "..."}}]}}"""

    # the free model sometimes returns broken JSON, so repair it and try up to 3 times
    for attempt in range(3):
        try:
            reply = llm.invoke(quiz_prompt)
            questions = json.loads(repair_json(reply.content))["questions"]
            good = [q for q in questions if q["answer"] in q["options"]]
            if good:
                return {"questions": good}
        except Exception as e:
            print("Quiz attempt failed:", e)

    raise ValueError("The model returned an invalid quiz. Please try again.")


def terminal_chat():
    path = input("PDF path: ")
    with open(path, "rb") as f:
        doc_id = index_pdf(f.read(), os.path.basename(path))["doc_id"]

    print("Rag system created!")
    print("press 0 to exit")
    history = []
    while True:
        question = input("You: ")
        if question == "0":
            break
        result = answer(doc_id, question, history)
        print(f"\n AI: {result['answer']}\n")
        history.append({"role": "user", "content": question})
        history.append({"role": "assistant", "content": result["answer"]})


if __name__ == "__main__":
    terminal_chat()