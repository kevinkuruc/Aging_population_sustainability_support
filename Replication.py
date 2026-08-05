"""
============================================================================
REPLICATION PACKAGE
"Low fertility may create political headwinds for sustainability policies"
Campbell, Coulombe & Kuruc (2026)
============================================================================

"""

import os
import numpy as np
import pandas as pd

# ── PATHS ────────────────────────────────────────────────────────────────────
STUDY = os.path.dirname(os.path.abspath(__file__))
OUT   = os.path.join(STUDY, "replication_output")
os.makedirs(OUT, exist_ok=True)

def study(*p):  return os.path.join(STUDY, *p)
def out(*p):    return os.path.join(OUT, *p)

# UN World Population Prospects 2024 files
POP_FILE_M = study("WPP2024_POP_F01_2_POPULATION_SINGLE_AGE_MALE.xlsx")
POP_FILE_F = study("WPP2024_POP_F01_3_POPULATION_SINGLE_AGE_FEMALE.xlsx")
LT_FILE_M  = study("WPP2024_MORT_F04_2_LIFE_TABLE_SURVIVORS_MALE.xlsx")
LT_FILE_F  = study("WPP2024_MORT_F04_3_LIFE_TABLE_SURVIVORS_FEMALE.xlsx")
FERT_FILE  = study("WPP2024_FERT_F01_FERTILITY_RATES_BY_SINGLE_AGE_OF_MOTHER.xlsx")
FERT_LOW   = study("UN_PPP2024_Output_ASFR.xlsx")   # tab "Lower 95"

# Survey / turnout / GSS files
SURVEY_FILE   = study("survey_data_climate_support.csv")
CES_BELIEF    = study("CES survey data", "CES2022_belief_by_age.csv")
CES_POLICY    = study("CES survey data", "CES2024_support_by_age.csv")
TURNOUT_FILE  = study("figures", "turnout_by_age_2024.csv")
GSS_SUBSET    = study("GSS data", "gss_natenvir_subset.dta")

SHEET   = "Medium variant"
COUNTRY = "United States of America"
AGE_COLS = list(range(100)) + ["100+"]
SRB_MALE, SRB_FEMALE = 105 / 205, 100 / 205
YEARS = list(range(2025, 2076))


# ════════════════════════════════════════════════════════════════════════════
# PART A.  LOAD UN DATA AND BUILD DEMOGRAPHIC PROJECTIONS
#          (baseline = UN medium variant; low-fertility = UN lower-95% PI)
# ════════════════════════════════════════════════════════════════════════════
print("=" * 76)
print("PART A: Demographic projections (cohort-component model, UN WPP 2024)")
print("=" * 76)

def _us(df):
    return df[df["Region, subregion, country or area *"] == COUNTRY].copy()

def _load_year(df, year):
    s = df[df["Year"] == year][AGE_COLS].iloc[0].copy()
    s.index = list(range(101))
    return s.astype(float)

print("  loading populations, life tables, fertility ...")
pop_m_us = _us(pd.read_excel(POP_FILE_M, sheet_name=SHEET, skiprows=16))
pop_f_us = _us(pd.read_excel(POP_FILE_F, sheet_name=SHEET, skiprows=16))
lt_m_us  = _us(pd.read_excel(LT_FILE_M,  sheet_name=SHEET, skiprows=16))
lt_f_us  = _us(pd.read_excel(LT_FILE_F,  sheet_name=SHEET, skiprows=16))
ft_med   = _us(pd.read_excel(FERT_FILE,  sheet_name="Medium variant", skiprows=16))
ft_low   = _us(pd.read_excel(FERT_LOW,   sheet_name="Lower 95",       skiprows=16))

base_pop_m = _load_year(pop_m_us, 2025)
base_pop_f = _load_year(pop_f_us, 2025)
lt_m_2025  = _load_year(lt_m_us, 2025)
lt_f_2025  = _load_year(lt_f_us, 2025)

def get_survival(lt_df, year):
    """UN mode survival ratios s(x) = l(x, year) / l(x-1, year), indexed 0-100."""
    lt = _load_year(lt_df, year)
    surv = pd.Series(0.0, index=range(101))
    for age in range(1, 101):
        if lt[age - 1] > 0:
            surv[age] = max(0.0, min(1.0, lt[age] / lt[age - 1]))
    return surv

def run_projection(fert_df):
    """
    Cohort-component projection 2025->2075 (natural change only, no migration).
    Uses UN medium-variant mortality throughout; fertility comes from fert_df
    (medium variant for baseline, lower-95% PI for the counterfactual).
    Returns {year: (pop_m, pop_f)} with each a Series indexed 0-100.
    Mirrors run_scenario() in Population Model.py (mortality shock disabled).
    """
    res = {2025: (base_pop_m.copy(), base_pop_f.copy())}
    for year in range(2026, 2076):
        prev_m, prev_f = res[year - 1]
        new_m = pd.Series(0.0, index=range(101))
        new_f = pd.Series(0.0, index=range(101))
        surv_m = get_survival(lt_m_us, year - 1)   # year t-1 mortality conditions
        surv_f = get_survival(lt_f_us, year - 1)

        for age in range(1, 100):
            new_m[age] = prev_m[age - 1] * surv_m[age]
            new_f[age] = prev_f[age - 1] * surv_f[age]
        # open-ended 100+ group (cap its own survival at 50%)
        new_m[100] = prev_m[99] * surv_m[100] + prev_m[100] * min(surv_m[100], 0.50)
        new_f[100] = prev_f[99] * surv_f[100] + prev_f[100] * min(surv_f[100], 0.50)

        ft = fert_df[fert_df["Year"] == year - 1][list(range(15, 50))].iloc[0]
        births = sum(new_f[age] * ft[age] / 1000 for age in range(15, 50))
        new_m[0] = births * SRB_MALE
        new_f[0] = births * SRB_FEMALE
        res[year] = (new_m, new_f)
    return res

print("  projecting baseline (UN medium variant) ...")
proj_baseline = run_projection(ft_med)
print("  projecting low-fertility scenario (UN lower-95% PI) ...")
proj_lowfert  = run_projection(ft_low)

def total_pop(proj, year):
    m, f = proj[year]
    return m + f


# ════════════════════════════════════════════════════════════════════════════
# PART B.  CALIBRATE AGE-SUPPORT RELATIONSHIP  s_a  FOR EACH SOURCE
#   - CES  (belief + 4 policies): model-free, observed support at each age,
#           held constant beyond the surveyed range (91-100).
#   - Pew / Gallup: OLS linear fit through age-bucket midpoints.
# ════════════════════════════════════════════════════════════════════════════
print("\n" + "=" * 76)
print("PART B: Calibrating support-by-age curves s_a")
print("=" * 76)

# ---- CES model-free curves (raw single-year points) -------------------------
d_belief = pd.read_csv(CES_BELIEF)     # cols: age, serious_immediate, serious_or_action, ...
d_policy = pd.read_csv(CES_POLICY)     # cols: age, 326a..326f, ...

def raw_curve(df, col):
    """{age: rate fraction} for 18-100; hold oldest observed rate above the data range."""
    s = df.set_index("age")[col].dropna() / 100.0
    amin, amax = int(s.index.min()), int(s.index.max())
    return {a: (float(s.loc[a]) if a in s.index
                else float(s.loc[amin]) if a < amin
                else float(s.loc[amax])) for a in range(18, 101)}

CES_CURVES = {
    "Cooperative Election Study": raw_curve(d_belief, "serious_immediate"),  # Fig 1/3a/4/5
    "EPA Regulate CO2":           raw_curve(d_policy, "326a"),               # Fig 3b
    "Renewable Electricity":      raw_curve(d_policy, "326b"),               # Fig 3b
    "Clean Air & Water Act":      raw_curve(d_policy, "326c"),               # Fig 3b
    "Limit Fossil Fuel Production": raw_curve(d_policy, "326d"),             # Fig 3b (reverse-coded)
}

# ---- Pew / Gallup linear fits through bucket midpoints -----------------------
survey_df = pd.read_csv(SURVEY_FILE)
FIT_SOURCES = ["Pew Research Environment", "Pew Research Climate Change", "Gallup"]

def linear_curve(source_name):
    rows = survey_df[survey_df["source"] == source_name]
    mids  = [(int(r.age_min) + int(r.age_max)) / 2 for _, r in rows.iterrows()]
    rates = [r.rate_within_age_group_pct / 100 for _, r in rows.iterrows()]
    b1, b0 = np.polyfit(mids, rates, 1)               # slope, intercept
    poly = np.poly1d([b1, b0])
    curve = {a: max(0.0, float(poly(a))) for a in range(18, 101)}
    return curve, (b0, b1, mids, rates)

FIT_CURVES, FIT_INFO = {}, {}
for s in FIT_SOURCES:
    FIT_CURVES[s], FIT_INFO[s] = linear_curve(s)
    b0, b1, _, _ = FIT_INFO[s]
    print(f"  {s:<30} linear fit: {b0*100:.2f} + ({b1*100:.4f})*age")

# Curves used in each figure
SOURCES_BELIEF = {   # Figure 1, 3a, 4  (short display label -> curve)
    "Pew - Environment":         FIT_CURVES["Pew Research Environment"],
    "Pew - Climate Change":      FIT_CURVES["Pew Research Climate Change"],
    "Gallup":                    FIT_CURVES["Gallup"],
    "Cooperative Election Study": CES_CURVES["Cooperative Election Study"],
}
SOURCES_POLICY = {   # Figure 3b
    "EPA Regulate CO2":            CES_CURVES["EPA Regulate CO2"],
    "Renewable Electricity":       CES_CURVES["Renewable Electricity"],
    "Clean Air & Water Act":       CES_CURVES["Clean Air & Water Act"],
    "Limit Fossil Fuel Production": CES_CURVES["Limit Fossil Fuel Production"],
}


# ════════════════════════════════════════════════════════════════════════════
# SUPPORT AGGREGATORS   V_t = sum(s_a n_a) / sum(n_a)  over ages 18-100
# ════════════════════════════════════════════════════════════════════════════
def support_level(pop, curve):
    total    = sum(pop[a] for a in range(18, 101))
    weighted = sum(pop[a] * curve[a] for a in range(18, 101))
    return weighted / total * 100

def support_level_turnout(pop, curve, turnout):
    voters   = sum(pop[a] * turnout.get(a, 0.0) for a in range(18, 101))
    weighted = sum(pop[a] * turnout.get(a, 0.0) * curve[a] for a in range(18, 101))
    return weighted / voters * 100

def support_change_table(proj, sources):
    """Return DataFrame: year + one %-change-vs-2025 column per source."""
    levels = {name: [support_level(total_pop(proj, y), c) for y in YEARS]
              for name, c in sources.items()}
    df = pd.DataFrame({"year": YEARS})
    for name, ser in levels.items():
        df[name] = [(v - ser[0]) / ser[0] * 100 for v in ser]
    return df.round(4)


# ════════════════════════════════════════════════════════════════════════════
# FIGURE 1 — Environmental policy support vs age (raw points + linear fits)
# ════════════════════════════════════════════════════════════════════════════
print("\n" + "=" * 76)
print("FIGURE 1: Support by age (calibration inputs)")
print("=" * 76)

# CES belief raw points (panel a)
f1_ces = d_belief[["age", "serious_immediate"]].rename(columns={"serious_immediate": "support_pct"})
f1_ces.to_csv(out("fig1_ces_belief_points.csv"), index=False)
# Pew/Gallup bucket points + fitted lines (panels b-d)
rows = []
for src in FIT_SOURCES:
    b0, b1, mids, rates = FIT_INFO[src]
    for m, r in zip(mids, rates):
        rows.append({"source": src, "age_midpoint": m, "support_pct": r * 100})
pd.DataFrame(rows).to_csv(out("fig1_pew_gallup_points.csv"), index=False)
fit_lines = pd.DataFrame({"age": range(18, 101)})
for src in FIT_SOURCES:
    fit_lines[src] = [FIT_CURVES[src][a] * 100 for a in range(18, 101)]
fit_lines["Cooperative Election Study"] = [CES_CURVES["Cooperative Election Study"][a] * 100
                                           for a in range(18, 101)]
fit_lines.round(3).to_csv(out("fig1_support_by_age.csv"), index=False)
print(f"  CES belief: age 18 = {CES_CURVES['Cooperative Election Study'][18]*100:.1f}%, "
      f"age 80 = {CES_CURVES['Cooperative Election Study'][80]*100:.1f}%  "
      "(paper: ~60% and ~30%)")


# ════════════════════════════════════════════════════════════════════════════
# FIGURE 2 — Share of voting-age (18+) population aged 60+
# ════════════════════════════════════════════════════════════════════════════
print("\n" + "=" * 76)
print("FIGURE 2: Voting-age population aged 60+")
print("=" * 76)

def share_60plus(proj, year):
    pop = total_pop(proj, year)
    return sum(pop[a] for a in range(60, 101)) / sum(pop[a] for a in range(18, 101)) * 100

f2 = pd.DataFrame({
    "year": YEARS,
    "baseline":                [share_60plus(proj_baseline, y) for y in YEARS],
    "continued_decline":       [share_60plus(proj_lowfert,  y) for y in YEARS],
}).round(4)
f2.to_csv(out("fig2_share_60plus.csv"), index=False)
print(f"  Baseline  60+ share: 2025 = {f2.baseline.iloc[0]:.1f}%  ->  2075 = {f2.baseline.iloc[-1]:.1f}%")
print(f"  Low-fert  60+ share: 2025 = {f2.continued_decline.iloc[0]:.1f}%  ->  2075 = {f2.continued_decline.iloc[-1]:.1f}%")
print("  (paper: 31% -> 46% baseline; >50% under continued decline)")


# ════════════════════════════════════════════════════════════════════════════
# FIGURE 3a — Baseline projected change in support (belief question, 4 sources)
# FIGURE 3b — Baseline projected change in support (4 specific CES policies)
# ════════════════════════════════════════════════════════════════════════════
print("\n" + "=" * 76)
print("FIGURE 3: Baseline projected change in support")
print("=" * 76)

f3a = support_change_table(proj_baseline, SOURCES_BELIEF)
f3a.to_csv(out("fig3a_support_change_belief.csv"), index=False)
print("  (a) Belief question, % change by 2075:")
for name in SOURCES_BELIEF:
    print(f"       {name:<28} {f3a[name].iloc[-1]:>7.2f}%")

f3b = support_change_table(proj_baseline, SOURCES_POLICY)
f3b.to_csv(out("fig3b_support_change_policy.csv"), index=False)
print("  (b) Specific CES policies, % change by 2075:")
for name in SOURCES_POLICY:
    print(f"       {name:<28} {f3b[name].iloc[-1]:>7.2f}%")
print("  (paper 3a: -4.4/-3.7/-3.2/-6.8 ; 3b: -4.4/-5.0/-6.6/-6.8)")


# ════════════════════════════════════════════════════════════════════════════
# FIGURE 4 — Low-fertility scenario projected change in support (4 sources)
# ════════════════════════════════════════════════════════════════════════════
print("\n" + "=" * 76)
print("FIGURE 4: Low-fertility (UN lower-95% PI) projected change in support")
print("=" * 76)

f4 = support_change_table(proj_lowfert, SOURCES_BELIEF)
f4.to_csv(out("fig4_support_change_fertility.csv"), index=False)
print("  % change by 2075:")
for name in SOURCES_BELIEF:
    print(f"       {name:<28} {f4[name].iloc[-1]:>7.2f}%")
print("  (paper: -6.0/-5.0/-4.3/-8.9)")


# ════════════════════════════════════════════════════════════════════════════
# FIGURE 5 — Turnout-weighted vs baseline support (CES belief, levels)
# ════════════════════════════════════════════════════════════════════════════
print("\n" + "=" * 76)
print("FIGURE 5: Turnout weighting (CES belief, support levels)")
print("=" * 76)

turnout_raw = pd.read_csv(TURNOUT_FILE)
TURNOUT = pd.Series(turnout_raw["turnout_pct"].values / 100, index=turnout_raw["age"].values)
ces_curve = CES_CURVES["Cooperative Election Study"]

f5 = pd.DataFrame({
    "year": YEARS,
    "baseline":         [support_level(total_pop(proj_baseline, y), ces_curve) for y in YEARS],
    "turnout_weighted": [support_level_turnout(total_pop(proj_baseline, y), ces_curve, TURNOUT)
                         for y in YEARS],
}).round(4)
f5.to_csv(out("fig5_turnout_levels.csv"), index=False)
b_chg = (f5.baseline.iloc[-1] - f5.baseline.iloc[0]) / f5.baseline.iloc[0] * 100
t_chg = (f5.turnout_weighted.iloc[-1] - f5.turnout_weighted.iloc[0]) / f5.turnout_weighted.iloc[0] * 100
print(f"  Baseline   2025->2075 change: {b_chg:.1f}%   (paper: -6.8%)")
print(f"  Turnout-wt 2025->2075 change: {t_chg:.1f}%   (paper: -6.7%)")


# ════════════════════════════════════════════════════════════════════════════
# FIGURE 6 — GSS cohort tracking (age vs cohort, environmental spending)
# ════════════════════════════════════════════════════════════════════════════
print("\n" + "=" * 76)
print("FIGURE 6: GSS cohort tracking (NATENVIR/NATENVIY)")
print("=" * 76)

gss = pd.read_stata(GSS_SUBSET, convert_categoricals=False)
gss["env"] = gss["natenvir"].combine_first(gss["natenviy"])      # combine split-ballot wordings
g = gss[gss["env"].notna()].copy()
g["too_little"] = (g["env"] == 1).astype(float)                  # pro-environment = "too little"
g["w"] = g["wtssps"].combine_first(g["wtssall"])                 # wtssps (2021+) else wtssall
for c in ["age", "cohort", "year"]:
    g[c] = pd.to_numeric(g[c], errors="coerce")
g = g[g["w"].notna() & (g["w"] > 0) & g["age"].notna() & g["cohort"].notna()]
g["cohort_decade"] = (g["cohort"] // 10 * 10).astype(int)
g["survey_decade"] = (g["year"]   // 10 * 10).astype(int)

def wmean(frame, col):
    return np.average(frame[col], weights=frame["w"])

rows = []
for (cd, sd), grp in g.groupby(["cohort_decade", "survey_decade"]):
    if 1940 <= cd <= 2000 and len(grp) >= 50:                   # cohorts shown in paper
        rows.append({"cohort": cd, "survey_decade": sd,
                     "mean_age": round(wmean(grp, "age"), 1),
                     "pct_too_little": round(wmean(grp, "too_little") * 100, 1),
                     "n": len(grp)})
f6 = pd.DataFrame(rows).sort_values(["cohort", "mean_age"])
f6.to_csv(out("fig6_gss_cohort_tracking.csv"), index=False)
print(f"  cohorts tracked: {sorted(f6.cohort.unique())}")
print("  within-cohort decline example (1960s):")
ex = f6[f6.cohort == 1960]
print(f"       age {ex.mean_age.iloc[0]:.0f} = {ex.pct_too_little.iloc[0]:.1f}%  ->  "
      f"age {ex.mean_age.iloc[-1]:.0f} = {ex.pct_too_little.iloc[-1]:.1f}%")


# ════════════════════════════════════════════════════════════════════════════
# EXTENDED DATA 1 — Implied Total Fertility Rate (both scenarios)
# ════════════════════════════════════════════════════════════════════════════
print("\n" + "=" * 76)
print("EXTENDED DATA 1: Implied Total Fertility Rate")
print("=" * 76)

def tfr_series(fert_df):
    out_ = {}
    for _, r in fert_df.iterrows():
        y = int(r["Year"])
        if 2025 <= y <= 2075:
            out_[y] = sum(r[a] for a in range(15, 50)) / 1000.0
    return out_

tfr_med, tfr_low = tfr_series(ft_med), tfr_series(ft_low)
ed1 = pd.DataFrame({
    "year": YEARS,
    "tfr_baseline_medium":   [round(tfr_med[y], 4) for y in YEARS],
    "tfr_counterfactual_low": [round(tfr_low[y], 4) for y in YEARS],
})
ed1.to_csv(out("extdata1_implied_tfr.csv"), index=False)
print(f"  Baseline TFR: 2025 = {tfr_med[2025]:.2f}  ->  2075 = {tfr_med[2075]:.2f}")
print(f"  Low-fert TFR: 2025 = {tfr_low[2025]:.2f}  ->  2075 = {tfr_low[2075]:.2f}   (paper: ~1.6 vs ~1.1)")


# ════════════════════════════════════════════════════════════════════════════
# EXTENDED DATA 2 — CES 2024 environmental policy support by age (4 panels)
# ════════════════════════════════════════════════════════════════════════════
print("\n" + "=" * 76)
print("EXTENDED DATA 2: CES 2024 policy support by single year of age")
print("=" * 76)

items = {"326a": "EPA Regulate CO2", "326b": "Renewable Electricity",
         "326c": "Clean Air & Water Act", "326d": "Limit Fossil Fuel Production"}
ed2 = d_policy[["age"] + list(items)].rename(columns=items)
ed2.to_csv(out("extdata2_ces2024_policy_by_age.csv"), index=False)
for col, label in items.items():
    b1, _ = np.polyfit(d_policy["age"], d_policy[col], 1)
    print(f"  {label:<28} age slope = {b1:.3f} pp/yr")

print("\n" + "=" * 76)
print(f"DONE. All replication outputs written to: {OUT}")
print("=" * 76)
