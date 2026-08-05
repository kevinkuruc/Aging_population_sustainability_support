# Replication Package

**"Low fertility may create political headwinds for sustainability policies"**
Ethan Campbell, Raphaelle G. Coulombe & Kevin Kuruc (2026)

This package reproduces every quantitative result and figure in the paper. A
single script, [`Replication.py`](Replication.py), runs the entire pipeline
from the raw source data to the numbers and figure inputs reported in the
manuscript.

---

## Requirements

- **Python 3.9+**
- Packages: `pandas`, `numpy`, `openpyxl` (for reading the UN `.xlsx` files),
  and `pyreadstat` (used by `pandas.read_stata` for the GSS `.dta`).

```bash
pip install pandas numpy openpyxl pyreadstat
```

No plotting libraries are required: the script produces the **data** behind
each figure. The figures themselves are drawn in LaTeX/TikZ in the manuscript
from these CSVs (or can be plotted from them with any tool).

---

## Input data files (must be present in the study folder -- MUST DOWNLOAD THE WPP DATA TO RUN. FILES WERE TOO BIG FOR GITHUB. ###)

| File | Source | Used for |
|------|--------|----------|
| `WPP2024_POP_F01_2_POPULATION_SINGLE_AGE_MALE.xlsx` | UN WPP 2024 | 2025 base population (male) |
| `WPP2024_POP_F01_3_POPULATION_SINGLE_AGE_FEMALE.xlsx` | UN WPP 2024 | 2025 base population (female) |
| `WPP2024_MORT_F04_2_LIFE_TABLE_SURVIVORS_MALE.xlsx` | UN WPP 2024 | mortality / survival (male) |
| `WPP2024_MORT_F04_3_LIFE_TABLE_SURVIVORS_FEMALE.xlsx` | UN WPP 2024 | mortality / survival (female) |
| `WPP2024_FERT_F01_FERTILITY_RATES_BY_SINGLE_AGE_OF_MOTHER.xlsx` | UN WPP 2024 | baseline fertility (Medium variant) |
| `UN_PPP2024_Output_ASFR.xlsx` (tab **`Lower 95`**) | UN WPP 2024 probabilistic | low-fertility scenario |
| `survey_data_climate_support.csv` | Pew (2020), Gallup (2015–2018) | age-bucket support (Pew/Gallup) |
| `CES survey data/CES2022_belief_by_age.csv` | CES 2022 (Schaffner et al.) | CES belief support by single age |
| `CES survey data/CES2024_support_by_age.csv` | CES 2024 (Schaffner et al.) | CES policy support by single age |
| `figures/turnout_by_age_2024.csv` | U.S. Census CPS 2024 | turnout weights (Fig 5) |
| `GSS data/gss_natenvir_subset.dta` | GSS 1972–2024 (NORC) | cohort tracking (Fig 6) |

Full source documentation and citations are in
[`Data_Sources_Summary.txt`](Data_Sources_Summary.txt).

> **Note on the CES by-age files.** `CES2022_belief_by_age.csv` and
> `CES2024_support_by_age.csv` are pre-computed weighted support rates by single
> year of age (from the ~60,000-respondent common-content files, cells with
> n ≥ 30, weighted by `commonweight`). The raw respondent-level CES files are
> large; see `Data_Sources_Summary.txt` for how these by-age files were built.
> Likewise, `GSS data/gss_natenvir_subset.dta` is a small extract of the full
> `gss7224_r3a.dta` cumulative file (variables: year, age, cohort,
> `natenvir`/`natenviy`, weights).

---

## What the script does

1. **Demographic projection (Part A).** A cohort-component model projects the
   U.S. population by sex and single year of age from 2025 to 2075, using UN WPP
   2024 age-specific fertility and mortality (natural change only; migration is
   omitted). Two scenarios are run: the **baseline** (Medium-variant fertility)
   and the **low-fertility** counterfactual (lower bound of the UN's 95%
   probabilistic prediction interval).

2. **Support-by-age calibration (Part B).** The age–support relationship `s_a`
   is calibrated per source. For the CES (belief question and four policy
   items) the approach is **model-free**: the observed weighted support at each
   single age is used directly (held constant beyond the surveyed range,
   91–100). For Pew and Gallup, which report only age buckets, an **OLS linear
   fit** through the bucket midpoints is used.

3. **Aggregation.** For each year and source, support is
   `V_t = Σ s_a · n_{a,t} / Σ n_{a,t}` over ages 18–100, and the reported
   outcome is the percent change `d_t = V_t / V_2025 − 1`.

---

## Output map

Written to `replication_output/`:

| Paper element | Output file | Contents |
|---|---|---|
| **Figure 1** | `fig1_support_by_age.csv`, `fig1_ces_belief_points.csv`, `fig1_pew_gallup_points.csv` | fitted support-by-age lines + underlying survey points |
| **Figure 2** | `fig2_share_60plus.csv` | share of voting-age (18+) population aged 60+, both scenarios |
| **Figure 3a** | `fig3a_support_change_belief.csv` | baseline % change vs 2025 — Pew Env, Pew CC, Gallup, CES belief |
| **Figure 3b** | `fig3b_support_change_policy.csv` | baseline % change — four specific CES policies |
| **Figure 4** | `fig4_support_change_fertility.csv` | low-fertility % change — four belief sources |
| **Figure 5** | `fig5_turnout_levels.csv` | CES belief support levels, baseline vs turnout-weighted |
| **Figure 6** | `fig6_gss_cohort_tracking.csv` | GSS cohort lines (mean age × % "too little") |
| **Ext. Data 1** | `extdata1_implied_tfr.csv` | implied total fertility rate, both scenarios |
| **Ext. Data 2** | `extdata2_ces2024_policy_by_age.csv` | CES 2024 policy support by single year of age |

---

## Headline results (paper vs replication)

| Result | Paper | Replication |
|---|---|---|
| 60+ share, baseline 2025 → 2075 | 31% → 46% | 31.1% → 46.1% |
| 60+ share, low fertility, 2075 | > 50% | 51.1% |
| Fig 3a decline (Pew Env / Pew CC / Gallup / CES) | −4.4 / −3.7 / −3.2 / −6.8% | −4.44 / −3.73 / −3.22 / −6.77% |
| Fig 3b decline (EPA / Renew / CleanAir / Fossil) | −4.4 / −5.0 / −6.6 / −6.8% | −4.42 / −5.01 / −6.65 / −6.78% |
| Fig 4 decline, low fertility | −6.0 / −5.0 / −4.3 / −8.9% | −5.97 / −5.01 / −4.33 / −8.89% |
| Fig 5 turnout (baseline / weighted) | −6.8% / −6.7% | −6.8% / −6.7% |
| Ext. Data 1 TFR (baseline / low, 2075) | ~1.6 / ~1.1 | 1.64 / 1.09 |

---

## Notes and provenance

- `Replication.py` is the authoritative pipeline. It consolidates code that
  previously lived in `Population Model.py` (projection + Pew/Gallup fits) and
  `Baseline_CES_raw.py` (model-free CES support), plus the GSS cohort analysis.
  Those earlier scripts are retained for reference but are **not** needed to
  reproduce the paper.
- All results are computed fresh from the raw UN/survey/GSS inputs; the script
  does **not** read any pre-generated intermediate workbook.
- Sex ratio at birth is fixed at 105 males per 100 females. The open-ended
  100+ age group's own-survival is capped at 50% per year.
- The public replication repository referenced in the paper is
  https://github.com/kevinkuruc.
