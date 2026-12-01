# Hedge-o-meter

Do radiologists' hedge phrases ("possible", "cannot be excluded", "suspicious for", ...) carry a consistent
numeric meaning? A pre-registered study on the IU chest X-ray collection (NLP + calibrated image uncertainty).

Status: **M0 (data inspection)**. See `docs/` for the plan once written.

## Data licence

The data are **not** part of this repository.
The Kaggle copy (raddar/chest-xrays-indiana-university, derived from NLM Open-i) is labelled
CC BY-NC-ND 4.0: attribution, non-commercial, no derivatives. 

## Setup
```powershell
python -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
pytest -q
python scripts/inspect_data.py --data data/iu_xray --out outputs/m0
```
