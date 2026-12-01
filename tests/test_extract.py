import pandas as pd
import pytest

from hedgeometer.extract import extract_sentence, report_status


def ex(s):
    return [(x.group, x.polarity, x.cue_class) for x in extract_sentence(1, "impression", 0, s)]


def test_probable_hedge():
    assert ex("Probable small bilateral pleural effusions.") == [("effusion", "hedged", "probable")]


def test_negated_suggest_is_not_a_hedge():
    r = ex("There is no focal airspace opacity to suggest a pneumonia.")
    assert ("opacity", "negated", "") in r and ("consolidation_pneumonia", "negated", "") in r
    assert all(p != "hedged" for _, p, _ in r)


def test_no_suspicious_is_negation():
    assert ex("No suspicious pulmonary nodules.") == [("nodule_mass", "negated", "")]


def test_negation_inherited_over_list():
    r = ex("No focal consolidation, suspicious pulmonary opacity, pleural effusion, or pneumothorax.")
    assert {g for g, p, _ in r} == {"consolidation_pneumonia", "opacity", "effusion", "pneumothorax"}
    assert all(p == "negated" for _, p, _ in r)


def test_but_resets_negation():
    r = dict((g, p) for g, p, _ in ex("No pleural effusion but possible small pneumothorax."))
    assert r == {"effusion": "negated", "pneumothorax": "hedged"}


def test_differential_both_sides():
    r = ex("Mild streaky opacity lateral right lung, atelectasis versus scarring.")
    assert ("opacity", "asserted", "") in r and ("atelectasis", "hedged", "diff") in r


def test_hedge_on_cause_not_on_finding():
    r = ex("Patchy right lower lobe airspace disease may be due to atelectasis or infiltrate.")
    assert ("opacity", "asserted", "") in r
    assert ("atelectasis", "hedged", "modal") in r and ("consolidation_pneumonia", "hedged", "modal") in r


def test_compat_and_postnegation_and_borderline():
    assert ex("Findings consistent with pneumonia.") == [("consolidation_pneumonia", "hedged", "compat")]
    assert ex("Pleural effusion is not seen.") == [("effusion", "negated", "")]
    assert ex("Borderline cardiomegaly.") == [("cardiomegaly", "asserted", "")]


def test_cannot_exclude_is_hedge_not_negation():
    assert ex("Cannot exclude small pneumothorax.") == [("pneumothorax", "hedged", "possible")]


def test_no_change_is_not_negation():
    assert ex("No interval change in the small pleural effusion.") == [("effusion", "asserted", "")]


def test_flags():
    x = extract_sentence(1, "impression", 0, "Probable XXXX residual left pneumothorax.")[0]
    assert x.polarity == "hedged" and "xxxx" in x.flags
    y = extract_sentence(1, "impression", 0, "If there is concern for fracture consider rib series.")[0]
    assert y.polarity == "hedged" and "recommendation" in y.flags


def test_report_status_conflict_and_eligible():
    st = pd.DataFrame(extract_sentence(1, "findings", 0, "Possible pneumonia.") + extract_sentence(1, "impression", 0, "Pneumonia.")
                      + extract_sentence(2, "impression", 0, "Probable small pleural effusions."))
    rs = report_status(st).set_index(["uid", "group"])
    assert rs.loc[(1, "consolidation_pneumonia"), "status"] == "conflict"
    assert rs.loc[(2, "effusion"), "status"] == "hedged" and rs.loc[(2, "effusion"), "eligible"]


def test_descriptive_vs_diagnosis_kept_apart():
    r = ex("The lungs are hyperinflated, compatible with obstructive pulmonary disease and emphysema.")
    assert ("hyperinflation", "asserted", "") in r and ("emphysema_copd", "hedged", "compat") in r
    r = ex("Cardiomegaly, vascular congestion and probable mild interstitial edema.")
    assert ("vascular_congestion", "asserted", "") in r and ("edema", "hedged", "probable") in r


def test_run_extract_and_annotation_scripts(tmp_path):
    import os, subprocess, sys
    from pathlib import Path
    d = tmp_path / "d"; d.mkdir()
    n = 60
    pd.DataFrame({"uid": range(n), "MeSH": ["Pleural Effusion/small" if i % 2 else "normal" for i in range(n)],
                  "Problems": ["x"] * n, "image": ["a"] * n, "indication": ["x"] * n, "comparison": ["None."] * n,
                  "findings": ["No pneumothorax. Probable small pleural effusions." if i % 2 else "No pleural effusion. Opacity in the base." for i in range(n)],
                  "impression": ["Cannot exclude atelectasis. Cardiomegaly." for _ in range(n)]}).to_csv(d / "indiana_reports.csv", index=False)
    repo = Path(__file__).resolve().parents[1]; env = {**os.environ, "PYTHONPATH": str(repo / "src")}
    r = subprocess.run([sys.executable, str(repo / "scripts" / "run_extract.py"), "--data", str(d), "--out", str(tmp_path / "m1")], capture_output=True, text=True, cwd=repo, env=env)
    assert r.returncode == 0, r.stderr
    assert "| effusion |" in (tmp_path / "m1" / "m1_summary.md").read_text()
    r = subprocess.run([sys.executable, str(repo / "scripts" / "make_annotation_sample.py"), "--data", str(d), "--m1", str(tmp_path / "m1"), "--out", str(tmp_path / "a" / "s.csv"),
                        "--n-hedged", "10", "--n-negated", "5", "--n-asserted", "5"], capture_output=True, text=True, cwd=repo, env=env)
    assert r.returncode == 0, r.stderr
    a = pd.read_csv(tmp_path / "a" / "s.csv")
    assert {"sentence", "human_polarity", "human_class"} <= set(a.columns) and len(a) >= 10
