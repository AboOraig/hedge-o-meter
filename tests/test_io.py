import pandas as pd

from hedgeometer.io import count_xxxx, sentences, split_mesh, split_term


def test_split_mesh():
    assert split_mesh("Cardiomegaly/borderline;Pulmonary Artery/enlarged") == ["Cardiomegaly/borderline", "Pulmonary Artery/enlarged"]
    assert split_mesh("normal") == ["normal"]
    assert split_mesh(float("nan")) == [] and split_mesh("") == []


def test_split_term():
    assert split_term("Cardiomegaly/borderline") == ("Cardiomegaly", ["borderline"])
    assert split_term("Opacity/lung/base") == ("Opacity", ["lung", "base"])
    assert split_term("normal") == ("normal", [])


def test_xxxx_and_sentences():
    assert count_xxxx("There are no XXXX of a pleural effusion. XXXX XXXX.") == 3
    assert count_xxxx(float("nan")) == 0
    assert sentences("No focal consolidation. There is no pneumothorax.") == ["No focal consolidation.", "There is no pneumothorax."]
    assert sentences(float("nan")) == []


def test_inspect_script_on_synthetic_data(tmp_path):
    import subprocess, sys, json
    from pathlib import Path
    from PIL import Image
    d = tmp_path / "d"; (d / "images_normalized").mkdir(parents=True)
    pd.DataFrame({
        "uid": [1, 2, 3],
        "MeSH": ["normal", "Cardiomegaly/borderline;Pulmonary Artery/enlarged", "normal"],
        "Problems": ["normal", "Cardiomegaly;Pulmonary Artery", "normal"],
        "image": ["a", "b", "c"], "indication": ["x", "y", "z"], "comparison": ["None.", "None.", None],
        "findings": ["No XXXX of effusion. Pneumonia cannot be excluded.", "Borderline cardiomegaly. Clear lungs.", None],
        "impression": ["Normal chest x-XXXX.", "No acute findings.", "Possible small effusion."],
    }).to_csv(d / "indiana_reports.csv", index=False)
    pd.DataFrame({"uid": [1, 1, 2, 3], "filename": ["1_f.png", "1_l.png", "2_f.png", "3_l.png"],
                  "projection": ["Frontal", "Lateral", "Frontal", "Lateral"]}).to_csv(d / "indiana_projections.csv", index=False)
    for f in ["1_f.png", "1_l.png", "2_f.png"]:
        Image.new("L", (32, 24)).save(d / "images_normalized" / f)
    repo = Path(__file__).resolve().parents[1]
    r = subprocess.run([sys.executable, str(repo / "scripts" / "inspect_data.py"), "--data", str(d), "--out", str(tmp_path / "o")],
                       capture_output=True, text=True, cwd=repo, env={**__import__("os").environ, "PYTHONPATH": str(repo / "src")})
    assert r.returncode == 0, r.stderr
    S = json.loads((tmp_path / "o" / "m0_summary.json").read_text())
    assert S["n_reports"] == 3 and S["projection_files_missing_on_disk"] == 1
    assert S["reports_without_findings_and_impression"] == 0
    assert S["starter_hedge_counts"]["possible"]["reports"] == 1
    assert S["uids_with_frontal_pct"] == 66.67


def test_peek_script(tmp_path):
    import subprocess, sys, os
    from pathlib import Path
    d = tmp_path / "d"; d.mkdir()
    pd.DataFrame({"uid": [1, 2], "MeSH": ["Pleural Effusion/small", "normal"], "Problems": ["x", "normal"], "image": ["a", "b"],
                  "indication": ["x", "y"], "comparison": ["None.", "None."],
                  "findings": ["Small left pleural effusion. No pneumothorax.", "Possible pneumonia."],
                  "impression": ["Effusion.", "Normal."]}).to_csv(d / "indiana_reports.csv", index=False)
    repo = Path(__file__).resolve().parents[1]
    r = subprocess.run([sys.executable, str(repo / "scripts" / "peek_hedges.py"), "--data", str(d), "--out", str(tmp_path / "o")],
                       capture_output=True, text=True, cwd=repo, env={**os.environ, "PYTHONPATH": str(repo / "src")})
    assert r.returncode == 0, r.stderr
    md = (tmp_path / "o" / "finding_groups.md").read_text()
    assert "| pleural_effusion | 1 | 1 |" in md and "| pneumothorax | 0 | 1 | 0 | 1 | 0 |" in md
    assert "<<Possible>>" in (tmp_path / "o" / "hedge_sample.txt").read_text()
