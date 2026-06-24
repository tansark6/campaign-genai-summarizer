"""
utils/data_processing.py
--------------------------
Phase 1: loads ANY campaign CSV, suggests which columns play which
role (category / value / cost), and computes a small dictionary of
verified metrics - the ONLY numbers the LLM will be allowed to
reference later (Phase 2/3).

Handles two shapes of input automatically:
  - Already aggregated (one row per category, e.g. channel_cac_summary.csv)
  - Raw/record-level (many rows per category, e.g. one row per customer)
"""

import pandas as pd

CATEGORY_KEYWORDS = ["channel", "source", "campaign", "category"]
VALUE_KEYWORDS = ["value", "revenue", "clv", "spend", "amount", "sales"]
COST_KEYWORDS = ["cost", "cac", "budget"]


def suggest_column_mapping(df: pd.DataFrame) -> dict:
    """Best-guess column roles based on column name keywords.
    This is a convenience default for the UI dropdowns - the user
    can always override it, so it never 'breaks' on an unusual file."""
    columns = df.columns.tolist()

    def find_match(keywords, exclude=None):
        exclude = exclude or []
        for col in columns:
            if col in exclude:
                continue
            col_lower = col.lower()
            if any(kw in col_lower for kw in keywords):
                return col
        return None

    category_col = find_match(CATEGORY_KEYWORDS)
    value_col = find_match(VALUE_KEYWORDS, exclude=[category_col])
    cost_col = find_match(COST_KEYWORDS, exclude=[category_col, value_col])

    return {"category_col": category_col, "value_col": value_col, "cost_col": cost_col}


def clean_numeric_column(series: pd.Series) -> pd.Series:
    """Cleans a column that may contain currency-formatted strings
    (e.g. '$5,001.22', 'Rs 1,234') into proper floats. Strips
    everything except digits, decimal points, and minus signs.
    Leaves already-numeric columns untouched."""
    if pd.api.types.is_numeric_dtype(series):
        return series
    cleaned = series.astype(str).str.replace(r"[^\d.\-]", "", regex=True)
    return pd.to_numeric(cleaned, errors="coerce")


def clean_category_column(series: pd.Series) -> pd.Series:
    """Normalizes category text - strips stray whitespace and fixes
    inconsistent capitalization (e.g. 'organic search', ' Organic Search ',
    'Organic search' all become 'Organic Search') so they group together
    correctly instead of being treated as separate categories."""
    return series.astype(str).str.strip().str.title()


def compute_verified_metrics(df: pd.DataFrame, category_col: str, value_col: str, cost_col: str = None) -> dict:
    """Computes the verified, LLM-safe metrics dictionary.
    Every number here is calculated by pandas - never by the LLM."""

    df = df.copy()

    # Drop rows with a missing category - they can't be grouped anywhere
    rows_before = len(df)
    df = df.dropna(subset=[category_col])
    rows_dropped = rows_before - len(df)

    df[category_col] = clean_category_column(df[category_col])
    df[value_col] = clean_numeric_column(df[value_col])
    if cost_col:
        df[cost_col] = clean_numeric_column(df[cost_col])

    is_aggregated = df[category_col].is_unique

    if is_aggregated:
        cols = [category_col, value_col] + ([cost_col] if cost_col else [])
        summary = df[cols].copy()
        rename_map = {category_col: "category", value_col: "avg_value"}
        if cost_col:
            rename_map[cost_col] = "cost"
        summary = summary.rename(columns=rename_map)
        summary["count"] = None  # not knowable from pre-aggregated data
    else:
        agg_dict = {value_col: "mean"}
        if cost_col:
            agg_dict[cost_col] = "mean"
        grouped = df.groupby(category_col).agg(agg_dict)
        grouped["count"] = df.groupby(category_col).size()
        grouped = grouped.reset_index()
        rename_map = {category_col: "category", value_col: "avg_value"}
        if cost_col:
            rename_map[cost_col] = "cost"
        summary = grouped.rename(columns=rename_map)

    if cost_col:
        summary["ratio"] = (summary["avg_value"] / summary["cost"]).round(1)
        summary = summary.sort_values("ratio", ascending=False).reset_index(drop=True)
    else:
        summary = summary.sort_values("avg_value", ascending=False).reset_index(drop=True)

    best = summary.iloc[0]
    worst = summary.iloc[-1]

    metrics = {
        "total_categories": int(len(summary)),
        "total_records": int(df.shape[0]),
        "rows_dropped_missing_category": int(rows_dropped),
        "best_category": str(best["category"]),
        "best_avg_value": round(float(best["avg_value"]), 2),
        "worst_category": str(worst["category"]),
        "worst_avg_value": round(float(worst["avg_value"]), 2),
    }
    if cost_col:
        metrics["best_ratio"] = float(best["ratio"])
        metrics["worst_ratio"] = float(worst["ratio"])

    metrics["summary_table"] = summary.to_dict(orient="records")
    return metrics


# ----------------------------------------------------------------
# SELF-TEST: run this file directly to verify it works on the
# bundled sample dataset (data/sample/channel_cac_summary.csv)
# ----------------------------------------------------------------
if __name__ == "__main__":
    from pathlib import Path

    # Resolve the sample data path relative to THIS FILE's location,
    # not the current working directory - this way the script works
    # correctly whether you run it from utils/, the project root,
    # or anywhere else.
    script_dir = Path(__file__).resolve().parent
    sample_path = script_dir.parent / "data" / "sample" / "channel_cac_summary.csv"

    print("=== Self-test: bundled sample dataset ===")
    print(f"Loading: {sample_path}")
    df = pd.read_csv(sample_path)
    mapping = suggest_column_mapping(df)
    print(f"Auto-detected mapping: {mapping}")
    metrics = compute_verified_metrics(df, **mapping)
    print(f"Best: {metrics['best_category']} ({metrics['best_ratio']}x)")
    print(f"Worst: {metrics['worst_category']} ({metrics['worst_ratio']}x)")
    print(f"Total records: {metrics['total_records']}")