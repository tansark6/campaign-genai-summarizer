"""
utils/llm_summary.py
----------------------
Phase 2: builds the structured prompt sent to the LLM in Phase 3.

The prompt has four distinct parts, each with one job:
  1. Persona       - sets tone
  2. Constraints    - sets the hard boundary (no invented numbers)
  3. Verified data  - the only facts the LLM is allowed to reference
  4. Output format  - controls structure and length

The LLM is never asked to calculate anything - every number it
sees here was already computed and verified in data_processing.py.
"""

from pathlib import Path
import sys
import os
import time
import pandas as pd
from dotenv import load_dotenv
from google import genai


def build_prompt(metrics: dict) -> str:
    """Builds the full prompt text from a verified metrics dictionary.
    Returns plain text ready to send to the LLM API in Phase 3."""

    has_cost = "best_ratio" in metrics

    # --- Part 1: Persona ---
    persona = (
        "You are a marketing analytics reporting assistant. You write "
        "clear, professional executive summaries for non-technical "
        "marketing leadership."
    )

    # --- Part 2: Hard constraints ---
    constraints = (
        "You must use ONLY the numbers provided below. Do not calculate "
        "any new statistics. Do not estimate, round differently, or "
        "introduce any figure not explicitly given to you. If you are "
        "unsure how to phrase something without inventing a number, "
        "omit that sentence rather than guess."
    )

    # --- Part 3: Verified data, rendered as plain text ---
    data_lines = [
        f"Total categories analyzed: {metrics['total_categories']}",
        f"Total records analyzed: {metrics['total_records']}",
    ]

    if has_cost:
        data_lines.append(
            f"Best-performing category: {metrics['best_category']}, "
            f"value:cost ratio = {metrics['best_ratio']}x"
        )
        data_lines.append(
            f"Worst-performing category: {metrics['worst_category']}, "
            f"value:cost ratio = {metrics['worst_ratio']}x"
        )
        data_lines.append(
            "(Note: a ratio value represents the average value returned per "
            "single unit of cost - for example, a ratio of 10 would mean "
            "approximately 10 units of value generated for every 1 unit of "
            "cost spent. You may rephrase this relationship in your own "
            "words, as long as the underlying number stays exactly the same.)"
        )
    else:
        data_lines.append(
            f"Best-performing category: {metrics['best_category']}, "
            f"average value: {metrics['best_avg_value']}"
        )
        data_lines.append(
            f"Worst-performing category: {metrics['worst_category']}, "
            f"average value: {metrics['worst_avg_value']}"
        )

    data_lines.append("Full breakdown by category:")
    for row in metrics["summary_table"]:
        category = row.get("category")
        avg_value = row.get("avg_value")
        line = f"  - {category}: avg value = {round(avg_value, 2) if avg_value is not None else 'N/A'}"
        if has_cost and row.get("cost") is not None:
            line += f", cost = {round(row['cost'], 2)}, ratio = {row.get('ratio')}x"
        if row.get("count") is not None:
            line += f", count = {row['count']}"
        data_lines.append(line)

    data_section = "Here is the verified data for this report:\n" + "\n".join(data_lines)

    # --- Part 4: Output format instructions ---
    format_instructions = (
        "Write a 3-paragraph executive summary in a natural, engaging "
        "style - as if a sharp marketing analyst is briefing their manager, "
        "not reading out a data table. Vary your sentence structure.\n\n"
        "Use the exact phrase \"value:cost ratio\" AT MOST ONCE in the "
        "entire summary. Express the same idea other times in plain "
        "language instead (e.g. \"returns nearly ₹120 for every ₹1 spent\", "
        "\"delivers far more value relative to its cost\").\n\n"
        "Structure:\n"
        "1. A one-sentence headline finding.\n"
        "2. Supporting detail - focus on the best and worst performers; "
        "you do not need to list every single category's number.\n"
        "3. One clear, actionable recommendation.\n\n"
        "Keep it under 180 words. Avoid jargon - assume the reader is a "
        "marketing manager, not a data scientist.\n\n"
        "Example of the TONE to aim for (style only - these are made-up "
        "placeholder numbers, do not reuse them): \"Referral marketing is "
        "quietly outperforming every other acquisition channel, delivering "
        "dramatically more value for the money spent than channels like "
        "Paid Search or Social, which barely break even on cost.\""
    )

    return "\n\n".join([persona, constraints, data_section, format_instructions])


def generate_summary(prompt: str, api_key: str = None, model: str = "gemini-2.5-flash", max_retries: int = 4) -> str:
    """Sends the prompt to Gemini and returns the generated summary text.

    Loads GEMINI_API_KEY from the project's .env file automatically if
    no api_key is passed directly - this is how app.py calls it.

    Automatically retries on transient errors (503 'high demand', 429
    rate limit) with exponential backoff (2s, 4s, 8s) before giving up -
    these are temporary server-side conditions, not real failures. Note:
    Google's own SDK already retries internally before raising this
    error to us at all, so by the time we see it, it has already failed
    multiple times - these outer retries are a second, longer-spaced
    layer on top of that for genuinely sustained overload periods.
    """
    if api_key is None:
        load_dotenv()
        api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError(
            "No Gemini API key found. Create a .env file in the project "
            "root (not inside utils/) with a line: GEMINI_API_KEY=your_key_here"
        )

    client = genai.Client(api_key=api_key)

    last_error = None
    for attempt in range(max_retries):
        try:
            response = client.models.generate_content(model=model, contents=prompt)
            return response.text
        except Exception as e:
            last_error = e
            error_str = str(e)
            is_transient = "503" in error_str or "UNAVAILABLE" in error_str or "429" in error_str
            if is_transient and attempt < max_retries - 1:
                wait_time = 2 ** (attempt + 1)  # 2s, then 4s, then 8s
                time.sleep(wait_time)
                continue
            raise

    raise last_error


# ----------------------------------------------------------------
# SELF-TEST: build a prompt from the Phase 1 sample data and print it
# ----------------------------------------------------------------
if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from data_processing import suggest_column_mapping, compute_verified_metrics

    script_dir = Path(__file__).resolve().parent
    sample_path = script_dir.parent / "data" / "sample" / "channel_cac_summary.csv"

    df = pd.read_csv(sample_path)
    mapping = suggest_column_mapping(df)
    metrics = compute_verified_metrics(df, **mapping)

    prompt = build_prompt(metrics)
    print("=== GENERATED PROMPT ===\n")
    print(prompt)
    print(f"\n=== Prompt length: {len(prompt)} characters ===\n")

    print("=== ATTEMPTING LIVE GEMINI API CALL ===")
    try:
        summary = generate_summary(prompt)
        print("\nGenerated summary:\n")
        print(summary)
    except ValueError as e:
        print(f"\nSkipped: {e}")