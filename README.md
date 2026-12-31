# Okay, now what?

An AI study advisor that helps students in Portugal decide what to study after secondary school, and where.

## Overview

Choosing a degree in Portugal means reading cut-off grades, entrance exams and weightings across hundreds of programs on the DGES site. Many students do not know where to start, and a wrong guess about their chances costs them a year.

"Okay, now what?" is a student-only chat. A student writes in Portuguese or English. The assistant looks up the official DGES data (last-placed grades, entrance exams, weightings, minimum grades), works out the student's admission grade, shows how their chances look for each program (safe, target or reach), suggests safer alternatives, and shows programs on a map. For a few universities it also explains what a degree is about, using the university's own page.

The model does not know any Portuguese admission facts itself. It calls 22 Python functions, and those functions read the official data. Every answer is built from what the functions return.

**Live application:** https://okwhatnowtesting1.streamlit.app/

This is the capstone project of the NOVA IMS Data Science programme. It started as "Career Corner" and is now a student-only chat.

## Features

- **Cut-offs and trends:** the 2026 first-phase last-placed grade (0-200 and 0-20) for any program, and the change since 2025.
- **Entry requirements:** the exam options, the formula (for example 50% school average, 50% exams) and the minimum grades.
- **Admission grade and chances:** the app works out the student's admission grade and compares it with the cut-off: green (safe), yellow (target) or red (reach), with the points short or above. For a reach it adds what-if scenarios.
- **Safer alternatives:** similar programs where the student is safe or on target, worked out with each program's own exams and weights.
- **Map:** programs shown on a map. It stays closed behind a "Show on map" button unless the student asks to see it.
- **Degree descriptions:** a summary of the degree page of ULisboa, NOVA FCT or UPorto, with the source link. For other universities the app says it has no description and gives the school's website.
- **Two optional quizzes:** a 10-question career discovery quiz (sector matches in percent) and a degree quiz of 3 to 12 questions that ends with the top 3 degrees in a field and where each is taught. They only start when the student says yes.
- **Grades from a file:** a student can attach one or more screenshots or PDFs of their grades with the "+" in the chat box. The app reads them (including a chosen row of a class results list), asks the student to check, and only then calculates.
- **Saving:** logged-in students can save grades, quiz results, universities and a profile. Guests can chat but nothing is saved.
- **What makes it different:** answers come only from the official data and tools, never from the model's memory. The app declines requests outside studies and careers, and it will not predict next year's cut-off. A student can delete their account and data from the Privacy page.

## Tech Stack

**Backend:**
- Python 3.11 to 3.13
- Google Gemini API (`gemini-3.8-flash`) through the `google-genai` SDK
- pandas for the DGES tables

**Frontend:**
- Streamlit (chat page, saved items page, privacy page)
- Folium for the map

**Database:**
- Neon Postgres when `DATABASE_URL` is set, otherwise a local SQLite file
- Official DGES data kept in CSV and JSON files in `data/`

**AI/ML:**
- Gemini function calling: a registry of 22 functions the model can call, with at most 6 rounds per message
- Structured output (JSON schemas) for reading grade files and for quiz steps
- Langfuse Cloud (EU) for observability: one trace per message, each model call and each function call
- An evaluation set of 30 questions (`scripts/run_eval.py`)
