"""STARTER lexicons for exploration only (M0). The validated lexicon is built in M1/M2."""

STARTER_HEDGES = [
    "cannot be excluded", "cannot be ruled out", "cannot exclude", "not excluded", "cannot rule out",
    "possible", "possibly", "probable", "probably", "likely", "suspicious", "suspect", "questionable",
    "equivocal", "suggest", "suggestive", "concern for", "consistent with", "compatible with", "versus",
    "differential", "borderline", "uncertain", "may represent", "may be", "might", "could be", "could represent",
    "cannot be entirely", "not entirely excluded", "if any",
]

# Candidate finding groups: regex on lower-cased text. Exploratory; refined in M1.
FINDING_GROUPS = {
    "cardiomegaly": r"cardiomegaly|enlarged (heart|cardiac)|(heart|cardiac (silhouette|shadow)).{0,30}enlarg",
    "pleural_effusion": r"effusion",
    "pneumonia_infection": r"pneumonia|infect",
    "consolidation": r"consolidat",
    "atelectasis": r"atelecta",
    "opacity": r"opacit",
    "nodule_mass": r"nodul|\bmass(es)?\b",
    "granuloma": r"granulom",
    "edema_congestion": r"edema|congestion",
    "pneumothorax": r"pneumothora",
    "emphysema_copd": r"emphysema|copd|chronic obstructive|hyperinfl|hyperdisten",
    "fracture": r"fractur",
}
NEGATION = r"\b(no|without|negative for|absence of|free of|not seen|resolved)\b"
