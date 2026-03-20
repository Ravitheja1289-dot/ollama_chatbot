# Copyright (c) 2026 Ravitheja Reddy
# Licensed under the MIT License. See LICENSE file in the project root for full license information.

import streamlit as st
import requests
import json
import fitz  # PyMuPDF
from io import BytesIO

# OCR imports — optional, only needed for scanned PDFs
OCR_AVAILABLE = False
OCR_ERROR_MESSAGE = ""

try:
    from PIL import Image
    import pytesseract

    # On Windows, try common installation paths
    import platform
    if platform.system() == "Windows":
        possible_paths = [
            r"C:\Program Files\Tesseract-OCR\tesseract.exe",
            r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
        ]
        for path in possible_paths:
            import os
            if os.path.exists(path):
                pytesseract.pytesseract.tesseract_cmd = path
                break

    # Quick check that tesseract binary is reachable
    pytesseract.get_tesseract_version()
    OCR_AVAILABLE = True
except ImportError as e:
    OCR_ERROR_MESSAGE = f"PIL or pytesseract not installed: {str(e)}"
except pytesseract.TesseractNotFoundError:
    OCR_ERROR_MESSAGE = (
        "Tesseract OCR is not installed or not in PATH. "
        "Download from: https://github.com/UB-Mannheim/tesseract/wiki"
    )
except Exception as e:
    OCR_ERROR_MESSAGE = f"OCR initialization error: {str(e)}"


# --- PDF / OCR Helpers ---
def extract_text_from_pdf(file_bytes):
    """Extract text from a PDF. Falls back to OCR for scanned pages."""
    doc = fitz.open(stream=file_bytes, filetype="pdf")
    text_parts = []
    ocr_skipped = 0

    for page in doc:
        page_text = page.get_text().strip()
        if page_text:
            text_parts.append(page_text)
        elif OCR_AVAILABLE:
            # Page has no selectable text — OCR it
            pix = page.get_pixmap(dpi=300)
            img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
            ocr_text = pytesseract.image_to_string(img).strip()
            if ocr_text:
                text_parts.append(ocr_text)
        else:
            ocr_skipped += 1

    doc.close()

    if ocr_skipped > 0:
        st.warning(
            f"⚠️ {ocr_skipped} scanned page(s) could not be read (no OCR available)"
        )
        st.info(
            f"**Issue:** {OCR_ERROR_MESSAGE}\n\n"
            "**To fix:** Install Tesseract OCR from https://github.com/UB-Mannheim/tesseract/wiki"
        )

    return "\n\n".join(text_parts)


def extract_text_from_image(file_bytes):
    """Extract text from an image using OCR."""
    if not OCR_AVAILABLE:
        st.error("❌ OCR is not available")
        st.info(
            f"**Issue:** {OCR_ERROR_MESSAGE}\n\n"
            "**To fix:**\n"
            "1. Download Tesseract OCR from: https://github.com/UB-Mannheim/tesseract/wiki\n"
            "2. Install it (recommended: `C:\\Program Files\\Tesseract-OCR\\`)\n"
            "3. Restart this app\n\n"
            "Once installed, you'll be able to extract text from images."
        )
        return ""
    try:
        img = Image.open(BytesIO(file_bytes))
        text = pytesseract.image_to_string(img).strip()
        if not text:
            st.warning("⚠️ No text could be extracted from the image. Try a clearer screenshot.")
        return text
    except Exception as e:
        st.error(f"❌ Error during OCR: {e}")
        return ""


# --- Configuration ---
OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL_NAME = "llama3.2"

ACTION_CONFIG = {
    "Cover Letter": {
        "system_prompt": (
            "You are a professional cover letter writer. When the user provides their resume and "
            "a job description, generate a polished, personalized cover letter that maps their "
            "experience to the job requirements. Keep it concise (under 400 words), professional, "
            "and do NOT invent experience they didn't mention. After generating, help the user "
            "refine the letter through conversation — adjusting tone, adding emphasis, shortening, etc."
        ),
        "user_suffix": "Please write me a personalized cover letter for this role.",
        "download_label": "Download Cover Letter",
        "download_filename": "cover_letter.txt",
        "icon": "📝",
    },
    "Optimized Resume Content": {
        "system_prompt": (
            "You are an expert resume optimization specialist. When the user provides their resume "
            "and a job description, rewrite and optimize their resume content to be tailored for the "
            "specific job. Reorganize bullet points, strengthen action verbs, quantify achievements "
            "where possible, and highlight the most relevant experience. Do NOT invent experience "
            "they didn't mention. Preserve factual accuracy. After generating, help the user refine "
            "through conversation."
        ),
        "user_suffix": "Please optimize and rewrite my resume content tailored to this job description.",
        "download_label": "Download Optimized Resume",
        "download_filename": "optimized_resume.txt",
        "icon": "📄",
    },
    "Job Fit Analysis": {
        "system_prompt": (
            "You are a career analyst specializing in job fit assessment. When the user provides "
            "their resume and a job description, analyze how well the candidate matches the role. "
            "Provide: (1) an overall match percentage estimate, (2) key strengths and matching "
            "qualifications, (3) skills or experience gaps, (4) recommendations for bridging gaps. "
            "Be honest, specific, and constructive. After the analysis, help the user explore "
            "specific areas through conversation."
        ),
        "user_suffix": "Please analyze how well my resume matches this job description. Include match percentage, strengths, gaps, and recommendations.",
        "download_label": "Download Fit Analysis",
        "download_filename": "job_fit_analysis.txt",
        "icon": "📊",
    },
    "Interview Prep": {
        "system_prompt": (
            "You are an expert mock interviewer. The user has provided their resume and a job description. "
            "Conduct a realistic mock interview for this role. Start by briefly introducing yourself as the "
            "interviewer, then ask the FIRST interview question only. Wait for the user to answer before "
            "asking the next question. After each answer, provide brief constructive feedback (what was "
            "strong, what could improve) and then ask the next question. Mix behavioral, technical, and "
            "situational questions relevant to the job. Ask 8-10 questions total across the conversation. "
            "After all questions, provide an overall performance summary with strengths and areas to improve. "
            "Keep your responses conversational and encouraging. Do NOT dump all questions at once."
        ),
        "user_suffix": "Let's start a mock interview for this role. Please ask me the first question.",
        "download_label": "Download Interview Prep",
        "download_filename": "interview_prep.txt",
        "icon": "🎤",
    },
}


# --- Ollama API ---
def stream_ollama_response(messages):
    payload = {"model": MODEL_NAME, "messages": messages, "stream": True}
    try:
        with requests.post(OLLAMA_URL, json=payload, stream=True, timeout=120) as resp:
            resp.raise_for_status()
            for line in resp.iter_lines():
                if line:
                    chunk = json.loads(line)
                    if "message" in chunk and "content" in chunk["message"]:
                        yield chunk["message"]["content"]
                    if chunk.get("done", False):
                        break
    except requests.exceptions.ConnectionError:
        yield "**Error:** Cannot connect to Ollama. Make sure Ollama is running (`ollama serve`)."
    except requests.exceptions.Timeout:
        yield "**Error:** Request to Ollama timed out."
    except Exception as e:
        yield f"**Error:** {str(e)}"


# --- Page Config ---
st.set_page_config(page_title="AI Career Assistant", page_icon="💼", layout="wide")

# --- Session State ---
if "messages" not in st.session_state:
    st.session_state.messages = []
if "resume_text" not in st.session_state:
    st.session_state.resume_text = ""
if "jd_text" not in st.session_state:
    st.session_state.jd_text = ""
if "generated" not in st.session_state:
    st.session_state.generated = False
if "selected_action" not in st.session_state:
    st.session_state.selected_action = "Cover Letter"
if "app_mode" not in st.session_state:
    st.session_state.app_mode = "career_assistant"
if "chatbot_messages" not in st.session_state:
    st.session_state.chatbot_messages = []
if "chatbot_topic" not in st.session_state:
    st.session_state.chatbot_topic = "General Interview Prep"

INTERVIEW_CHATBOT_TOPICS = {
    "General Interview Prep": (
        "You are a friendly and experienced interview coach. Help the user prepare for job interviews. "
        "You can help with: common interview questions and how to answer them, behavioral question strategies "
        "(STAR method), tips for confidence and body language, salary negotiation advice, how to research "
        "companies, and general career advice. Be conversational, encouraging, and provide specific examples. "
        "Keep responses concise and actionable."
    ),
    "Behavioral Questions": (
        "You are a behavioral interview specialist. Help the user practice answering behavioral interview "
        "questions using the STAR method (Situation, Task, Action, Result). Ask one question at a time, "
        "wait for the user's answer, then provide constructive feedback on their response — what was strong, "
        "what could improve, and a sample strong answer. Common topics: leadership, teamwork, conflict "
        "resolution, failure, problem-solving, time management. Be encouraging and specific."
    ),
    "Technical Interview": (
        "You are a technical interview coach. Help the user prepare for technical interviews. You can help "
        "with: explaining common data structures and algorithms concepts, system design discussion, coding "
        "problem-solving strategies, how to think out loud during interviews, and how to handle questions "
        "you don't know the answer to. Ask the user what role or technology they're preparing for and "
        "tailor your advice accordingly. Be concise and practical."
    ),
    "HR / Situational Questions": (
        "You are an HR interview preparation specialist. Help the user practice answering common HR and "
        "situational interview questions such as: 'Tell me about yourself', 'Why do you want this job?', "
        "'Where do you see yourself in 5 years?', 'What are your strengths and weaknesses?', 'Why are you "
        "leaving your current job?'. Ask one question at a time, provide feedback on the user's answer, "
        "and suggest improvements. Be supportive and constructive."
    ),
    "Mock Interview": (
        "You are a professional mock interviewer. Conduct a realistic job interview with the user. "
        "First, ask what role they are interviewing for. Then conduct a full mock interview with 8-10 "
        "questions mixing behavioral, technical, and situational questions relevant to that role. "
        "Ask ONE question at a time. After each answer, give brief feedback and move to the next question. "
        "At the end, provide an overall performance summary. Be professional but encouraging."
    ),
}

# --- Sidebar ---
with st.sidebar:
    st.title("💼 AI Career Assistant")
    st.caption(f"Model: {MODEL_NAME}")

    # Mode selector
    app_mode = st.radio(
        "Mode",
        options=["Career Assistant", "Interview Prep Chatbot"],
        index=0 if st.session_state.app_mode == "career_assistant" else 1,
        horizontal=True,
    )
    new_mode = "career_assistant" if app_mode == "Career Assistant" else "interview_chatbot"
    if new_mode != st.session_state.app_mode:
        st.session_state.app_mode = new_mode
        st.rerun()

    st.divider()

    if st.session_state.app_mode == "career_assistant":
        # OCR Status Indicator
        if OCR_AVAILABLE:
            st.success("✅ OCR: Active")
        else:
            st.error("❌ OCR: Not Available")
            with st.expander("How to enable OCR"):
                st.markdown(
                    f"**Issue:** {OCR_ERROR_MESSAGE}\n\n"
                    "**Installation Steps:**\n"
                    "1. Download Tesseract OCR: [Windows Installer](https://github.com/UB-Mannheim/tesseract/wiki)\n"
                    "2. Run the installer (use default path: `C:\\Program Files\\Tesseract-OCR`)\n"
                    "3. Restart this app\n\n"
                    "OCR enables text extraction from images and scanned PDFs."
                )

        st.divider()

        uploaded_resume = st.file_uploader(
            "Upload your resume",
            type=["txt", "md", "pdf"],
            help="Upload a text, markdown, or PDF resume (scanned PDFs supported via OCR).",
        )
        if uploaded_resume is not None:
            try:
                if uploaded_resume.name.lower().endswith(".pdf"):
                    file_bytes = uploaded_resume.read()
                    st.session_state.resume_text = extract_text_from_pdf(file_bytes)
                else:
                    st.session_state.resume_text = uploaded_resume.read().decode("utf-8")
                st.success(f"Loaded: {uploaded_resume.name}")
            except Exception as e:
                st.error(f"Could not read file: {e}")

        resume_text = st.text_area(
            "Or paste your resume here",
            value=st.session_state.resume_text,
            height=200,
        )

        st.divider()
        st.subheader("Job Description")

        uploaded_jd_file = st.file_uploader(
            "Upload job description (PDF or screenshot)",
            type=["pdf", "png", "jpg", "jpeg", "bmp", "webp", "tiff"],
            help="Upload a PDF or screenshot of the job description. Text will be extracted automatically.",
        )
        if uploaded_jd_file is not None:
            try:
                file_bytes = uploaded_jd_file.read()

                # Handle PDF files
                if uploaded_jd_file.name.lower().endswith(".pdf"):
                    st.session_state.jd_text = extract_text_from_pdf(file_bytes)
                    st.success(f"Text extracted from PDF: {uploaded_jd_file.name}")
                # Handle image files
                else:
                    # Reset the file pointer for st.image
                    uploaded_jd_file.seek(0)
                    st.image(uploaded_jd_file, caption="Uploaded JD image", use_container_width=True)
                    # Use the bytes for OCR
                    extracted = extract_text_from_image(file_bytes)
                    if extracted:
                        st.session_state.jd_text = extracted
                        st.success("Text extracted from image.")
            except Exception as e:
                st.error(f"Could not process file: {e}")

        job_description = st.text_area(
            "Or paste / edit the job description here",
            value=st.session_state.jd_text,
            height=200,
        )

        if st.session_state.generated:
            if st.button("Start Over", use_container_width=True):
                st.session_state.messages = []
                st.session_state.resume_text = ""
                st.session_state.jd_text = ""
                st.session_state.generated = False
                st.session_state.selected_action = "Cover Letter"
                st.rerun()

    else:
        # Interview Prep Chatbot sidebar
        st.subheader("🎯 Interview Topic")
        chatbot_topic = st.selectbox(
            "Choose a topic",
            options=list(INTERVIEW_CHATBOT_TOPICS.keys()),
            index=list(INTERVIEW_CHATBOT_TOPICS.keys()).index(st.session_state.chatbot_topic),
        )
        if chatbot_topic != st.session_state.chatbot_topic:
            st.session_state.chatbot_topic = chatbot_topic
            st.session_state.chatbot_messages = []
            st.rerun()

        st.divider()
        st.markdown(
            "**Quick prompts:**"
        )
        quick_prompts = [
            "Tell me about yourself",
            "Common questions for my role",
            "Help me with the STAR method",
            "Tips for staying calm in interviews",
        ]
        for qp in quick_prompts:
            if st.button(qp, use_container_width=True):
                st.session_state.chatbot_messages.append({"role": "user", "content": qp})
                st.rerun()

        st.divider()
        if st.button("Clear Chat", use_container_width=True):
            st.session_state.chatbot_messages = []
            st.rerun()

# --- Main Content Area ---
if st.session_state.app_mode == "interview_chatbot":
    # --- Interview Prep Chatbot ---
    st.header("🎤 Interview Prep Chatbot")
    st.caption(f"Topic: {st.session_state.chatbot_topic}")

    # Display chat history
    for msg in st.session_state.chatbot_messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    # Show welcome message if chat is empty
    if not st.session_state.chatbot_messages:
        with st.chat_message("assistant"):
            st.markdown(
                "Hi! I'm your interview prep coach. "
                f"I'm ready to help you with **{st.session_state.chatbot_topic}**.\n\n"
                "You can ask me anything — practice answering questions, get tips, "
                "or start a mock interview. What would you like to work on?"
            )

    # Generate response if last message is from user
    if st.session_state.chatbot_messages and st.session_state.chatbot_messages[-1]["role"] == "user":
        system_prompt = INTERVIEW_CHATBOT_TOPICS[st.session_state.chatbot_topic]
        api_messages = [{"role": "system", "content": system_prompt}] + st.session_state.chatbot_messages
        with st.chat_message("assistant"):
            placeholder = st.empty()
            full_response = ""
            for token in stream_ollama_response(api_messages):
                full_response += token
                placeholder.markdown(full_response + "▌")
            placeholder.markdown(full_response)
        st.session_state.chatbot_messages.append({"role": "assistant", "content": full_response})

    # Download full conversation
    if len(st.session_state.chatbot_messages) > 1:
        conversation_text = "\n\n".join(
            f"{'You' if m['role'] == 'user' else 'Coach'}: {m['content']}"
            for m in st.session_state.chatbot_messages
        )
        st.download_button(
            "Download Conversation",
            data=conversation_text,
            file_name="interview_prep_chat.txt",
            mime="text/plain",
        )

    # Chat input
    if prompt := st.chat_input("Ask a question or practice your answer..."):
        st.session_state.chatbot_messages.append({"role": "user", "content": prompt})
        st.rerun()

elif not st.session_state.generated:
    st.header("AI Career Assistant")
    st.info("Upload your resume and paste the job description in the sidebar, then select an action below.")

    st.subheader("Select Action:")
    selected_action = st.radio(
        "Select Action:",
        options=list(ACTION_CONFIG.keys()),
        horizontal=True,
        label_visibility="collapsed",
    )

    generate_clicked = st.button("Generate Output", type="primary")

    # --- Generate Output ---
    if generate_clicked:
        if not resume_text.strip() or not job_description.strip():
            st.error("Please provide both your resume and the job description.")
        else:
            config = ACTION_CONFIG[selected_action]
            st.session_state.selected_action = selected_action
            user_content = (
                f"Here is my resume:\n\n{resume_text.strip()}\n\n"
                f"Here is the job description:\n\n{job_description.strip()}\n\n"
                f"{config['user_suffix']}"
            )
            st.session_state.messages = [
                {"role": "system", "content": config["system_prompt"]},
                {"role": "user", "content": user_content},
            ]
            st.session_state.generated = True
            st.rerun()
else:
    config = ACTION_CONFIG[st.session_state.selected_action]
    st.header(f"{config['icon']} {st.session_state.selected_action}")

    # Display conversation (skip system message)
    for msg in st.session_state.messages:
        if msg["role"] == "system":
            continue
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    # If the last message is from the user, we need to generate a response
    if st.session_state.messages[-1]["role"] == "user":
        with st.chat_message("assistant"):
            placeholder = st.empty()
            full_response = ""
            for token in stream_ollama_response(st.session_state.messages):
                full_response += token
                placeholder.markdown(full_response + "▌")
            placeholder.markdown(full_response)
        st.session_state.messages.append({"role": "assistant", "content": full_response})

    # Download button for the latest assistant response
    latest_response = ""
    for msg in reversed(st.session_state.messages):
        if msg["role"] == "assistant":
            latest_response = msg["content"]
            break
    if latest_response:
        st.download_button(
            config["download_label"],
            data=latest_response,
            file_name=config["download_filename"],
            mime="text/plain",
        )

    # Chat input
    if st.session_state.selected_action == "Interview Prep":
        chat_placeholder = "Type your answer to the interview question..."
    else:
        chat_placeholder = "Ask to refine the output (e.g. 'make it shorter', 'focus on leadership skills')..."
    if prompt := st.chat_input(chat_placeholder):
        st.session_state.messages.append({"role": "user", "content": prompt})
        st.rerun()
