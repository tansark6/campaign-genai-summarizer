# Campaign Reporting Summarizer (GenAI)

## Business Problem
Marketing analysts spend significant time each month manually writing performance reports for leadership — translating raw channel/campaign numbers into a clear, readable narrative. This project automates that specific task: it takes campaign performance data and generates a polished, plain-English executive summary using a large language model, while guaranteeing every number in the output is verifiably correct.

## Live Demo
**[https://campaign-genai-summarizer-tansark.streamlit.app/]**

Upload any campaign CSV with a category, value, and (optionally) cost column, or use the bundled example dataset to see it work immediately.

## The Core Design Principle: the LLM Never Calculates Anything
The central engineering decision in this project is that the language model is never asked to do math or recall a number from memory — it is only asked to *narrate* numbers that were already computed and verified by Python beforehand. This eliminates hallucination risk by construction, rather than relying on the model to simply "behave."

## Architecture

**1. Data ingestion & column mapping** — accepts any campaign CSV. Column roles (category / value / cost) are auto-suggested by keyword-matching column names, but always user-overridable via dropdowns, so the tool isn't hardcoded to one dataset's schema. Automatically detects and handles both pre-aggregated data (one row per category) and raw record-level data (many rows per category), aggregating the latter on the fly.

**2. Verified metrics calculation** — pandas computes every figure that will appear in the final report (best/worst performing category, value:cost ratios, full per-category breakdown) *before* any LLM is involved. This dictionary of verified numbers is the single source of truth for the rest of the pipeline.

**3. Structured prompt engineering** — the prompt sent to the LLM has four distinct parts: a persona instruction, an explicit hard constraint ("use ONLY the numbers provided, do not invent or estimate any figure"), the verified data itself, and output format instructions (3-paragraph structure, word limit, tone guidance). Iterating on the tone instructions specifically reduced repetitive jargon (e.g. capping a clinical phrase to one use) without sacrificing accuracy.

**4. LLM generation** — calls Google's Gemini API (`gemini-2.5-flash`, free tier) with the structured prompt. Includes automatic retry with exponential backoff for transient server errors (503/429), added after encountering real "high demand" errors from the free-tier endpoint during testing.

**5. Automated validation** — after generation, every number mentioned in the AI's output is extracted and cross-checked against the verified metrics dictionary, with tolerance for reasonable rounding. Any number that doesn't trace back to the source data is flagged for review rather than silently trusted. Tested against both a clean real output (zero flags) and a deliberately injected fake statistic (correctly flagged).

**6. Interface & deployment** — wrapped in a Streamlit app with file upload, column-mapping controls, and a one-click "Generate Report" button. Deployed publicly on Streamlit Community Cloud, with API key secrets handled via Streamlit's secrets manager in production and a local `.env` file in development, using the same application code for both.

## Tech Stack
Python, Streamlit, Google Gemini API (`google-genai` SDK), pandas, python-dotenv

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

## Limitations
- Free-tier API access can experience transient unavailability under high demand; retry logic mitigates but does not eliminate this.
- Validation checks numerical accuracy specifically; it does not evaluate whether the AI's qualitative interpretation or recommendation is sound.
- Column auto-detection relies on keyword matching in column names; highly unconventional naming may require manual mapping.