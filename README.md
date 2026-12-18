# JLPT Master AI

An AI-powered single-page web application and Python PDF-extraction pipeline designed to turn multi-year JLPT exam PDFs into interactive, randomized mock tests with detailed Gemini-powered explanations.

## Features

- **Automated PDF-to-JSON Pipeline:** Python scripts (`extract_jlpt.py`, `extract_jlpt_pro.py`, `extract_n3.py`) that scan multiple folders of JLPT exam and answer-key PDFs and convert them into structured JSON question banks using the Gemini API.
- **Interactive Web App:** Single-page web interface supporting custom JSON bank imports, randomized question and answer shuffling, automatic grading, and answer review.
- **AI-Powered Explanations:** Integrates Gemini API to generate detailed breakdowns for:
  - **Vocabulary:** Meanings and Sino-Vietnamese (Hán Việt) readings.
  - **Grammar:** Structure, usage nuances, and contextual examples.
  - **Reading Comprehension:** Passage analysis and reasoning behind the correct choice.
- **Multi-Level Support:** Flexible classification across JLPT levels and question categories (Vocabulary, Grammar, Reading).
- **Progress Preservation:** Ability to import new JSON question banks while keeping previously answered questions and saved AI explanations.

## Tech Stack

- **Frontend:** HTML, CSS, JavaScript (Single-Page Web App)
- **Data Pipeline:** Python
- **AI Integration:** Google Gemini API (`google-genai`)
- **Data Format:** JSON

## Project Structure

```text
jlpt-master-ai/
├── index.html            # Main single-page web application
├── extract_jlpt.py       # Base PDF-to-JSON extraction script
├── extract_jlpt_pro.py   # Enhanced extraction pipeline
├── extract_n3.py         # N3-focused extraction script
└── README.md             # Project documentation
