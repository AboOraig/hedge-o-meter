# Annotation guide (M2)

Open `annotations/m2_sample.csv` (private file, contains report sentences, never commit it) in Excel or a text editor.
Each row is one decision of the extractor about one finding group in one sentence. Judge only the **finding
group named in the `group` column**, not the rest of the sentence. Fill:

**human_polarity**
* `asserted`: the report states the finding is present ("small left effusion", "opacity in the base").
* `negated`: the report states it is absent ("no effusion", "no findings to suggest pneumonia").
* `hedged`: the report expresses doubt about whether this finding is present ("probable effusion", "atelectasis versus scarring").
* `none`: the sentence does not make a statement about this finding (recommendation, history, unrelated word match).

**human_class** (only if `hedged`, else leave empty)
* `probable`: probable, probably, likely.
* `possible`: possible, possibly, questionable, cannot be excluded, not excluded.
* `modal`: may, might, could (represent / be).
* `evidence`: suggestive of, suggests, concern for, suspicious for, suspect.
* `compat`: consistent with, compatible with.
* `diff`: A versus B (differential).

**human_note** (optional): anything odd (e.g. "hedge is about the cause, not the finding").

Rules of thumb
* A hedge on the **cause** of an asserted finding ("opacity, possibly from pleuritis") is `asserted` for the finding it modifies.
* A sentence garbled by XXXX that you cannot interpret: `none`, note "xxxx".
* Do not look at the auto columns while deciding if you can avoid it; fill the human columns first, compare later.
* Aim for about 1 hour. Do not edit the other columns.
