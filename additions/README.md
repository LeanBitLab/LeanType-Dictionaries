# Added words

One file per language, `<code>.txt` (codes in `languages.tsv`), one word per line, `#` for comments.
The word is added exactly as written. If the web sources contain it, its real frequency is used; otherwise it is accepted but rarely suggested.
Pushing the change to `main` rebuilds that language into a draft release (`pipeline/plan.py`).
