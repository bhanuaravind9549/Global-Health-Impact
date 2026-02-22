# HIV 2015 – Impact score

GHI Data Team task: computing impact scores from the 2015 ORS, same idea as the 2013 notebook and the model PDF.

## What’s in here

- **HIV_2015_impact_score.py** – loads the ORS CSV, runs the impact calculation, writes the two CSVs below.
- **impact_score.csv** – QA file: one row per country, Country + WHO Group, then for each drug Actual | Computed | Diff, then Overall Actual | Computed | Diff.
- **updated_HIV2015.csv** – full ORS (all original columns) with the computed impact columns stuck on the end.
- **Hiv_2015_entity_map.ipynb** – just calls the script; handy if you want to run it step by step.
- **Entity_Map (ReadME).md** – entity map / process notes from the task.
- **requirements.txt** – pandas, numpy (and whatever else the script needs).

## Running it

Put the ORS file in the same folder: `ORS (2015_2017_2019) copied 2025-7-5 - HIV2015.csv`

Then:

```bash
pip install -r requirements.txt
python HIV_2015_impact_score.py
```

That gives you both impact_score.csv and updated_HIV2015.csv. If you only want the QA file you can do `run(export_impact_only=True)` in code. The notebook does the same thing – runs the script and writes impact_score.csv.

## How the calculation works

Using the 2015 ORS as CSV. Formula is the same as in the PDF and 2013: for each regimen that contains the drug we add the impact term (DALYs × efficacy × first_line% × regimen_share × coverage / (1 - product) / num_drugs), for both adult and child and for first-line and second-line. Then we divide by average treatment years 100/(100 - retention). Retention is capped at 97.14 and we use 97.14 when it’s missing. Num drugs come from the regimen name (same as 2013). 2015 uses one set of constants for everyone (no WHO A/B split like in 2013). When coverage is missing we use 36.37% adult and 22.35% child from the ORS notes.

Entity map for 2015: country stuff in cols 0, 4, 6, 7, 8, 16, 19 (country, WHO group, adult DALYs, child DALYs, retention, adult coverage, child coverage). Constants in rows 0, 1, 5, 6 col 41 (90.84, 9.17, 89.33, 10.68). First-line regimen rows 0, 2–5, 7–13; second-line 16–32. Regimen name in col 44, then adult share, adult eff, child share, child eff in 45–48.

There’s a notes row in the sheet with 94.66% for adults – if you set `USE_NOTES_ROW_ADULT_FL = True` at the top of the script it’ll use that instead of 90.84%. I tried it; some countries get closer, others get worse, so I left it off by default.

References: the 2013 notebook (Hiv_2013_entity_map.ipynb), Entity Map ReadME, and the model PDF (tmi13706-sup-0001-supinfo). There’s also a VERIFICATION_2015_vs_Reference.md if you want to double-check everything lines up.

## Output files

**impact_score.csv** – country rows only. Columns: Country, WHO Group, then for each drug the three columns (Actual, Computed, Diff), then Overall (Actual, Computed, Diff).

**updated_HIV2015.csv** – everything from the ORS plus the new computed impact columns at the end.

---

