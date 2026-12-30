# Okay, now what? - Architecture Documentation

---

## Problem Statement & Project Overview

"Okay, now what?" is an AI study advisor for students in Portugal who are finishing secondary school and do not know what to study, or where. They have more than a thousand degree programs to choose from. Cut-off grades, entrance exams, weightings and locations sit on different websites, vocational tests ask generic questions with no link to real programs, and general chatbots can invent grades.

The application puts all of this in one conversation. The student writes in Portuguese or English, and a Gemini model decides which of 22 Python functions to call: two optional quizzes, a university search with a map, grade reading from a screenshot or PDF, an admission-grade calculator, a chances check that uses each program's own exams and weights, safer alternatives, degree descriptions, study resources and saving.

**The central rule of the design:** the model does not know any Portuguese admission facts. It decides what to ask for and how to say it. Code and official DGES data decide the numbers.


---

## Architecture Decisions

### Why Streamlit?

Streamlit was taught in class, uses only Python, and already has what a chat needs: chat messages, file upload and session state. For a team of two, that let us spend our time on the agent and the data instead of on a separate frontend. It is also free to deploy.

**Trade-offs:** every interaction reruns the whole script, so state has to be managed carefully (`st.session_state`, cached resources). Layout control is limited, so `styles.py` adds custom CSS. Replies are not streamed: the student sees "Thinking..." until the answer is ready.

### Why Google Gemini?

We use `gemini-3.8-flash` through the current `google-genai` SDK. It is fast and cheap enough for a chat that makes several calls per message, it has native function calling with typed arguments, and it reads images and PDFs, so one provider covers the chat, the quizzes and the transcripts.

**Trade-offs:** a reply that chains several calls takes 10 to 15 seconds, the free tier has limits, models are retired over time (which is why there is a fallback to other Flash models), and the student's text goes to a third party, which we tell them.

### Why one agent with 22 functions instead of separate pages?

Our first plan was a fixed order: quiz, then grades, then map. In testing, students knew different things about themselves, and a fixed order asked for things they did not have or care about. With one agent, a student can start from a grade, a city, a field, or nothing at all. Adding an ability means adding one function, with no change to the interface.

**Trade-off:** the system prompt has to hold the rules of the conversation, and the model can choose the wrong function. That is why the rules that matter for safety are enforced in code (see `call_function` below) and not only in the prompt.

### Why no RAG over the DGES data?

The DGES data is a table of 1,170 programs with numbers. Exact filtering cannot misquote a grade, while retrieving text passages and letting a model read numbers out of them could. So admission data is always a structured lookup.

### Why keyword search and not a vector database for degree descriptions?

DGES holds no descriptions of what a degree teaches, so for that we do retrieve text: 174 pages collected from university websites, searched with BM25 (keyword ranking) in `utils/degree_info.py`. The model may describe a degree only from the passages this search returns, and must give the source link.

174 short pages fit in memory, so there is no service to host or pay for, no embedding calls, and the results are easy to inspect.

**Trade-off:** BM25 matches words, not meaning, so a question worded very differently from the page can miss it. If the collection grew, embeddings (for example pgvector on our Neon database) would be the next step.

### Why Neon Postgres, with SQLite locally?

The disk of a Streamlit Cloud app is temporary, so a SQLite file there would lose accounts and saved items on a redeploy. Neon is a free managed Postgres that keeps them. On a laptop, with no `DATABASE_URL`, the same code uses a SQLite file, so the project runs without any setup.

**Trade-offs:** two database engines have to behave the same way (handled in `utils/db.py`), and Neon's free tier sleeps when idle, so the first request after a while is slower.

### Why Langfuse?

It was taught in class, its free tier is enough for the project, it has an EU region, and it nests model calls and function calls inside one trace per message. That is what we need to see why an answer was wrong or slow.

### Why Folium for the map?

It is interactive, needs no API key, and allows a coloured marker per program.

### Key Design Decisions

1. **Facts come from functions, not from the model.** The system prompt forbids inventing grades, universities or deadlines, and forbids describing a degree from memory. The page shows the sources and the functions used under each answer, so this can be checked.

2. **The model never chooses who the user is.** The dispatcher (`call_function` in `services/chat_functions.py`) sets `user_id` itself and throws away any id that comes from the model. One student's chat cannot read or change another student's data.

3. **Guests are blocked in code.** Functions that write to an account are marked `saves=True`, and the dispatcher refuses them for guests, whatever the model asks for. That the student must agree before something is saved is a prompt rule.

4. **The chat engine does not know Streamlit.** `services/chat_engine.py` never imports it. The whole loop is tested with a fake model, and the same functions could serve another interface.

5. **A function never crashes the conversation.** Every exception becomes `{"ok": false, "error": "..."}`, which the model reads and explains in plain words.

6. **Code acts on schemas, never on free text.** When our code uses a model answer, the answer comes back as JSON that follows a schema in `config/schemas.py`.

7. **A failed read is an error, not an empty answer.** If saved data cannot be read, the student is told to try again. Treating it as "nothing saved" would be false, and saving on top of it would wipe what is stored.

8. **All AI settings live in `config/`.** Changing a model is a one-line edit.

**Why this works:** each layer has one job and can be tested without the others. The model is used where it is strong (understanding free text, choosing the next step, reading an image, explaining a result), and ordinary code is used where an error would mislead a student (grades, weights, cut-offs, permissions).

### What changed during the project

| Earlier version or plan | Now | Why |
|---|---|---|
| Student and professional dashboards | Student only | A smaller scope that we could finish and test well |
| Scripted order: quiz, grades, map | Free conversation, nothing is forced | Students start from different points |
| Text retrieval over all course information | Table lookup for admission data, text search only for degree descriptions | Numbers must be exact |
| One admission average for every program | Each program's own exams, weights and minimums | This is how admission in Portugal is calculated |
| SQLite in a temporary folder | Neon Postgres, SQLite only locally | Saved items must survive a redeploy |
| Login only | Login or guest mode | A student can try it before creating an account |

---

## Technology Stack

### Backend
- **Language:** Python 3.11 to 3.13
- **LLM provider:** Google Gemini, `gemini-3.8-flash`, through `google-genai`
- **Database:** Neon Postgres in production (`psycopg`), SQLite locally
- **Data processing:** pandas
- **Authentication:** our own email and password login with `werkzeug` hashing, and Google sign-in (OAuth)

### Frontend
- **Framework:** Streamlit
- **Map:** Folium, shown with `streamlit-folium`
- **Styling:** custom CSS in `styles.py`: a navy and purple theme, Barlow for text, Chakra Petch for the login window, Pixelify Sans for the welcome title, and pixel-art avatars

### Stack Overview

| Area | Choice |
|---|---|
| Package manager | `uv` with `uv.lock`; every dependency pinned to an exact version |
| Main packages | `streamlit` 1.68.0, `google-genai` 1.41.0, `langfuse` 5.3.0, `pandas` 3.1.2, `folium` 1.0.0, `streamlit-folium` 0.28.1, `psycopg` 3.3.10, `werkzeug` 3.1.9 |
| Data collection | `requests`, `beautifulsoup4`, `xlrd` (the DGES files are `.xls`) |
| Version control | Git and GitHub |
| Secrets | `.env` locally, Streamlit Secrets in production |
| Deployment | Streamlit Community Cloud, from the `main` branch |
| Observability | Langfuse Cloud (EU) |
| Tests | `pytest`, 186 offline tests, plus a 30-question evaluation set |

### Function Calling

The agent sees all 22 functions at every step and chooses among them. There is no router in front of it.

| Group | Functions | Writes to the account |
|---|---|---|
| Grades | `calculate_admission_grade`, `get_saved_grades`, `read_uploaded_grades`, `check_chances_for_degree`, `compare_saved_universities` | no |
| | `save_grades` | yes |
| Universities | `search_universities`, `get_saved_universities` | no |
| | `save_university`, `remove_saved_university` | yes |
| Requirements | `check_program_requirements`, `find_safer_alternatives` | no |
| Quizzes | `sector_quiz`, `degree_quiz` | no |
| | `save_sector_result`, `save_degree_results` | yes |
| Profile | `get_student_profile` | no |
| | `update_student_profile` | yes |
| Degree text | `search_degree_info` | no |
| Resources | `get_exam_papers`, `get_scholarships`, `find_study_resources` | no |

Twenty-one of the functions work on our own data or lists, or use Gemini for one task (the quizzes and grade reading). `find_study_resources` is the only one that searches the web, with Gemini's built-in Google Search.

A function is registered with a decorator that holds its name, the description the model reads, and its typed parameters:

```python
@chat_function(
    "save_university",
    "Save a university program to the student's list. ...",
    {"properties": {"course_code": {"type": "string"}, "institution_name": {"type": "string"}},
     "required": ["course_code", "institution_name"]},
    saves=True,
)
def save_university(user_id, course_code, institution_name):
    ...
```

The parameters, return values and failures of each function are in [TOOLS.md](TOOLS.md).

---
