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
import pandas as pd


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
        "Write a 3-paragraph executive summary:\n"
        "1. A one-sentence headline finding.\n"
        "2. Supporting detail using the specific numbers above.\n"
        "3. One clear, actionable recommendation.\n"
        "Keep it under 200 words. Avoid jargon - assume the reader is a "
        "marketing manager, not a data scientist."
    )

    return "\n\n".join([persona, constraints, data_section, format_instructions])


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
    print(f"\n=== Prompt length: {len(prompt)} characters ===")