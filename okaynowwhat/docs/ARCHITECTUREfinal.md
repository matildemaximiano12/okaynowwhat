# Okay, now what? - Architecture Documentation

---

## Problem Statement & Project Overview

"Okay, now what?" is an AI study advisor for students in Portugal who are finishing secondary school and do not know what to study, or where. They have more than a thousand degree programs to choose from. Cut-off grades, entrance exams, weightings and locations sit on different websites, vocational tests ask generic questions with no link to real programs, and general chatbots can invent grades.

The application puts all of this in one conversation. The student writes in Portuguese or English, and a Gemini model decides which of 22 Python functions to call: two optional quizzes, a university search with a map, grade reading from a screenshot or PDF, an admission-grade calculator, a chances check that uses each program's own exams and weights, safer alternatives, degree descriptions, study resources and saving.

**The central rule of the design:** the model does not know any Portuguese admission facts. It decides what to ask for and how to say it. Code and official DGES data decide the numbers.
