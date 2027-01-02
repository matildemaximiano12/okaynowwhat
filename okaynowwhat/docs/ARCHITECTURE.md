# Okay, now what? - Architecture Documentation

---

## Problem Statement & Project Overview

"Okay, now what?" is an AI study advisor for students in Portugal who are finishing secondary school and do not know what to study, or where. They have more than a thousand degree programs to choose from. Cut-off grades, entrance exams, weightings and locations sit on different websites, vocational tests ask generic questions with no link to real programs, and general chatbots can invent grades or other important information.

The application puts all of this in one conversation. The student writes in Portuguese or English, and a Gemini model decides which of 22 Python functions to call: two optional quizzes, a university search with a map, grade reading from a screenshot or PDF, an admission-grade calculator, a chances check that uses each program's own exams and weights, safer alternatives, degree descriptions, study resources and saving.

**The central rule of the design:** the model does not know any Portuguese admission facts. It decides what to ask for and how to say it. Code and official DGES data decide the numbers.


---

## Architecture Decisions

### Why Streamlit?

Streamlit was taught in class, uses only Python, and already has what a chat needs: chat messages, file upload and session state. For a team of two, that let us spend our time on the agent and the data instead of on a separate frontend. It is also free to deploy.

**Trade-offs:** every interaction reruns the whole script, so state has to be managed carefully (`st.session_state`, cached resources). Layout control is limited, so `styles.py` adds custom CSS. Replies are not streamed: the student sees "Thinking..." until the answer is ready.

### Why Google Gemini?

We use `gemini-3.8-flash` through the current `google-genai` SDK. It is fast and cheap enough for a chat that makes several calls per message, it has native function calling with typed arguments, and it reads images and PDFs, so one provider covers the chat, the quizzes and the transcripts.

**Trade-offs:** a reply that chains several calls takes 10 to 20 seconds, the free tier has limits, the model is sometimes overloaded or retired (which is why there are time limits and two backup models), and the student's text goes to a third party, which we tell them about.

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

8. **All AI settings live in `config/`.** Changing a model is a one line edit.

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
- **Styling:** custom CSS in `styles.py`: a navy and purple theme, Barlow for text, Chakra Petch for the login window, Pixelify Sans for the welcome title, and custom pixel avatars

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

## System Architecture

### High-Level Overview

```mermaid
flowchart LR
    S[Student] --> UI[pages/chat.py<br/>Streamlit chat and map]
    UI --> E[services/chat_engine.py<br/>run_turn]
    E <--> G[Gemini<br/>gemini-3.8-flash]
    E --> D[services/chat_functions.py<br/>call_function]
    D --> F[22 functions<br/>services/*_functions.py]
    F --> Q[services/gemini_client.py<br/>transcripts, quizzes, web search]
    Q <--> G
    E --> C[config/<br/>models, prompts, schemas]
    Q --> C
    F --> DATA[(CSV and JSON files<br/>in data/)]
    F --> DB[(Postgres or SQLite<br/>saved items, chats)]
    E -. traces .-> L[Langfuse]
    UI --> DB
```

### Folder Structure

```
okaynowwhat/                      # the repository
├── README.md
├── LICENSE
├── .env.example                  # every environment variable
├── pyproject.toml, uv.lock       # pinned dependencies
├── requirements.txt              # what Streamlit Cloud installs
└── okaynowwhat/                  # the app
    ├── zapp.py                   # entry point: login, guest mode, menu
    ├── styles.py                 # CSS
    ├── pages/
    │   ├── chat.py               # the conversation, map and buttons
    │   ├── saved.py              # quiz results, universities, grades, chats
    │   └── privacy.py            # privacy notice and account deletion
    ├── services/
    │   ├── chat_engine.py        # the agent loop and GeminiAdapter
    │   ├── chat_functions.py     # function registry and dispatcher
    │   ├── grade_functions.py    # the 22 functions are in these seven files
    │   ├── university_functions.py
    │   ├── requirement_functions.py
    │   ├── quiz_functions.py
    │   ├── profile_functions.py
    │   ├── degree_info_functions.py
    │   ├── resource_functions.py
    │   ├── grade_tools.py        # reading a transcript, grade ranges
    │   ├── gemini_client.py      # Gemini calls outside the chat, time limits, backup models
    │   ├── chat_helpers.py       # source line, map points, chat titles
    │   ├── authentication.py     # accounts and Google sign-in
    │   ├── langfuse_helper.py    # who the signed-in student is
    │   └── tracing.py            # Langfuse
    ├── config/
    │   ├── models.py             # model names, backups, time limits, temperatures
    │   ├── prompts.py            # every prompt
    │   └── schemas.py            # the shape of every structured answer
    ├── utils/
    │   ├── dges.py               # the programs table
    │   ├── dges_requirements.py  # exams, weights, admission grade per program
    │   ├── grades.py             # scales, averages, safe / target / reach
    │   ├── degree_info.py        # BM25 search over degree pages
    │   ├── database.py           # tables and queries
    │   ├── db.py                 # Postgres or SQLite connection
    │   ├── saved_data.py         # comparing saved universities
    │   ├── privacy.py            # notices and account deletion
    │   └── gemini_key.py         # finds the API key
    ├── data/                     # DGES tables, degree pages, evaluation set, images
    ├── docs/                     # this file, TOOLS.md, screenshots
    ├── scripts/                  # data collection and evaluation
    └── tests/                    # pytest
```

### Layer Structure

| Layer | Files | Its one job |
|---|---|---|
| **Interface** | `zapp.py`, `pages/`, `styles.py` | Draw the screen and pass the student's message on. It builds no prompt and decides nothing about the answer |
| **Application logic** | `services/chat_engine.py`, `services/chat_functions.py`, `services/*_functions.py` | Run the conversation loop, decide which function runs, enforce the rules, build prompts from `config/` |
| **AI access** | `GeminiAdapter` in `services/chat_engine.py`, `services/gemini_client.py` | Talk to Gemini: send, retry, return text and token counts |
| **Tools and data** | `services/*_functions.py` over `utils/` | Read and change the data: DGES tables, grades, the database |
| **Configuration** | `config/` | Model names, temperatures, prompts and schemas |

There are two Gemini classes because they do different work. `GeminiAdapter` runs the agent and needs function calling and a model fallback. `GeminiClient` does one task per call (read a transcript, write a quiz question, search the web), usually with a JSON schema. Both send their calls through `ask_models` in `services/gemini_client.py`, which handles retries and backup models.

### The Dispatcher

Every function call from the model goes through `call_function`, in this order:

1. An unknown function name returns an error.
2. A function that saves is refused for a guest.
3. Any `user_id` sent by the model is removed. The real one is added by the code.
4. A missing required argument returns an error.
5. Arguments the function does not declare are dropped.
6. The function runs. Success returns `{"ok": true, "result": ...}`, and any exception returns `{"ok": false, "error": ...}`.

---

## Data Architecture

| File in `data/` | Content | Built by |
|---|---|---|
| `universities_2026_1f.csv` | 1,170 programs at 171 institutions: code, institution, course, degree type, places filled, last-placed grade in 2026 and 2025, region, type, position | `_build_2026` in `utils/dges.py`, from the DGES first-phase results file |
| `universities_2025_1f.csv` | 1,132 programs, the same for 2025, used for the trend | `scripts/build_dges_universities.py` |
| `dges_requirements_2026.csv` | 1,170 programs: accepted exams, school and exam weights, minimum grades, cut-offs, candidates and places in 2025, field of study (CNAEF) | Collected once from the DGES course pages |
| `degree_info.json` | 174 degree pages: ULisboa 92, NOVA FCT 22, UPorto 60, and the website of every institution | `scripts/build_degree_info.py` |
| `institution_coordinates.csv` | One town-level position per institution | Entered by hand, no geocoding service |
| `eval_set.json` | 30 test questions with their expected results | Worked out from the DGES data |

A program is identified by `course_code` plus `institution_name`, because the same code is used at several institutions. The tables are read once and kept in memory. The model never receives a whole table, only the rows a function returns.

### Degree Descriptions

`scripts/build_degree_info.py` collects the public course pages and can check them again:

```bash
python scripts/build_degree_info.py verify uporto      # also: nova-fct, ulisboa
python scripts/build_degree_info.py refresh uporto     # collect that school again
```

`verify` compares the stored text with the live page. Minho, Aveiro and Coimbra are not included because their sites refuse automated requests, and we did not work around that. For a school that is not covered, `search_degree_info` returns "not covered" and the school's website.

### How Chances Are Calculated

All comparisons are on the 0-200 scale (`utils/grades.py`).

1. **School average:** the average of the school grades (0-20), multiplied by 10. A student can give one average for a whole year instead of grades by subject.
2. **Admission grade for one program:** the program's own weights, applied to the school average and to the best exam combination that program accepts (`utils/dges_requirements.py`).
3. **Comparison** with the 2026 first-phase last-placed grade:

| Result | Rule | Colour |
|---|---|---|
| Safe | 10 points or more above the cut-off | green |
| Target | less than 10 above, or up to 10 below | yellow |
| Reach | more than 10 points below | red |

When no exam grades are known, the general admission average is used instead. For a program that is not safe, the function also returns the points missing, the exam average that would reach the cut-off, and what-if scenarios. This is arithmetic on the latest cut-off, not a prediction.

---

## Database Architecture

### Schema Overview

There are 8 tables. Six are in use, and two are left over from Career Corner. Every table except `users` has a `user_id` column, and that id is the student's lowercase email, so email login and Google sign-in lead to the same account. Guests get a random `guest-xxxxxxxx` id and are never written to the database.

The link through `user_id` is kept by our code. There are no foreign keys in the schema.

### Table Definitions

#### **users** (accounts)

| Column | Type | Constraints | Purpose |
|---|---|---|---|
| `id` | INTEGER | PRIMARY KEY | Internal id |
| `username` | TEXT | UNIQUE NOT NULL | Login name (the email for Google accounts) |
| `display_name` | TEXT | NOT NULL | Name shown in the app |
| `email` | TEXT | UNIQUE NOT NULL | Lowercase email |
| `password_hash` | TEXT | NOT NULL | werkzeug hash. Google accounts hold a marker that no password matches |
| `created_at` | TEXT | NOT NULL | Creation time |
| `remember_token` | TEXT | | Not used |

#### **student_profile** (what the assistant knows about the student)

| Column | Type | Constraints | Purpose |
|---|---|---|---|
| `user_id` | TEXT | PRIMARY KEY | The student |
| `data` | TEXT | JSON | Shared details and saved grades |
| `updated_at` | TIMESTAMP | DEFAULT now | Last change |

```json
{
  "about": {"school_year": "12th", "interests": "biology", "preferred_regions": "Porto"},
  "grades_data": {
    "current_year": "12th Grade (In Progress)",
    "grades": {
      "10th": {},
      "11th": {"Biologia e Geologia": 16},
      "12th": {"Matemática A": 15},
      "exams": {"Matemática A (635)": 150},
      "year_averages": {"10th": 14}
    }
  }
}
```

#### **saved_universities** (saved programs)

| Column | Type | Constraints | Purpose |
|---|---|---|---|
| `id` | INTEGER | PRIMARY KEY | Record id |
| `user_id` | TEXT | NOT NULL | The student |
| `institution_name`, `program_name` | TEXT | NOT NULL | The program |
| `location`, `type`, `grade_required` | TEXT | | Region, public or polytechnic, last-placed grade |
| `duration`, `acceptance_rate` | TEXT | | Left over, not filled in |
| `data` | TEXT | NOT NULL, JSON | The full record, including `course_code` |
| `saved_at` | TIMESTAMP | DEFAULT now | Save time |

**Unique constraint:** `(user_id, institution_name, program_name)`, so the same program cannot be saved twice.

#### **professional_reports** (saved quiz results)

The name comes from Career Corner. Today it holds the results of both quizzes.

| Column | Type | Constraints | Purpose |
|---|---|---|---|
| `id` | INTEGER | PRIMARY KEY | Result id |
| `user_id` | TEXT | NOT NULL | The student |
| `report_type` | TEXT | NOT NULL | `career_quiz` or `degree` |
| `title`, `content` | TEXT | NOT NULL | Title and the report in markdown |
| `cv_json` | TEXT | JSON | The result as data: sectors with percentages, or the three degrees and the field |
| `created_at` | TIMESTAMP | DEFAULT now | Save time |

#### **conversations** and **messages** (chat history)

| Table | Columns | Purpose |
|---|---|---|
| `conversations` | `id`, `user_id`, `title`, `created_at`, `updated_at` | One row per chat. The title starts with its topic, for example "Grades" |
| `messages` | `id`, `conversation_id`, `user_id`, `role`, `content`, `created_at` | Every message, in order |

An assistant message also carries, hidden in `content`, a compressed copy of its map results and sources. That is how a reopened chat can show its map again without asking the model.

#### **user_quizzes** and **user_cvs** (left over)

Nothing writes to these tables any more. They stay in the schema so that deleting an account also clears any old rows.

### Database Functions

```python
# universities
save_university(user_id, uni_data)            # True: saved, False: already there, error: raised
get_saved_universities(user_id)
remove_saved_university(user_id, institution_name, program_name)

# quiz results
save_report(user_id, report_type, title, content, cv_data)
load_reports(user_id, report_type)            # newest first
delete_report(report_id, user_id)             # only the student's own

# chats
create_conversation(user_id, title)
add_message(conversation_id, user_id, role, content)
get_conversations(user_id)
get_messages(conversation_id, user_id)
rename_conversation(conversation_id, user_id, title)
delete_conversation(conversation_id, user_id)

# profile and grades
save_student_profile(user_id, data)
load_student_profile(user_id)
```

### Design Patterns

**1. One access layer for two databases.** `utils/db.py` opens Postgres when `DATABASE_URL` is set and SQLite otherwise. The rest of the code writes SQL with `?` placeholders, and the layer translates it for Postgres.

**2. Upsert for the profile.** Each student has one profile row, updated with `ON CONFLICT(user_id) DO UPDATE`.

**3. JSON in a text column.** The grades and profile can gain a field without changing the table (`year_averages` was added this way). The trade-off is that we cannot filter inside the JSON with SQL, which we never need.

**4. Reads that fail are raised.** They raise `DatabaseReadError`. The Saved page then says that the items could not be loaded and that nothing is lost, and a save stops before it can overwrite data. `search_universities` still works, without the student's grade.

**5. Queries are limited to the student.** Reads, updates and deletions of saved items, chats and profiles filter by `user_id`, so an id from somewhere else changes nothing.

**6. Set up once.** The tables are created with `CREATE TABLE IF NOT EXISTS` once per server start, through a cached function in `zapp.py`.

### Performance and Scale

The current indexes are the primary keys and the unique constraints. With many more users, these would be the first additions:

```sql
CREATE INDEX idx_reports_user_type ON professional_reports(user_id, report_type);
CREATE INDEX idx_conversations_user ON conversations(user_id, updated_at DESC);
CREATE INDEX idx_messages_conversation ON messages(conversation_id, id);
```

After that: a connection pool, because each query opens its own connection today, and `JSONB` columns if we ever need to search inside the profile.

---

## File Overview and Responsibilities

| File | Purpose |
|---|---|
| `zapp.py` | **Entry point:** login window, Google sign-in callback, guest mode, menu |
| `styles.py` | **Theme:** colours, fonts, chat bubbles, backgrounds |
| `pages/chat.py` | **Chat page:** messages, attached files, map and program cards, sources, functions used, saving the conversation |
| `pages/saved.py` | **Saved page:** quiz results, universities, grades and chats, with open and remove buttons |
| `pages/privacy.py` | **Privacy page:** what is kept, and "Delete my account and data" |
| `services/chat_engine.py` | **The agent:** `run_turn` (at most 6 rounds) and `GeminiAdapter` |
| `services/chat_functions.py` | **Registry and dispatcher** for the 22 functions |
| `services/grade_functions.py` | Grade functions for the agent |
| `services/university_functions.py` | Search, save, list and remove programs |
| `services/requirement_functions.py` | Requirements for one program, what-if scenarios, safer alternatives |
| `services/quiz_functions.py` | Both quizzes and saving their results |
| `services/profile_functions.py` | What the assistant remembers about the student |
| `services/degree_info_functions.py` | Degree descriptions |
| `services/resource_functions.py` | Exam papers, scholarships, study resources |
| `services/grade_tools.py` | Reading a transcript with Gemini, finding the student's row in a class list, grade ranges |
| `services/gemini_client.py` | Gemini calls outside the chat, structured output, web search, and `ask_models`: retries, time limits and backup models |
| `services/chat_helpers.py` | Source line, functions line, map points, chat titles, follow-up buttons |
| `services/authentication.py` | Accounts, password rules, Google sign-in link |
| `services/langfuse_helper.py` | `get_user_id`: one id per student |
| `services/tracing.py` | Traces, scrambled ids, deletion of traces |
| `config/models.py` | Model names, backup models, time limits, thinking level, temperatures, rounds, retries |
| `config/prompts.py` | Every prompt text |
| `config/schemas.py` | The JSON shape of every structured answer |
| `utils/dges.py` | The programs table and text matching without accents |
| `utils/dges_requirements.py` | Exams, weights, minimums and the admission grade of one program |
| `utils/grades.py` | Scales, averages, comparison with a cut-off |
| `utils/degree_info.py` | BM25 search over the degree pages |
| `utils/database.py`, `utils/db.py` | Tables and queries, and the connection |
| `utils/saved_data.py` | Comparing saved universities with a grade |
| `utils/privacy.py` | Notice texts and account deletion |
| `utils/gemini_key.py` | Finds the Gemini key in the environment or in Streamlit Secrets |
| `scripts/build_dges_universities.py` | Builds the 2025 programs table |
| `scripts/build_degree_info.py` | Collects and verifies degree pages |
| `scripts/run_eval.py` | Runs the evaluation set against the real model |

---

## Data Flow

### One message, step by step

```mermaid
sequenceDiagram
    participant S as Student
    participant P as pages/chat.py
    participant E as chat_engine.run_turn
    participant G as Gemini
    participant D as call_function
    participant T as Function and data
    S->>P: message, with an optional file
    P->>E: history, message, user id, files
    loop at most 6 rounds
        E->>G: system prompt, conversation, 22 declarations
        G-->>E: function call(s) or final text
        E->>D: name and arguments
        D->>T: run with the real user id
        T-->>D: result
        D-->>E: ok and result, or error
    end
    E-->>P: text and list of functions that ran
    P->>S: answer, sources, functions used, map
    P->>P: save the chat if signed in
```

1. `pages/chat.py` passes the message, the earlier turns and any attached files to `run_turn`.
2. `run_turn` adds the system prompt and one line saying whether the student is a guest or signed in. For a signed-in student it also adds the saved profile, which saves one round of asking for it. During a quiz it adds the question that is waiting for an answer, so the model passes the answer to the quiz and does not invent a question.
3. Gemini answers with text or with one or more function calls. Each call goes through the dispatcher and its result goes back to Gemini. This repeats for at most 6 rounds.
4. The page shows the text. The sources come only from functions that ran successfully, and the map is drawn from the structured results, not from the model's text.
5. The chat is stored for a signed-in student.

### Example: one question that chains three functions

*"I have a 14 average and 130 in Matemática A. Can I get into Gestão at ISEG? If not, show me safer options in Lisbon."*

1. `search_universities` finds the program and its code.
2. `check_program_requirements` applies the program's formula, 50% school and 50% exams: an admission grade of 135.0 against a cut-off of 168.6, so it is a reach, 33.6 points short.
3. `find_safer_alternatives` finds similar programs in Lisbon where this student is safe or on target.
4. Gemini explains the result, and the page draws the map.

### Example: the career quiz

1. The student agrees to the quiz. It has 10 questions.
2. Each question has its own theme (`SECTOR_THEMES` in `services/quiz_functions.py`): an invented place, a small object, the weather, and so on.
3. The model sees every earlier question. Our code rejects a draft that reuses a picture from an earlier one (an island, a jar) and asks again. After three rejected drafts a fixed question is used.
4. After the last answer, Gemini writes the report: one to three sectors that add up to 100%.

### Example: the degree quiz

1. The student names a field and agrees to the quiz.
2. Gemini chooses which of the real DGES degree names belong to that field. Our code keeps only names that exist in the table.
3. For each question, Gemini picks a theme that has not been used yet. Our code rejects a repeated theme or a reworded question and asks again.
4. After each answer, Gemini says which degrees no longer fit. Our code always keeps at least 3.
5. After 3 to 12 questions, Gemini picks the best 3 and gives a reason for each. The universities and grades under each degree come from the DGES table.

**Shortcut:** from the second question on, a quiz question is shown exactly as the function returns it (`direct_reply`), with no extra model call to repeat it. This saves about 9 seconds per question.

---

## AI Integration

### Model Settings

| Setting (`config/models.py`) | Value | Used for |
|---|---|---|
| `CHAT_MODEL` | `gemini-3.8-flash` | The agent |
| `GRADES_MODEL` | `gemini-3.8-flash` | Reading transcripts and running the quizzes |
| `SEARCH_MODEL` | `gemini-3.8-flash` | Web search for study resources |
| `MAX_ROUNDS` | 6 | Most model calls for one message |
| `BACKUP_MODELS` | `gemini-3.6-flash` | Asked when the main model does not answer |
| `CHAT_TIMEOUT_MS` | 12 seconds | Time limit for a chat or quiz call |
| `SLOW_TIMEOUT_MS` | 60 seconds | Time limit for reading a file and for the web search |
| `REST_SECONDS` | 300 | How long a model that did not answer is skipped |
| `THINKING_LEVEL` | `low` | How much the model reasons before it answers |
| `MODEL_RETRIES` | 2 | Tries per model call on a temporary server error |

Thinking is set to `low` to keep replies fast. Gemini 3.8 Flash cannot switch it off completely.

### Feature-Level AI Configuration

| Feature | Temp | Answer | Prompt strategy | Rationale |
|---|---|---|---|---|
| **Chat agent** | 0.4 | Text or function calls | Rules for facts, saving, quizzes, scales and tone | Natural conversation, but steady when choosing functions |
| **Grade reading** | 0.1 | `PORTUGUESE_GRADES` | Extract every grade, never guess, read only the student's own row | Numbers must be exact |
| **Career quiz: question** | 0.8 | Text | Abstract, imaginative question on a new theme, with no mention of school or work | Variety matters most |
| **Career quiz: report** | 0.6 | `SECTOR_REPORT` | One to three sectors adding up to 100%, with evidence from the answers | Some interpretation, fixed shape |
| **Degree quiz: candidates** | 0.2 | `DEGREE_CANDIDATES` | Choose from the real list of degree names | A selection task |
| **Degree quiz: question** | 0.6 | `DEGREE_QUESTION` | One unused theme, under 20 words, never names a degree | Varied wording within strict rules |
| **Degree quiz: elimination** | 0.2 | `DEGREE_ELIMINATE` | Name only degrees that clearly do not fit | Consistent decisions |
| **Degree quiz: final three** | 0.3 | `DEGREE_FINAL` | Best three, each with a reason from the answers | Consistent, with readable reasons |
| **Study resources** | default | Text and links | Google Search for free resources | Grounded in search results |
| **Admission grade, chances, search** | no AI | | Python over the DGES tables | A model should not do arithmetic that decides an answer |

### Prompt Organization

Every prompt is in `config/prompts.py`:

| Group | Prompts |
|---|---|
| Chat agent | `OPENING_MESSAGE`, `SYSTEM_PROMPT` |
| Grade reading | `portuguese_grades_prompt` (`INTERNATIONAL_GRADES_PROMPT` is there for a later extension and the chat does not use it) |
| Career quiz | `sector_question_prompt`, `sector_report_prompt` |
| Degree quiz | `degree_candidates_prompt`, `degree_question_prompt`, `degree_eliminate_prompt`, `degree_final_prompt`, `DEGREE_DIMENSIONS` |
| Study resources | `study_resources_prompt` |

The system prompt has four parts: what the model knows (only what functions return), what it can do, how to run a conversation, and style. Its most important rules are to ask at most one question at a time, never start a quiz the student has not chosen, save only after the student agrees, never call an admission guaranteed, and reply in the student's language.

### Common Patterns

**A model call whose answer our code uses:**

```python
answer = _ask(prompts.degree_eliminate_prompt(field, remaining, question, reply),
              prompts.JSON_SYSTEM, "degree_quiz_eliminate", user_id,
              schema=schemas.DEGREE_ELIMINATE)
data = _parse_json(answer)
```

The text comes from `prompts`, the temperature from `models.TEMPERATURES["degree_quiz_eliminate"]`, and the shape from `schemas`. The names in the answer are then checked against the real list before they are used.

**Time limit and backup models:**

```python
model, response = ask_models(CHAT_MODEL, lambda name: client.models.generate_content(
    model=name, contents=contents, config=config))
```

`ask_models` calls the main model and then the backups, until one answers, and returns the name of the model that did.

---

## Error Handling

| What fails | What happens |
|---|---|
| Gemini returns 500 or 503 | The call is tried once more after 2 seconds. This is safe, because a model call changes nothing |
| A model still fails, is retired (404), is over its quota (429), or passes its time limit | The next model in `BACKUP_MODELS` is asked. The one that failed is skipped for 5 minutes and then tried again. The trace shows which model answered |
| Every model fails | The student sees "I couldn't reach the AI just now", and the trace ends as `error` |
| A function raises an error | The model receives `ok: false` with the message and explains it |
| The model keeps calling functions for 6 rounds | The student is asked to try again in smaller steps, and the trace ends as `round_limit` |
| The model cannot write a career quiz question, or keeps repeating an earlier one | A fixed question is used |
| No new degree quiz question is left | The quiz ends with results instead of repeating a theme |
| Saved data cannot be read | An error message. Nothing is overwritten |
| Langfuse fails, is slow or has no keys | The reply waits at most 1 second for the trace to be sent. The rest is sent in the background |

---

## Multimodal Processing

### Grades from a File

**Capability:** the student attaches one or more screenshots or PDFs. Gemini reads them, the student checks the result, and only then is anything calculated or saved.

1. **Input:** PNG, JPG or PDF, sent directly to Gemini. No OCR library is needed.
2. **Extraction (temperature 0.1):** subjects and grades come back in the `PORTUGUESE_GRADES` schema, and so does an overall average for a school year when the document shows one. The school year and track are returned only when the document shows them.
3. **Class lists:** if the file lists many students, the model reads only one row, chosen by name or by line number. For a name, `names_match` checks in code that the row belongs to that student, and refuses another student's row.
4. **Validation:** grades outside 0-20 (school) or 0-200 (exams) are skipped and reported.
5. **Check:** the agent shows what was read and asks the student to confirm it.

**Limits:** counting lines in a photo of a list without names can go wrong, so the row that was read is always shown. Transcripts from other countries are not supported.

---

## Observability & Monitoring

### Langfuse Integration

Every student message produces one trace, `chat_turn`, with a generation for each model call and a span for each function call.

| Recorded | Detail |
|---|---|
| Model calls | Model that answered, input, output, tokens, time, errors |
| Function calls | Name, arguments, result, time, errors |
| The whole request | Conversation id, prompt version, functions that ran and failed, and how it ended: `answered`, `round_limit` or `error` |
| The student | A scrambled id (`u_` and part of a SHA-256 of the email). Guests have no id |

**Prompts and answers are recorded in full,** because a bad answer cannot be debugged without them. The attached file itself is not sent to Langfuse, only what the model read from it.

**Retention:** the free plan shows the last 30 days of traces. It does not delete them automatically, so they are kept until deleted. A student's traces are deleted together with the account.

Every tracing call is guarded, so a problem with Langfuse never changes or repeats an answer.


### Problems we found and what we changed

| Problem | How we found it | What changed |
|---|---|---|
| Each quiz question cost a second model call that only repeated it | Traces | `direct_reply` shows the question directly, about 9 seconds faster |
| A tracing error could make the same model call run twice | Testing | Tracing is guarded and never repeats a call |
| A student with "Matemática A" was treated as missing the exam "Matemática" | Testing | Exam names are matched in `utils/dges_requirements.py`, with a test |
| The degree quiz circled around the same theme | Testing | A fixed list of themes, each used once |
| A Portuguese answer to an English question, and a wrongly labelled year | Evaluation set | Two rules in the system prompt |
| A yearly average was not saved, because it was not by subject | Testing | Year averages are accepted and counted |
| A failed database read could overwrite saved grades | Code review | `DatabaseReadError` stops the save |
| Short school names ("NOVA FCT", "ISEG") were not recognised, so the map offered the degree at every university | Testing the deployed app | A list of short names in `services/university_functions.py` |
| The Saved page showed an error after a restart until someone used the chat | Testing the deployed app | The dispatcher loads the functions when they are needed |
| Gemini was overloaded (errors 503 and 504) and replies took minutes | Application log | Time limits and a fixed list of backup models |

---

## Privacy and Security

- **AI disclosure (EU AI Act, Article 50):** the login window, the chat page and the opening message say that the student is talking to an AI system that can make mistakes.
- **What is stored:** account details, what the student saves or tells the assistant, and the chat history. Nothing is stored in our database for guests.
- **Who else processes the data:** Google Gemini (messages and attached files), Langfuse Cloud EU (traces), and Neon and Streamlit (hosting).
- **Right to deletion (GDPR):** "Delete my account and data" removes the student's rows from every table, then asks Langfuse to delete the traces. The student has to type DELETE first.
- **Passwords:** at least 8 characters, stored as werkzeug hashes. A Google account has no password, so the email form cannot open it.
- **Secrets:** only in `.env` or Streamlit Secrets, never in the repository.

---

## Evaluation and Tests

**Tests.** 187 `pytest` tests run offline, without a key, in a few seconds. A fake model replaces Gemini. They cover the grade maths, every group of functions, the agent loop, the dispatcher's rules, accounts, database failures, retries, tracing, account deletion and the data files.

**Evaluation set.** `data/eval_set.json` has 30 questions with answers worked out from the DGES data. They cover cut-offs, trends, requirements, chances, search by city, degree descriptions, alternatives, and questions the assistant should refuse. Each has checks for what the answer must contain, what it must not contain, and which functions must run. `scripts/run_eval.py` scores them against the real model and is meant to be run after every change to a prompt or a model. In the first run, done by hand before the script existed, 28 of 30 were correct, and the two misses were fixed. A second run on the deployed app, on 31 December 2026, gave 29 of 30. The miss was a request for safer options with only one overall grade. It was fixed and passed when asked again.

**Real students.** Five secondary-school students, one in 11th grade and four in 12th, tried the app, and everything they tried worked.

---

## Deployment

### Platform: Streamlit Community Cloud

It is free, supports Streamlit natively, stores secrets, and redeploys after every commit to `main`. The entry file is `okaynowwhat/zapp.py`, and the packages come from `requirements.txt` at the root of the repository.

**Trade-offs:** there is no staging copy, so `main` is production. The app sleeps when nobody uses it.

### Environment Variables

| Variable | Required | Purpose |
|---|---|---|
| `GEMINI_API_KEY` | yes | Gemini access (`GOOGLE_API_KEY` also works) |
| `DATABASE_URL` | no | Neon Postgres. Without it, a local SQLite file is used |
| `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY` | no | Tracing. The secret key needs permission to delete traces |
| `LANGFUSE_HOST` | no | `https://cloud.langfuse.com` (EU) |
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | no | Google sign-in |
| `REDIRECT_URI` | no | The address of the app, for Google sign-in |

---

## Known Limits

- **Reply time:** a median of 13.6 seconds over 22 test turns, because model calls run one after the other. The study-resources search is slower. On 1 January 2027, while Gemini was overloaded, 21 of 23 replies took 11 to 22 seconds and two took 38 and 45.
- **Coverage:** only Portugal and only the first phase of the national contest. Degree descriptions cover three universities.
- **Map:** positions are per town, not per building.
- **Alternatives:** "similar" means the same DGES field or a similar name, so some suggestions are loose matches.
- **Backup models:** they keep the app working, but their wording can be weaker than the main model's.
- **Email:** addresses typed at registration are not verified. Google sign-in verifies them.
- **Data scripts:** the script that collected the requirements table is not in the repository.

---

## Future Enhancements

1. **Faster replies:** stream the text and run independent function calls in parallel.
2. **Semantic search:** compare embeddings with BM25 on real questions, and switch only if they find the right page clearly more often.
3. **More universities** with degree descriptions.
4. **More years of cut-offs,** for a trend based on more than two years.
5. **International students,** which needs different data and rules.
6. **Email verification** at registration.

---

End of Architecture Documentation
