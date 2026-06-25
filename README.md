# 📝 Campaign Reporting Summarizer (GenAI)

An AI-powered Streamlit app that turns raw marketing campaign data into a polished, plain-English executive summary — using a large language model that is structurally prevented from hallucinating numbers, since every figure it reports is verified against Python-calculated ground truth before it's ever shown to a user.

🔗 **Live Demo:** [campaign-genai-summarizer-tansark.streamlit.app](https://campaign-genai-summarizer-tansark.streamlit.app/)
🔗 **GitHub Repo:** [github.com/tansark6/campaign-genai-summarizer](https://github.com/tansark6/campaign-genai-summarizer)

---

## Overview

Marketing analysts spend significant time each month manually writing performance reports for leadership — translating raw channel/campaign numbers into a clear, readable narrative. This project automates that specific task: upload campaign performance data, and it generates a polished executive summary in seconds, while guaranteeing every number in the output is verifiably correct.

---

## The Core Design Principle: the LLM Never Calculates Anything

The central engineering decision in this project is that the language model is **never asked to do math or recall a number from memory** — it is only asked to *narrate* numbers that were already computed and verified by Python beforehand. This eliminates hallucination risk by construction, rather than relying on the model to simply "behave."

This matters because it's the difference between "I used an LLM" and "I designed a system where an LLM's output can be trusted" — the latter is the actual engineering problem worth solving in any real GenAI application that touches business numbers.

---

## Features

- 📁 **Flexible data ingestion** — accepts any campaign CSV, not just one fixed schema
- 🎯 **Smart column mapping** — auto-suggests which columns are category / value / cost based on keyword matching, but always user-overridable via dropdowns
- 🔢 **Verified-first calculation** — every number that could appear in the report is computed and locked in by pandas *before* the LLM is ever called
- 🤖 **AI-generated narrative** — Google Gemini API turns the verified numbers into a structured, readable 3-paragraph executive summary
- ✅ **Automated fact-checking** — every number the AI mentions is extracted and cross-checked against the verified data after generation, with flags raised for anything that doesn't match
- 🔁 **Resilient API calls** — automatic retry with exponential backoff for transient errors

---

## Architecture

**1. Data ingestion & column mapping**
Accepts any campaign CSV. Column roles (category / value / cost) are auto-suggested by keyword-matching column names, but always user-overridable via dropdowns, so the tool isn't hardcoded to one dataset's schema. Automatically detects and handles both pre-aggregated data (one row per category) and raw record-level data (many rows per category), aggregating the latter on the fly.

**2. Verified metrics calculation**
pandas computes every figure that will appear in the final report (best/worst performing category, value:cost ratios, full per-category breakdown) *before* any LLM is involved. This dictionary of verified numbers is the single source of truth for the rest of the pipeline.

**3. Structured prompt engineering**
The prompt sent to the LLM has four distinct parts: a persona instruction, an explicit hard constraint ("use ONLY the numbers provided, do not invent or estimate any figure"), the verified data itself, and output format instructions (3-paragraph structure, word limit, tone guidance). Iterating on the tone instructions specifically reduced repetitive jargon (e.g. capping a clinical phrase to one use) without sacrificing accuracy.

**4. LLM generation**
Calls Google's Gemini API (`gemini-2.5-flash`, free tier) with the structured prompt. Includes automatic retry with exponential backoff for transient server errors (503/429), added after encountering real "high demand" errors from the free-tier endpoint during testing.

**5. Automated validation**
After generation, every number mentioned in the AI's output is extracted and cross-checked against the verified metrics dictionary, with tolerance for reasonable rounding. Any number that doesn't trace back to the source data is flagged for review rather than silently trusted. Tested against both a clean real output (zero flags) and a deliberately injected fake statistic (correctly flagged).

**6. Interface & deployment**
Wrapped in a Streamlit app with file upload, column-mapping controls, and a one-click "Generate Report" button. Deployed publicly on Streamlit Community Cloud, with API key secrets handled via Streamlit's secrets manager in production and a local `.env` file in development, using the same application code for both.

---

## Tech Stack

Python, Streamlit, Google Gemini API (`google-genai` SDK), pandas, python-dotenv

---

## Repository Structure

```
campaign-genai-summarizer/
├── data/
│   └── sample/              # bundled example dataset
├── utils/
│   ├── data_processing.py   # column mapping + verified metric calculation
│   ├── llm_summary.py       # prompt construction + Gemini API call with retry
│   └── validation.py        # number cross-check against verified data
├── app.py                   # Streamlit interface
├── requirements.txt
└── README.md
```

---

## Running Locally

```bash
git clone https://github.com/tansark6/campaign-genai-summarizer.git
cd campaign-genai-summarizer

conda create -n genai-project python=3.11
conda activate genai-project
pip install -r requirements.txt

# Add your Gemini API key to a local .env file:
# GEMINI_API_KEY=your_key_here

streamlit run app.py
```

---

## Limitations

- Free-tier API access can experience transient unavailability under high demand; retry logic mitigates but does not eliminate this.
- Validation checks numerical accuracy specifically; it does not evaluate whether the AI's qualitative interpretation or recommendation is sound.
- Column auto-detection relies on keyword matching in column names; highly unconventional naming may require manual mapping.

---

## Future Improvements

- Extend validation to flag not just incorrect numbers, but unsupported qualitative claims (e.g. causal language not backed by the data)
- Add support for multi-period comparisons (month-over-month, campaign-over-campaign) in a single report
- Allow report tone/length to be user-configurable rather than fixed

---

## Author

Built as part of a data analytics portfolio targeting marketing analytics and GenAI-adjacent reporting roles.
