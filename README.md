# Coleto

<img src="docs/coleto_logo.png" alt="Coleto logo" width="144" height="144">

Coleto is a collation tool in Python for the comparison of two variant texts, created for digital humanities research. For users desiring a collation app with no coding involved, please try the [Collatus app](https://github.com/erikannotations/collatus-app).

Coleto takes two similar but not identical versions of a text as input, identifies all passages with differences between the two versions, attempts to describe and classify each difference, and visualizes the results. The first version of Coleto was applied in [Erik Ketzan and Christof Schöch, "Classifying and Contextualizing Edits in Variants with Coleto: Three Versions of Andy Weir's *The Martian*," *Digital Humanities Quarterly* 15:4 (2021)](http://digitalhumanities.org/dhq/vol/15/4/000579/000579.html).

Coleto identifies 1,944 differences between the included 1818 and 1831 editions of Mary Shelley’s *Frankenstein*, including their front matter. The demo uses straight quotation marks and apostrophes in both texts. The chart follows the sentences of the 1818 edition from left to right. Blue peaks show where the editions diverge most by smoothed edit distance. Red marks locate sentences with script-identifiable changes such as punctuation and capitalization.

![Edit distance across Frankenstein, with the 1818 edition as the reference and 1831 as the comparison](docs/frankenstein-progression.png)

The CSV lets readers inspect individual edits. These selected title-page rows show how the punctuation of the title changed and how the later edition names Shelley as the author.

| 1818 edition | 1831 edition | Coleto classification |
| --- | --- | --- |
| FRANKENSTEIN; | FRANKENSTEIN: | punctuation |
| IN THREE VOLUMES. | | deletion |
| | BY MARY W. SHELLEY. | insertion |

Coleto has language support for texts in: English, French, German, Czech, Danish, Dutch, Estonian, Finnish, Greek, Italian, Norwegian, Polish, Portuguese, Russian, Slovene, Spanish, Swedish, Turkish. The sentence tokenizer has been systematically tested in English, French, and German; other supported languages use the same NLTK Punkt model but results should be verified on a short text sample.

## Publications using Coleto

- Koeser, Rebecca Sutton, Mary Naydan, Laure Thompson, and Meredith Martin. “Princeton Prosody, from Archive to Dataset.” *Journal of Cultural Analytics* 11, no. 4 (2026). [DOI 10.22148/jca.1431](https://doi.org/10.22148/jca.1431).
- Ketzan, Erik, and Christof Schöch. “Classifying and Contextualizing Edits in Variants with Coleto: Three Versions of Andy Weir’s *The Martian*.” *Digital Humanities Quarterly* 15, no. 4 (2021). [DOI 10.63744/a677sf4c5m6j](https://doi.org/10.63744/a677sf4c5m6j). [Full text](https://dhq.digitalhumanities.org/vol/15/4/000579/000579.html).

## How to use Coleto

The user downloads the code from GitHub, then places two `.txt` files into the correct folder. Then, the user has a choice: 

1) for a more user-friendly experience, run all code from the included Jupyter Notebook named coleto.ipynb

or

2) to work directly with the Python scripts, the users adjusts the `config.yaml` file to point Coleto to the correct folder and language, then runs a single command (run_coleto.py).

For full requirements and installation instructions, see the [user guide](docs/HOWTO.md).

## Comparing Frankenstein

Select `Frankenstein` as the dataset, `Frankenstein_1818.txt` as Version 1, `Frankenstein_1831.txt` as Version 2, and `en` as the language in the notebook or in `config.yaml`. The two complete editions are included in [the sample dataset](data/Frankenstein/input).

## What's new in v0.2.2

Coleto now shares its alignment model with [Collatus](https://github.com/erikannotations/collatus-app). It pairs revised sentences by similarity, handles sentence splits and merges, and groups consecutive changed words into one edit. In new results, `combined` covers multiple typographical changes, `substitution` replaces the historical `tbc` label, and transpositions have category `other`. See the [alignment rules and benchmark counts](ALIGNMENT.md).

## Changes in v0.2.1

Version 0.2.1 is a complete rewrite of v0.1.0. The core methodology — rule-based, classical methods, no machine learning — is unchanged.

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

* v0.2.2. Shared Coleto/Collatus alignment model, revised edit classifications, and a demo comparing the 1818 and 1831 editions of *Frankenstein*.
* v0.2.1. Typed pipeline objects, in-memory data flow, `run-metadata.json`, matplotlib visualizations, cleaner CSV schema.
* v0.2.0. Pure-Python pipeline, transposition detection, chapter tagging, Jupyter Notebook, consolidated codebase. DOI: forthcoming.
* v0.1.0 (codename "Martian release"). First official release. DOI: [10.5281/zenodo.4569328](https://doi.org/10.5281/zenodo.4569328).

## Context

Coleto has been developed by Christof Schöch (Trier University, Germany) and Erik Ketzan (King's College London, UK), for digital humanities research of literary and historical variant texts.
