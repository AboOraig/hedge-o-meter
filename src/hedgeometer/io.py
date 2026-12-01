"""Loading the IU X-ray CSVs (indiana_reports.csv, indiana_projections.csv). No paths are hard-coded."""
from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

REPORT_COLS = ["uid", "MeSH", "Problems", "image", "indication", "comparison", "findings", "impression"]
PROJ_COLS = ["uid", "filename", "projection"]
TEXT_COLS = ["indication", "comparison", "findings", "impression"]
_XXXX = re.compile(r"X{4,}")


def load_reports(data_dir) -> pd.DataFrame:
    df = pd.read_csv(Path(data_dir) / "indiana_reports.csv")
    missing = [c for c in REPORT_COLS if c not in df.columns]
    if missing:
        raise ValueError(f"indiana_reports.csv is missing columns {missing}; found {list(df.columns)}")
    return df


def load_projections(data_dir) -> pd.DataFrame:
    df = pd.read_csv(Path(data_dir) / "indiana_projections.csv")
    missing = [c for c in PROJ_COLS if c not in df.columns]
    if missing:
        raise ValueError(f"indiana_projections.csv is missing columns {missing}; found {list(df.columns)}")
    return df


def split_mesh(value) -> list[str]:
    """'Cardiomegaly/borderline;Pulmonary Artery/enlarged' -> ['Cardiomegaly/borderline', 'Pulmonary Artery/enlarged']."""
    if not isinstance(value, str) or not value.strip():
        return []
    return [t.strip() for t in value.split(";") if t.strip()]


def split_term(term: str) -> tuple[str, list[str]]:
    """'Cardiomegaly/borderline' -> ('Cardiomegaly', ['borderline']); 'Opacity/lung/base' -> ('Opacity', ['lung','base'])."""
    head, *rest = [p.strip() for p in term.split("/")]
    return head, rest


def count_xxxx(text) -> int:
    return len(_XXXX.findall(text)) if isinstance(text, str) else 0


def n_words(text) -> int:
    return len(text.split()) if isinstance(text, str) else 0


def sentences(text) -> list[str]:
    """Crude sentence split (period/question/exclamation followed by space). Replaced by a proper splitter in M1."""
    if not isinstance(text, str) or not text.strip():
        return []
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s.strip()]
