"""
utils/validation.py
---------------------
Phase 4: scans the LLM-generated summary text for every number it
mentions, and checks each one against the verified metrics
dictionary from Phase 1. Anything that doesn't trace back to a
verified number gets flagged - not auto-rejected, just surfaced
for quick review before the report is considered final.
"""

import re


def extract_numbers(text: str) -> list:
    """Pulls every number-like token out of a block of text.
    Handles currency symbols, commas, percentages, and 'x' multipliers
    (e.g. Rs 11,952, 8.2%, 119.5x) since digits are matched regardless
    of surrounding symbols."""
    pattern = r"[\d,]+\.?\d*"
    matches = re.findall(pattern, text)
    numbers = []
    for m in matches:
        cleaned = m.replace(",", "")
        if not cleaned or cleaned == ".":
            continue
        try:
            numbers.append(float(cleaned))
        except ValueError:
            continue
    return numbers


def build_allowed_numbers(metrics: dict) -> list:
    """Collects every number that was actually given to the LLM in
    the prompt - this is the 'ground truth' set everything gets
    checked against."""
    allowed = []

    for key in ["total_categories", "total_records", "best_avg_value",
                "worst_avg_value", "best_ratio", "worst_ratio"]:
        if key in metrics and metrics[key] is not None:
            allowed.append(float(metrics[key]))

    for row in metrics.get("summary_table", []):
        for field in ["avg_value", "cost", "ratio", "count"]:
            value = row.get(field)
            if value is not None:
                try:
                    allowed.append(float(value))
                except (TypeError, ValueError):
                    continue

    return allowed


def is_within_tolerance(number: float, allowed_numbers: list, rel_tol: float = 0.02, abs_tol: float = 1.0) -> bool:
    """Checks if a number is 'close enough' to any allowed number -
    accounts for the LLM rounding differently (e.g. writing 14073
    instead of 14072.77, or 8% instead of 8.2%)."""
    for allowed in allowed_numbers:
        tolerance = max(abs_tol, rel_tol * abs(allowed))
        if abs(number - allowed) <= tolerance:
            return True
    return False


def validate_summary(summary_text: str, metrics: dict) -> dict:
    """Returns a report of which numbers in the summary are verified
    vs unverified (don't trace back to the provided data)."""
    found_numbers = extract_numbers(summary_text)
    allowed_numbers = build_allowed_numbers(metrics)

    verified = []
    unverified = []

    for num in found_numbers:
        if is_within_tolerance(num, allowed_numbers):
            verified.append(num)
        else:
            unverified.append(num)

    return {
        "verified_numbers": verified,
        "unverified_numbers": sorted(set(unverified)),
        "all_numbers_verified": len(unverified) == 0,
    }


# ----------------------------------------------------------------
# SELF-TEST: uses the user's actual live summary from earlier, with
# one extra sentence injected containing a fake "50x industry
# benchmark" number that was NEVER in the verified data - this
# proves the validator actually catches something, since the real
# output so far has been fully accurate.
# ----------------------------------------------------------------
if __name__ == "__main__":
    sample_summary = (
        "Referral marketing significantly outperforms other categories, "
        "demonstrating the highest value:cost ratio. Across the 5 categories "
        "and 5 records analyzed, Referral emerged as the best performer with "
        "a value:cost ratio of 119.3x, generated from an average value of "
        "11927.5 and a cost of 100. In contrast, Social was the worst-performing "
        "category, showing a 3.3x value:cost ratio from an average value of "
        "2328.59 and a cost of 700. Other categories included Organic at 29.8x, "
        "Email at 11.7x, and Paid Search at 3.6x. Based on these findings, it is "
        "recommended to shift focus toward Referral, noting this still falls "
        "short of a typical industry benchmark of 50x for top performers."
    )

    sample_metrics = {
        "total_categories": 5,
        "total_records": 5,
        "best_avg_value": 11927.5,
        "worst_avg_value": 2328.59,
        "best_ratio": 119.3,
        "worst_ratio": 3.3,
        "summary_table": [
            {"category": "Referral", "avg_value": 11927.5, "cost": 100, "ratio": 119.3, "count": None},
            {"category": "Organic", "avg_value": 4472.2, "cost": 150, "ratio": 29.8, "count": None},
            {"category": "Email", "avg_value": 4084.36, "cost": 350, "ratio": 11.7, "count": None},
            {"category": "Paid Search", "avg_value": 3453.27, "cost": 950, "ratio": 3.6, "count": None},
            {"category": "Social", "avg_value": 2328.59, "cost": 700, "ratio": 3.3, "count": None},
        ],
    }

    result = validate_summary(sample_summary, sample_metrics)
    print("Verified numbers found:", result["verified_numbers"])
    print("Unverified numbers found:", result["unverified_numbers"])
    print("All numbers verified?", result["all_numbers_verified"])
    print("\n(The '50.0' in unverified is the deliberately injected fake")
    print(" 'industry benchmark' sentence - this proves the validator works.)")