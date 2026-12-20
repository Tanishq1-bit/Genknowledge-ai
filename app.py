import streamlit as st

import main

st.set_page_config(page_title="GenKnowledge AI", page_icon="🎓")
st.title("🎓 GenKnowledge AI")

# session_state remembers things between reruns (Streamlit reruns the script on every click)
if "doc" not in st.session_state:
    st.session_state.doc = None
    st.session_state.name = None
    st.session_state.messages = []
    st.session_state.quiz = []
    st.session_state.quiz_id = 0
    st.session_state.answers = None


def show_sources(sources):
    with st.expander("📚 Sources"):
        for s in sources:
            st.markdown(f"**{s['file']} · page {s['page']}**")
            st.caption(s["text"])


# ---------- sidebar ----------
mode = st.sidebar.radio("Mode", ["💬 Chat", "📝 Quiz"], horizontal=True)
pdf = st.sidebar.file_uploader("Upload a PDF", type="pdf")

if pdf and st.sidebar.button("Process document"):
    with st.spinner("Indexing your PDF..."):
        try:
            result = main.index_pdf(pdf.getvalue(), pdf.name)
            st.session_state.doc = result["doc_id"]
            st.session_state.name = pdf.name
            st.session_state.messages = []  # new PDF, so start a fresh chat and quiz
            st.session_state.quiz = []
            st.session_state.answers = None
        except Exception as e:
            st.sidebar.error(str(e))

if st.session_state.doc:
    st.sidebar.info(f"📄 {st.session_state.name}")
else:
    st.sidebar.info("Upload a PDF to start")

# ---------- chat ----------
if mode == "💬 Chat":
    for m in st.session_state.messages:
        with st.chat_message(m["role"]):
            st.markdown(m["content"])
            if "sources" in m:
                show_sources(m["sources"])

    question = st.chat_input("Ask about your document...")
    if question:
        if not st.session_state.doc:
            st.warning("Upload and process a PDF first.")
        else:
            st.chat_message("user").markdown(question)
            try:
                with st.spinner("Thinking..."):
                    result = main.answer(st.session_state.doc, question, st.session_state.messages)
                with st.chat_message("assistant"):
                    st.markdown(result["answer"])
                    show_sources(result["sources"])
                st.session_state.messages.append({"role": "user", "content": question})
                st.session_state.messages.append(
                    {"role": "assistant", "content": result["answer"], "sources": result["sources"]})
            except Exception as e:
                st.error(str(e))

# ---------- quiz ----------
else:
    topic = st.text_input("Topic (optional)")
    n = st.slider("Number of questions", 3, 10, 5)

    if st.button("Generate quiz", type="primary"):
        if not st.session_state.doc:
            st.warning("Upload and process a PDF first.")
        else:
            try:
                with st.spinner("Creating your quiz..."):
                    result = main.make_quiz(st.session_state.doc, topic, n)
                st.session_state.quiz = result["questions"]
                st.session_state.quiz_id += 1  # new id = new widget keys = blank answers
                st.session_state.answers = None
            except Exception as e:
                st.error(str(e))

    quiz = st.session_state.quiz
    qid = st.session_state.quiz_id

    if quiz and st.session_state.answers is None:
        with st.form(f"quiz{qid}"):
            for i, q in enumerate(quiz):
                st.radio(f"{i + 1}. {q['question']}", list(q["options"]), index=None, key=f"q{qid}_{i}",
                         format_func=lambda key, q=q: f"{key}) {q['options'][key]}")
            submitted = st.form_submit_button("Submit")

        if submitted:
            # save the answers now, because the form widgets are gone after the next rerun
            st.session_state.answers = [st.session_state.get(f"q{qid}_{i}") for i in range(len(quiz))]
            st.rerun()

    elif quiz:
        score = 0
        for i in range(len(quiz)):
            if st.session_state.answers[i] == quiz[i]["answer"]:
                score += 1
        st.metric("Score", f"{score}/{len(quiz)}")

        for i in range(len(quiz)):
            q = quiz[i]
            your = st.session_state.answers[i] or "-"
            text = f"**{i + 1}. {q['question']}**  \nYour answer: {your} · Correct: {q['answer']}  \n{q.get('explanation', '')}"
            if your == q["answer"]:
                st.success(text)
            else:
                st.error(text)