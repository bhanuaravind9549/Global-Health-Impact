"""
HIV 2015 ORS - impact score computation (GHI Data Team task).
Following the 2013 notebook + Model PDF: same formula (_impact_term), first-line + second-line
regimens, adult/child, retention norm 100/(100-I), cap 97.14. 2015 uses single constants (no A/B split).
Outputs: impact_score.csv (QA) and updated_HIV2015.csv (full + computed cols).
"""

import re
import pandas as pd
import numpy as np
from pathlib import Path

# paths
SCRIPT_DIR = Path(__file__).resolve().parent
ORS_CSV = SCRIPT_DIR / "ORS (2015_2017_2019) copied 2025-7-5 - HIV2015.csv"
OUTPUT_CSV = SCRIPT_DIR / "impact_score.csv"
OUTPUT_FULL_CSV = SCRIPT_DIR / "updated_HIV2015.csv"

# capping retention at 97.14 (per PDF), default when missing
RETENTION_MAX = 97.14
# using these when coverage is missing (from ORS notes)
COVERAGE_FALLBACK_ADULT = 0.3637
COVERAGE_FALLBACK_CHILD = 0.2235

# optional: use 94.66% from notes row for adult first-line (mixed results, leaving False)
USE_NOTES_ROW_ADULT_FL = False


def _to_float(x):
    """parsing numbers from sheet - %, commas, blanks"""
    if pd.isna(x):
        return np.nan
    if isinstance(x, str):
        s = x.strip().replace(",", "")
        if s == "" or s.lower() == "nan":
            return np.nan
        if s.endswith("%"):
            try:
                return float(s[:-1]) / 100.0
            except Exception:
                return np.nan
        try:
            return float(s)
        except Exception:
            return np.nan
    try:
        return float(x)
    except Exception:
        return np.nan


def _drug_token_from_colname(colname):
    """getting drug name from column (strip 'Impact of ' if needed)"""
    s = str(colname).strip()
    s = re.sub(r"(?i)^\s*impact\s+of\s+", "", s).strip()
    return s


def _contains_drug(regimen_text, drug_token: str) -> bool:
    if pd.isna(regimen_text):
        return False
    reg = str(regimen_text).upper().replace(" ", "").replace("/", "")
    tok = str(drug_token).upper().replace(" ", "").replace("/", "")
    if tok == "":
        return False
    # checking if drug appears in regimen string
    if tok in reg:
        return True
    return False


def _regimen_size(regimen_text) -> float:
    """counting drugs from regimen name (e.g. AZT + 3TC + NVP -> 3)"""
    if pd.isna(regimen_text):
        return 3.0
    s = str(regimen_text)
    parts = [p.strip() for p in re.split(r"\+", s) if p.strip() and p.strip().lower() != "nan"]
    if len(parts) >= 2:
        return float(len(parts))
    parts2 = [p.strip() for p in s.split(",") if p.strip() and p.strip().lower() != "nan"]
    if len(parts2) >= 2:
        return float(len(parts2))
    return 3.0


def _impact_term(base, const, coef1, var, coef2, denom) -> float:
    """one regimen term: base*const*coef1*var*coef2 / (1 - product) / denom"""
    if denom == 0 or pd.isna(denom):
        return 0.0
    if any(pd.isna(v) for v in [base, const, coef1, var, coef2]):
        return 0.0
    prod = const * coef1 * var * coef2
    d = 1.0 - prod
    if d == 0:
        return 0.0
    return (base * prod / d) / denom


def load_hiv2015_ors(csv_path=None):
    """loading ORS csv - header on row 2, skipping first notes row, returning (df, notes_row)"""
    csv_path = csv_path or ORS_CSV
    raw = pd.read_csv(csv_path, header=2, encoding="utf-8")
    notes_row = raw.iloc[0]
    df = raw.iloc[1:].reset_index(drop=True)  # dropping notes row
    return df, notes_row


def get_entity_map_2015():
    """2015 ORS column/row indices - country cols, constants, regimen blocks"""
    idx = {
        "country": 0,
        "who_group": 4,
        "adult_dalys": 6,
        "children_dalys": 7,
        "retention_rate": 8,
        "adult_coverage": 16,
        "child_coverage": 19,
        "const_row_fl_adult": 0,
        "const_row_sl_adult": 1,
        "const_row_fl_child": 5,   # 89.33%, row 4 is just "CHILDREN" label
        "const_row_sl_child": 6,
        "const_col": 41,
        "regimen_name_col": 44,
        "regimen_adult_prop": 45,
        "regimen_adult_eff": 46,
        "regimen_child_prop": 47,
        "regimen_child_eff": 48,
        "regimen_num_drugs": 49,
    }
    # first-line regimen rows (skipping const rows 1, 6)
    idx["first_line_rows"] = [0, 2, 3, 4, 5, 7, 8, 9, 10, 11, 12, 13]
    idx["second_line_rows"] = list(range(16, 33))
    return idx


def compute_impact_score_2015(main_df, drug_col_index, output_col=None, em=None, notes_row=None, debug=False):
    """computing impact for one drug column across all country rows (2015: single constants, no A/B split)"""
    em = em or get_entity_map_2015()
    const_col = em["const_col"]

    # pulling adult constants - optionally from notes row if flag is on
    if USE_NOTES_ROW_ADULT_FL and notes_row is not None and const_col < len(notes_row):
        k_FL_adult = _to_float(notes_row.iat[const_col])
        if not (pd.isna(k_FL_adult) or k_FL_adult <= 0 or k_FL_adult >= 1):
            k_SL_adult = 1.0 - k_FL_adult
        else:
            k_FL_adult = _to_float(main_df.iat[em["const_row_fl_adult"], const_col])
            k_SL_adult = _to_float(main_df.iat[em["const_row_sl_adult"], const_col])
    else:
        k_FL_adult = _to_float(main_df.iat[em["const_row_fl_adult"], const_col])
        k_SL_adult = _to_float(main_df.iat[em["const_row_sl_adult"], const_col])
    k_FL_child = _to_float(main_df.iat[em["const_row_fl_child"], const_col])
    k_SL_child = _to_float(main_df.iat[em["const_row_sl_child"], const_col])

    colname = main_df.columns[drug_col_index]
    drug_token = _drug_token_from_colname(colname)
    if output_col is None:
        output_col = f"Computed Impact Score ({drug_token})"

    idx_E = em["who_group"]
    idx_G = em["adult_dalys"]
    idx_H = em["children_dalys"]
    idx_I = em["retention_rate"]
    idx_Q = em["adult_coverage"]
    idx_T = em["child_coverage"]
    idx_REG = em["regimen_name_col"]
    idx_AP = em["regimen_adult_prop"]
    idx_AE = em["regimen_adult_eff"]
    idx_CP = em["regimen_child_prop"]
    idx_CE = em["regimen_child_eff"]
    idx_ND = em["regimen_num_drugs"]
    fl_rows = em["first_line_rows"]
    sl_rows = em["second_line_rows"]

    if debug:
        print(f"Drug: {drug_token!r}, k_FL_adult={k_FL_adult}, k_SL_adult={k_SL_adult}, k_FL_child={k_FL_child}, k_SL_child={k_SL_child}")

    scores = []
    for i in range(len(main_df)):
        row = main_df.iloc[i]
        try:
            who = str(row.iloc[idx_E]).strip().upper()
            G = _to_float(row.iloc[idx_G])
            H = _to_float(row.iloc[idx_H])
            Q = _to_float(row.iloc[idx_Q])
            T = _to_float(row.iloc[idx_T])
            I = _to_float(row.iloc[idx_I])
        except Exception:
            scores.append(0.0)
            continue

        # filling in coverage when missing
        if pd.isna(Q) or Q < 0:
            Q = COVERAGE_FALLBACK_ADULT
        if pd.isna(T) or T < 0:
            T = COVERAGE_FALLBACK_CHILD

        # capping retention at 97.14, default when missing
        if pd.isna(I) or I <= 0:
            I_eff = RETENTION_MAX
        else:
            I_eff = min(float(I), RETENTION_MAX)

        total = 0.0

        # adding first-line regimen contributions
        for rr in fl_rows:
            if rr >= len(main_df):
                continue
            fl_reg = main_df.iat[rr, idx_REG]
            if pd.isna(fl_reg) or str(fl_reg).strip() == "" or "Regimens" in str(fl_reg):
                continue
            if not _contains_drug(fl_reg, drug_token):
                continue
            denom = _regimen_size(fl_reg)
            AT = _to_float(main_df.iat[rr, idx_AP])
            AU = _to_float(main_df.iat[rr, idx_AE])
            AV = _to_float(main_df.iat[rr, idx_CP])
            AW = _to_float(main_df.iat[rr, idx_CE])
            total += _impact_term(G, k_FL_adult, AT, Q, AU, denom)
            total += _impact_term(H, k_FL_child, AV, T, AW, denom)

        # adding second-line regimen contributions
        for rr in sl_rows:
            if rr >= len(main_df):
                continue
            sl_reg = main_df.iat[rr, idx_REG]
            if pd.isna(sl_reg) or str(sl_reg).strip() == "" or "Regimens" in str(sl_reg) or "Determination" in str(sl_reg):
                continue
            if not _contains_drug(sl_reg, drug_token):
                continue
            denom2 = _regimen_size(sl_reg)
            AY = _to_float(main_df.iat[rr, idx_AP])
            AZ = _to_float(main_df.iat[rr, idx_AE])
            BA = _to_float(main_df.iat[rr, idx_CP])
            BB = _to_float(main_df.iat[rr, idx_CE])
            total += _impact_term(G, k_SL_adult, AY, Q, AZ, denom2)
            total += _impact_term(H, k_SL_child, BA, T, BB, denom2)

        # Retention normalization (PDF): average treatment years = 100/(100 - retention);
        # retention capped at 97.14; then impact = total / average_years
        try:
            norm = 100.0 / (100.0 - I_eff)
            result = total / norm if norm and norm != 0 else 0.0
        except Exception:
            result = 0.0
        scores.append(result)

    main_df = main_df.copy()
    main_df[output_col] = scores
    return main_df


def is_country_row(row, em):
    """checking if this row is a country row (has country name and WHO A or B)"""
    try:
        country = row.iloc[em["country"]]
        who = str(row.iloc[em["who_group"]]).strip().upper()
        return pd.notna(country) and str(country).strip() != "" and who in ("A", "B")
    except Exception:
        return False


def run(csv_path=None, output_path=None, output_full_path=None, export_impact_only=False):
    csv_path = csv_path or ORS_CSV
    output_path = output_path or OUTPUT_CSV
    output_full_path = output_full_path or OUTPUT_FULL_CSV
    em = get_entity_map_2015()

    print("Loading HIV 2015 ORS...")
    df, notes_row = load_hiv2015_ors(csv_path)
    print(f"Loaded {len(df)} rows, {len(df.columns)} columns.")

    # finding drug columns to compute
    drug_cols = ["3TC", "ABC", "AZT", "ddl", "d4T", "EFV", "FTC", "LPV/r", "NVP", "TDF", "ATV/r"]
    impact_col_indices = []
    for i, c in enumerate(df.columns):
        token = _drug_token_from_colname(c)
        if token in drug_cols:
            impact_col_indices.append((i, c, token))

    print(f"Computing impact for {len(impact_col_indices)} drugs...")
    for i, colname, token in impact_col_indices:
        df = compute_impact_score_2015(
            df, i, output_col=f"Computed Impact Score ({token})", em=em,
            notes_row=notes_row if USE_NOTES_ROW_ADULT_FL else None,
        )

    # summing per-drug impact into overall
    computed_cols = [f"Computed Impact Score ({t})" for _, _, t in impact_col_indices]
    df["Computed Overall Treatment Impact"] = df[computed_cols].sum(axis=1, skipna=True)

    # keeping only country rows for QA output
    country_mask = df.apply(lambda row: is_country_row(row, em), axis=1)
    country_df = df[country_mask].copy()

    # building impact_score.csv - Actual | Computed | Diff per drug, then Overall
    drug_tokens = [t for _, _, t in impact_col_indices]
    actual_cols = list(df.columns[[i for i, _, _ in impact_col_indices]])
    overall_actual_col = "Overall Treatment Impact" if "Overall Treatment Impact" in df.columns else None

    out_list = [country_df[["Country", "WHO Group"]].copy()]
    for j, token in enumerate(drug_tokens):
        act = country_df[actual_cols[j]].apply(_to_float)
        comp = country_df[f"Computed Impact Score ({token})"].round(6)
        diff = comp - act
        diff = diff.where(act.notna() | comp.notna(), np.nan)
        out_list.append(act.rename(f"{token} | Actual"))
        out_list.append(comp.rename(f"{token} | Computed"))
        out_list.append(diff.rename(f"{token} | Diff (Comp-Act)"))
    # adding overall columns
    if overall_actual_col:
        act_overall = country_df[overall_actual_col].apply(_to_float)
    else:
        act_overall = pd.Series(np.nan, index=country_df.index)
    comp_overall = country_df["Computed Overall Treatment Impact"].round(6)
    diff_overall = comp_overall - act_overall
    diff_overall = diff_overall.where(act_overall.notna() | comp_overall.notna(), np.nan)
    out_list.append(act_overall.rename("Overall | Actual"))
    out_list.append(comp_overall.rename("Overall | Computed"))
    out_list.append(diff_overall.rename("Overall | Diff (Comp-Act)"))

    impact_df = pd.concat(out_list, axis=1)
    impact_df.to_csv(output_path, index=False, encoding="utf-8")
    print(f"Wrote {output_path} ({len(impact_df)} country rows).")

    # writing full dataset with computed columns at the end (unless export_impact_only)
    if not export_impact_only:
        df.to_csv(output_full_path, index=False, encoding="utf-8")
        print(f"Wrote full dataset to {output_full_path} (all {len(df.columns)} columns, {len(df)} rows).")

    return df, impact_df


if __name__ == "__main__":
    df, impact_df = run(export_impact_only=False)
    print("\nFirst rows of impact_score.csv:")
    print(impact_df.head(10).to_string())
    print("\nDone.")
