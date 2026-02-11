import streamlit as st
import sqlite3
import hashlib
import os
from dotenv import load_dotenv
from openai import OpenAI
from pathlib import Path

# -----------------------------
# CONFIG
# -----------------------------
st.set_page_config(
    page_title="IntelliLearn AI LMS",
    page_icon="🎓",
    layout="wide"
)

# -----------------------------
# CUSTOM CSS
# -----------------------------
st.markdown("""
<style>
body {
    background-color: #121212;
    color: #FFFFFF;
}
h1, h2, h3, h4, h5, h6 {
    color: #00BFFF;
}
.stButton>button {
    background-color: #FF8C00;
    color: white;
    border-radius: 10px;
    height: 3em;
    width: 100%;
    font-weight: bold;
}
.stTextInput>div>div>input, .stTextArea textarea {
    background-color: #1E1E1E;
    color: white;
}
.course-card {
    background-color: #1E1E1E;
    padding: 20px;
    border-radius: 15px;
    margin-bottom: 15px;
}
.lesson-card {
    background-color: #2A2A2A;
    padding: 15px;
    border-radius: 10px;
    margin-bottom: 10px;
}
.sidebar .sidebar-content {
    background-color: #1A1A1A;
}
</style>
""", unsafe_allow_html=True)

# -----------------------------
# LOAD ENV
# -----------------------------
load_dotenv()
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

# -----------------------------
# DATABASE SETUP
# -----------------------------
conn = sqlite3.connect("lms_final.db", check_same_thread=False)
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE,
    password TEXT
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS courses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS lessons (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    course_id INTEGER,
    title TEXT,
    content TEXT,
    filename TEXT,
    type TEXT
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS progress (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    lesson_id INTEGER,
    completed INTEGER DEFAULT 0
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS chat_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    lesson_id INTEGER,
    question TEXT,
    answer TEXT
)
""")
conn.commit()

# -----------------------------
# PASSWORD HASH
# -----------------------------
def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

# -----------------------------
# PRELOAD COURSES (if DB empty)
# -----------------------------
cursor.execute("SELECT COUNT(*) FROM courses")
if cursor.fetchone()[0] == 0:
    sample_courses = [
        ("Python Basics", "Python is a programming language. Variables, loops, functions."),
        ("English Grammar", "Past tense, present tense, future tense examples."),
        ("Data Analysis", "Data cleaning, visualization, and insights.")
    ]
    for title, content in sample_courses:
        cursor.execute("INSERT INTO courses (title) VALUES (?)", (title,))
        course_id = cursor.lastrowid
        cursor.execute("INSERT INTO lessons (course_id, title, content) VALUES (?, ?, ?)",
                       (course_id, f"{title} Lesson", content))
    conn.commit()

# -----------------------------
# SESSION STATE
# -----------------------------
if "logged_in" not in st.session_state:
    st.session_state.logged_in = False
    st.session_state.user_id = None

# -----------------------------
# AUTHENTICATION
# -----------------------------
st.title("🎓 IntelliLearn AI LMS")
st.subheader("Version 3.1 – Fully Functional")

if not st.session_state.logged_in:
    auth_choice = st.radio("Login / Signup", ["Login", "Signup"])
    username = st.text_input("Username")
    password = st.text_input("Password", type="password")
    if st.button("Submit"):
        if auth_choice == "Signup":
            if username and password:
                try:
                    cursor.execute("INSERT INTO users (username, password) VALUES (?, ?)",
                                   (username, hash_password(password)))
                    conn.commit()
                    st.success("Signup successful! Please login now.")
                except:
                    st.error("Username already exists.")
            else:
                st.warning("Fill all fields.")
        elif auth_choice == "Login":
            cursor.execute("SELECT id, password FROM users WHERE username = ?", (username,))
            user = cursor.fetchone()
            if user and hash_password(password) == user[1]:
                st.session_state.logged_in = True
                st.session_state.user_id = user[0]
                st.success(f"Welcome {username}!")
            else:
                st.error("Invalid username or password.")

# -----------------------------
# MAIN APP
# -----------------------------
else:
    menu = st.sidebar.radio("Navigation", [
        "🏠 Dashboard",
        "📚 Courses",
        "➕ Upload Course/Lesson",
        "🤖 AI Tutor",
        "📝 AI Quiz Generator",
        "🔒 Logout"
    ])

    # DASHBOARD
    if menu == "🏠 Dashboard":
        st.header("📊 Dashboard")
        cursor.execute("SELECT COUNT(*) FROM courses")
        total_courses = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM progress WHERE user_id = ? AND completed = 1", (st.session_state.user_id,))
        completed = cursor.fetchone()[0]
        st.markdown(f"**Total Courses:** {total_courses}")
        st.markdown(f"**Lessons Completed:** {completed}")

    # COURSES
    elif menu == "📚 Courses":
        st.header("Available Courses")
        cursor.execute("SELECT * FROM courses")
        courses = cursor.fetchall()
        for course in courses:
            st.subheader(course[1])
            cursor.execute("SELECT * FROM lessons WHERE course_id = ?", (course[0],))
            lessons = cursor.fetchall()
            for lesson in lessons:
                if st.button(f"View: {lesson[2]}", key=f"lesson{lesson[0]}"):
                    st.markdown(f"<div class='lesson-card'><h4>{lesson[2]}</h4>", unsafe_allow_html=True)
                    if lesson[4]:  # uploaded file
                        st.write(f"Uploaded File: {lesson[4]}")
                    else:
                        st.write(lesson[3])
                    st.markdown("</div>", unsafe_allow_html=True)
                    cursor.execute("INSERT OR IGNORE INTO progress (user_id, lesson_id, completed) VALUES (?, ?, 1)",
                                   (st.session_state.user_id, lesson[0]))
                    conn.commit()

    # UPLOAD COURSE/LESSON
    elif menu == "➕ Upload Course/Lesson":
        st.header("Upload New Course or Lesson")
        course_title = st.text_input("Course Title")
        lesson_title = st.text_input("Lesson Title")
        content = st.text_area("Lesson Content (if no file)")
        uploaded_file = st.file_uploader("Upload PDF or Text File", type=["pdf","txt"])
        if st.button("Save"):
            if course_title and lesson_title:
                cursor.execute("SELECT id FROM courses WHERE title = ?", (course_title,))
                course = cursor.fetchone()
                if course:
                    course_id = course[0]
                else:
                    cursor.execute("INSERT INTO courses (title) VALUES (?)", (course_title,))
                    conn.commit()
                    course_id = cursor.lastrowid

                filename = None
                file_type = "text"
                if uploaded_file:
                    file_type = uploaded_file.type
                    file_path = Path("uploads") / uploaded_file.name
                    os.makedirs("uploads", exist_ok=True)
                    with open(file_path, "wb") as f:
                        f.write(uploaded_file.getbuffer())
                    filename = str(file_path)
                    content = ""  # ignore text if file uploaded

                cursor.execute("INSERT INTO lessons (course_id, title, content, filename, type) VALUES (?, ?, ?, ?, ?)",
                               (course_id, lesson_title, content, filename, file_type))
                conn.commit()
                st.success("Course & Lesson Saved!")

    # AI TUTOR
    elif menu == "🤖 AI Tutor":
        st.header("AI Tutor")
        cursor.execute("SELECT id, title, content FROM lessons")
        lessons = cursor.fetchall()
        text_lessons = [l for l in lessons if l[2] and l[2].strip() != ""]
        if text_lessons:
            selected_lesson = st.selectbox("Select Lesson", [l[1] for l in text_lessons])
            question = st.text_input("Ask a question")
            if st.button("Ask AI"):
                lesson_id = [l[0] for l in text_lessons if l[1]==selected_lesson][0]
                lesson_content = [l[2] for l in text_lessons if l[1]==selected_lesson][0]
                prompt = f"You are an AI tutor. Answer using this lesson:\n{lesson_content}\nQuestion: {question}"
                with st.spinner("AI is thinking..."):
                    response = client.chat.completions.create(
                        model="gpt-4o-mini",
                        messages=[{"role":"user","content":prompt}]
                    )
                answer = response.choices[0].message.content
                st.success(answer)
                cursor.execute("INSERT INTO chat_history (user_id, lesson_id, question, answer) VALUES (?, ?, ?, ?)",
                               (st.session_state.user_id, lesson_id, question, answer))
                conn.commit()
        else:
            st.warning("No lessons with text content available for AI Tutor.")

    # AI QUIZ GENERATOR
    elif menu == "📝 AI Quiz Generator":
        st.header("AI Quiz Generator")
        cursor.execute("SELECT id, title, content FROM lessons")
        text_lessons = [l for l in cursor.fetchall() if l[2] and l[2].strip() != ""]
        if text_lessons:
            selected_lesson = st.selectbox("Select Lesson", [l[1] for l in text_lessons])
            if st.button("Generate Quiz"):
                lesson_id = [l[0] for l in text_lessons if l[1]==selected_lesson][0]
                lesson_content = [l[2] for l in text_lessons if l[1]==selected_lesson][0]
                prompt = f"Generate 3 multiple choice questions with 4 options each from this lesson:\n{lesson_content}"
                with st.spinner("Generating Quiz..."):
                    response = client.chat.completions.create(
                        model="gpt-4o-mini",
                        messages=[{"role":"user","content":prompt}]
                    )
                st.markdown("**Generated Quiz:**")
                st.text(response.choices[0].message.content)
        else:
            st.warning("No lessons with text content available for quiz generation.")

    # LOGOUT
    elif menu == "🔒 Logout":
        st.session_state.logged_in = False
        st.session_state.user_id = None
        st.success("Logged out successfully!")
