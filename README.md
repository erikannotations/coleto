# Coleto

Coleto is a collation tool for the comparison of two variant texts, created for the purpose of Computational Literary Studies, where texts may exist in more than one version and it is of interest to compare them systematically.

Coleto takes two similar but not identical versions of a text as input, identifies all passages with differences between the two versions, attempts to describe and classify each difference, and visualizes the results. The first version of Coleto was applied in [Erik Ketzan and Christof Schöch, "Classifying and Contextualizing Edits in Variants with Coleto: Three Versions of Andy Weir's *The Martian*," *Digital Humanities Quarterly* 15:4 (2021)](http://digitalhumanities.org/dhq/vol/15/4/000579/000579.html).

The following image demonstrates Coleto 0.2.1, showing the textual variation between a chapter of the self-published science fiction novel, *There is no Antimemetics Division*, by Sam Hughes, and the same chapter in the professionally released novel. As can be seen, the most major textual changes to this chapter occur near the chapter's end, where a large insertion occurs. Coleto also shows where minor, specific edits such as capitalization and punctuation (script-identifiable edits) occur:

![Coleto progression visualization](https://raw.githubusercontent.com/erikannotations/coleto/docs/coleo_0.2.1_sample_image.png)

Coleto also generates a .csv spreadsheet of the differences between the texts. Here, the scholar can inspect the textual variation between the self-published and professionally released versions of this science fiction story more closely. Note how a character name changed, as well as a major insertion:

![Coleto diff table](https://raw.githubusercontent.com/erikannotations/coleto/docs/coleto_0.2.1_difftable_sample.png)

Coleto has language support for texts in: English, French, German, Czech, Danish, Dutch, Estonian, Finnish, Greek, Italian, Norwegian, Polish, Portuguese, Russian, Slovene, Spanish, Swedish, Turkish. The sentence tokenizer has been systematically tested in English, French, and German; other supported languages use the same NLTK Punkt model but results should be verified on a short text sample.

## How to use Coleto

The user downloads the code from GitHub, then places two `.txt` files into the correct folder. Then, the user has a choice: 

1) for a more user-friendly experience, run all code from the included Jupyter Notebook named coleto.ipynb

or

2) to work directly with the Python scripts, the users adjusts the `config.yaml` file to point Coleto to the correct folder and language, then runs a single command (run_coleto.py).

For full requirements, installation, and instructions, see [HOWTO](https://github.com/erikannotations/coleto_0.2.0/blob/main/docs/HOWTO.md).

## What's new in v0.2.1

Version 0.2.1 is a complete rewrite since v0.1.0. The core methodology — rule-based, classical methods, no machine learning — is unchanged.

**Pipeline**

- **wdiff replaced with pure Python diffing.** The dependency on the external `wdiff` binary has been removed entirely. Text alignment now uses Python's standard `difflib.SequenceMatcher`, which performs LCS-based alignment at the sentence level before doing a second word-level pass within each changed sentence pair. This eliminates the alignment drift that previously occurred when one variant contained large insertions or deletions, and makes Coleto fully cross-platform (Linux, macOS, Windows) with no non-Python installation required.
- **Transposition detection.** A third diff pass compares unmatched deletion blocks against unmatched insertion blocks using Jaccard similarity on lowercased word sets. Only passages of 8 or more words are eligible, preventing false positives from short repeated phrases. Moved passages that exceed the similarity threshold (default: 0.85) are reclassified as transpositions and reported in the analysis CSVs and distribution charts.
- **Language-aware sentence splitting.** The sentence tokenizer passes the configured language to NLTK's Punkt tokenizer, improving sentence boundary detection across all supported languages.
- **Chapter tagging.** Users can optionally annotate chapter boundaries in the input text using `[CHAPTER: label]` tags on their own lines. These are stripped before processing and rendered as named landmarks on the x-axis of the progression visualization.
- **One-sided comparisons.** Coleto accepts an intentionally empty Version 1 or Version 2 file, allowing entirely new or entirely removed sections to be processed as insertion-only or deletion-only comparisons.
- **Adaptive progression smoothing.** The progression chart automatically scales its smoothing window to the length of the text, preserving local spikes in chapter-level comparisons while still smoothing longer full-text runs.
- **Sentences with script-identifiable edits.** The progression chart now marks sentences containing script-identifiable edits with red ticks along the baseline, rather than plotting script-identifiable edits as a stacked Levenshtein-distance series. This makes typographic, punctuation, capitalization, whitespace, hyphenation, and number edits visible even when their edit distances are small.

**Outputs**

- Output tables are CSV (`.csv`), opening directly in Excel and most spreadsheet tools without import configuration. Charts are written as SVG files with same-name PNG companion files for easier viewing and sharing.
- **`run-metadata.json`.** Each run produces a metadata file capturing everything needed to reproduce a published result: the exact configuration, SHA-256 hashes of both input files, run timestamp, and the version of every dependency (pandas, numpy, scipy, NLTK, etc.).


**Codebase**

- Consolidated into 4 modules (`coleto_config`, `coleto_diff`, `coleto_analyze`, `coleto_viz`) plus a thin pipeline runner (`run_coleto.py`).
- A Jupyter Notebook (`coleto.ipynb`) provides an interactive interface to the same pipeline, displaying intermediate results at each step.
- Coleto can be used as a Python library; errors are raised as typed exceptions rather than terminating the interpreter.
- UTF-8 encoding specified explicitly throughout, preventing silent failures on accented characters.

## Development status

Coleto is research software under active development.

### Version history

* v0.2.1. Typed pipeline objects, in-memory data flow, `run-metadata.json`, matplotlib visualizations, cleaner CSV schema.
* v0.2.0. Pure-Python pipeline, transposition detection, chapter tagging, Jupyter Notebook, consolidated codebase. DOI: forthcoming.
* v0.1.0 (codename "Martian release"). First official release. DOI: [10.5281/zenodo.4569328](https://doi.org/10.5281/zenodo.4569328).

## Context

Coleto has been developed by Christof Schöch (Trier University, Germany) and Erik Ketzan (King's College London, UK), for digital humanities research of literary and historical variant texts.
