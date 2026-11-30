# HOW-TO for Coleto v0.2.1

Coleto is a text comparison and collation tool written in Python. This document explains how to install and run Coleto, and describes all configuration options and output files.

See also the general information on Coleto in the [README](https://github.com/dh-trier/coleto/blob/main/README.md).

---

## Quick start (returning users)

1. Place your two `.txt` files in `data/{your-dataset}/input/`.
2. Edit `config.yaml`: set `dataset`, `version1`, `version2`, and `language`.
3. Run: `python3 run_coleto.py` from the top-level `coleto/` directory.
4. Find results in `data/{your-dataset}/output/`.

---

## Requirements

Python 3.9 or higher is required. Coleto has been tested with Python 3.9–3.13.

**Note for users of v0.1.0:** The external `wdiff` binary is no longer required. Coleto is pure Python and works on Linux, macOS, and Windows without any non-Python installation.

### Python packages

The following Python packages are required and can be installed via `pip` (see Installation below):

- **pandas** (≥ 1.3): data manipulation and CSV output — https://pandas.pydata.org
- **numpy** (≥ 1.21): numerical operations — https://numpy.org
- **scipy** (≥ 1.7): Savitzky-Golay smoothing for the progression visualization — https://scipy.org
- **Levenshtein** (≥ 0.12): edit distance calculations — https://pypi.org/project/Levenshtein
- **charset-normalizer** (≥ 2.0): input encoding detection — https://pypi.org/project/charset-normalizer
- **matplotlib** (≥ 3.5): SVG and PNG visualizations — https://matplotlib.org
- **pyyaml** (≥ 5.4): configuration file handling — https://pypi.org/project/PyYAML
- **nltk** (≥ 3.6): sentence splitting — https://www.nltk.org

### NLTK language models

After installing the Python packages, download the NLTK Punkt sentence tokenizer model. This is a one-time step:

```
python3 -c "import nltk; nltk.download('punkt_tab')"
```

The model supports all Western European languages and several others (see the `language` parameter below).

---

## Installation

### 1. Get the code

Download the repository as a ZIP archive from GitHub and unzip it, or clone it with Git:

```
git clone https://github.com/dh-trier/coleto.git
```

### 2. Create a virtual environment (recommended)

A virtual environment keeps Coleto's dependencies separate from other Python projects on your system. Skip this step if you prefer to install packages globally.

```
python3 -m venv coleto-env
source coleto-env/bin/activate       # on Linux / macOS
coleto-env\Scripts\activate          # on Windows
```

### 3. Install Python dependencies

From inside the top-level `coleto/` directory:

```
pip install -r requirements.txt
```

### 4. Download the NLTK model

```
python3 -c "import nltk; nltk.download('punkt_tab')"
```

---

## Usage

There are two ways to run Coleto: from the command line, or interactively in the Jupyter Notebook.

### Step 1: Prepare your input files

You will need two `.txt` files of your variant texts — plain text, one file per variant. Coleto automatically detects and converts common encodings (UTF-8, Latin-1, Windows-1252, and others), so no manual conversion is needed in most cases.

Coleto can also run a one-sided comparison where one of the two input files is intentionally empty. This is useful for documenting a text section that exists only in one version, such as a chapter that was entirely added or entirely removed. If Version 1 is empty, all Version 2 content is classified as insertions; if Version 2 is empty, all Version 1 content is classified as deletions. Use this deliberately: an unintentionally empty file usually means the wrong input file was selected.

Coleto comes with four sample datasets in `data/`: Mary Shelley (English), Arthur Conan Doyle (English), Joseph Marie Loaisel de Tréogate (French), and Arthur Schnitzler (German). You can run these immediately without any preparation to verify your installation.

To use your own texts:

1. Create a new directory inside `data/` and give it a name (e.g. `MyDataset`).
2. Inside that directory, create two subdirectories: `input` and `output`.
3. Place your two `.txt` files inside `input/`.

The resulting folder structure should look like this:

```
data/
└── Frankenstein/
    ├── input/
    │   ├── Frankenstein_1818.txt
    │   └── Frankenstein_1831.txt
    └── output/            ← Coleto writes all results here
```

#### Optional: Chapter tagging

To display chapter boundaries as named landmarks on the progression chart, add `[CHAPTER: label]` tags on their own lines in the Version 1 input file:

```
[CHAPTER: Part I]
It was a bright cold day in April, and the clocks were striking thirteen.
...
[CHAPTER: Part II]
The Ministry of Truth, which concerned itself with news, entertainment...
```

Tags can use any label: `[CHAPTER: 1]`, `[CHAPTER: Book Two]`, `[CHAPTER: Livre deuxième]`. They are stripped from the text before processing and do not affect alignment or results. If no tags are present, the progression chart is unaffected.

---

### Step 2: Edit config.yaml

Open `config.yaml` in the top-level `coleto/` directory and set the parameters for your texts. The four parameters you will need to change for every new dataset are highlighted below:

```yaml
working_directory: "."               # do not change
dataset: Frankenstein                # ← name of your folder inside data/
version1: Frankenstein_1818.txt      # ← filename of Version 1 (base/reference text)
version2: Frankenstein_1831.txt      # ← filename of Version 2 (comparison text)
language: en                         # ← two-letter language code (see table below)
smoothing: True
levenshtein_cutoff: 5
transposition_threshold: 0.85
debug_diff_output: false
input_encoding:
```

> **Note:** YAML requires a space after every colon. `key: value` is correct; `key:value` will cause an error.

**Version 1 is the base or reference text; Version 2 is the text being compared against it.** This distinction determines how insertions and deletions are labelled in the output — content present only in Version 2 is an *insertion*; content present only in Version 1 is a *deletion*.

#### Configuration parameters

| Parameter | What to set | Default |
|---|---|---|
| `dataset` | Name of the subfolder inside `data/` containing your texts. | `Doyle` |
| `version1` | Filename of Version 1 (the base/reference text) inside `input/`. | |
| `version2` | Filename of Version 2 (the comparison text) inside `input/`. | |
| `language` | Two-letter code for the language of your texts (see list below). Affects sentence splitting quality. | `en` |
| `smoothing` | `True` or `False`. Smooths the progression chart curve. When `True`, Coleto automatically adapts the smoothing window to the text length, so it can be used for both chapter-level comparisons and full-text comparisons. | `True` |
| `levenshtein_cutoff` | Edits with a Levenshtein distance above this value are classified as `major`; at or below as `minor`. | `5` |
| `transposition_threshold` | Similarity score (0.0–1.0) above which a deleted passage and an inserted passage are reclassified as a transposition. Passages shorter than 8 words are never eligible. | `0.85` |
| `debug_diff_output` | If `true`, writes a JSON dump of all diff items to the output folder for inspection. | `false` |
| `input_encoding` | Force a specific file encoding (e.g. `cp1252`, `latin-1`). Leave blank for automatic detection. | auto |

> **Do not change `working_directory`.**

#### Supported languages

| Code | Language | Code | Language |
|---|---|---|---|
| `en` | English ✓ | `nb` | Norwegian |
| `fr` | French ✓ | `pl` | Polish |
| `de` | German ✓ | `pt` | Portuguese |
| `cs` | Czech | `ru` | Russian |
| `da` | Danish | `sl` | Slovene |
| `nl` | Dutch | `es` | Spanish |
| `et` | Estonian | `sv` | Swedish |
| `fi` | Finnish | `tr` | Turkish |
| `el` | Greek | | |
| `it` | Italian | | |

✓ = systematically tested with coleto. All other codes use NLTK's Punkt tokenizer for that language but results have not been validated — verify sentence-splitting quality on a short sample before running a full analysis. If a code is not in this list, Coleto falls back to English sentence splitting and prints a warning.

---

### Step 3: Run Coleto

#### From the command line

Open a terminal, navigate to the top-level `coleto/` directory, and run:

```
python3 run_coleto.py
```

Watch the progress messages. Each processing step prints a status line. If everything works, you will see `== coleto: All done. ==` and all output files will have been written to `data/{dataset}/output/`.

#### From the Jupyter Notebook

Open `coleto.ipynb` from the top-level `coleto/` directory in Jupyter Lab or Jupyter Notebook. The notebook runs the same pipeline step by step, displaying intermediate results (sentence counts, diff previews, classification breakdowns, and visualizations) inline after each stage. Edit the values in the first code cell instead of editing `config.yaml`.

#### From an IDE

Open `run_coleto.py` in your IDE. Before running, make sure the IDE's working directory is set to the top-level `coleto/` directory (not the `coleto/coleto/` subdirectory). Most IDEs have a "Run configuration" or "Working directory" setting where you can verify this.

---

### Step 4: Inspect the results

All output files are written to `data/{dataset}/output/`:

| File | Description |
|---|---|
| `diff-analysis.csv` | **The main output.** Every textual difference, classified and described. Open directly in Excel or any spreadsheet tool. See field descriptions below. |
| `run-metadata.json` | Machine-readable record of everything needed to reproduce this result: configuration, SHA-256 hashes of both input files, run timestamp, and the version of every dependency. |
| `edits-over-textual-progression.svg` / `.png` | Progression chart across the text. Edit distance for non-script-identifiable, non-transposition edits is shown as blue bars, and sentences with script-identifiable edits as red baseline ticks. Open the SVG in a web browser or vector graphics editor; use the PNG for quick viewing and sharing. If smoothing is enabled, Coleto uses adaptive smoothing for the bar series. Transpositions remain in the CSV/statistics outputs and distribution charts, but are not plotted in this progression chart. |
| `simple-types-plot.svg` / `.png` | Bar chart of script-identifiable edit type frequencies. |
| `complex-types-plot.svg` / `.png` | Bar chart of semantically open and structural edit type frequencies. |
| `diff-levenshtein-data.csv` | Per-sentence cumulated Levenshtein distances by edit category. The progression chart uses the `other` distance column for bars and the `script` column to place ticks for sentences with script-identifiable edits. |
| `diff-simple-statistics.csv` | Frequency counts per edit type. |
| `diff-complex-statistics.csv` | Pivot table of edit type × major/minor Levenshtein class. |
| `chapter-markers.json` | Chapter boundary positions (only meaningful if chapter tags were used). |
| `{version}_split.txt` | Sentence-split intermediate files, one sentence per line. Useful for inspecting how the tokenizer divided the text. |

---

## Troubleshooting

**"Error! Input file not found"**
Check that the filenames in `version1` and `version2` in `config.yaml` exactly match the filenames in your `input/` folder, including capitalisation and the `.txt` extension.

**"Error! There should be exactly 2 files in the input folder" (on older versions)**
The `input/` folder must contain exactly the two `.txt` files named in `version1` and `version2`. Remove any other files (Word documents, `.DS_Store`, etc.) from that folder.

**"Warning: are there really only N sentences?"**
This usually means the text was read as a single block. Check that your `.txt` file contains actual sentence-ending punctuation (`.`, `!`, `?`) and is not a Word document saved as `.txt` with unusual line endings. If characters look garbled, set `input_encoding` in `config.yaml` (e.g. `input_encoding: cp1252`).

**Characters look garbled in the output**
Your input file is probably not UTF-8. Set `input_encoding` in `config.yaml` to the correct encoding. Common values: `cp1252` (Windows Western European), `latin-1` (ISO 8859-1), `cp1250` (Windows Central European).

**The progression chart SVG looks blank or wrong**
Open the same-name PNG companion file first. If the PNG is also blank or wrong, check that the run completed without errors and that the output directory is writable. The SVG can still be opened in a web browser or vector graphics editor when scalable output is needed.

**"No module named X"**
You may not be running Python from the virtual environment. Activate it first (`source coleto-env/bin/activate` on macOS/Linux, `coleto-env\Scripts\activate` on Windows) and then re-run.

---

## What Coleto does

### The pipeline

1. **`coleto_config`** — loads `config.yaml`, validates parameters, generates all file paths, and writes `run-metadata.json` at the end of the run.
2. **`coleto_diff`** extracts chapter tags and splits paragraphs into sentences with NLTK Punkt. It aligns sentences by normalized token keys, then pairs revised sentences by similarity (minimum 0.4), including splits and merges within paragraphs. Each consecutive stretch of changed words in a pair becomes one edit. Unpaired sentences become insertions or deletions. Whole sentences of at least eight tokens can be paired as a transposition when their token sets reach the configured Jaccard similarity. [Shared alignment rules](../ALIGNMENT.md)
3. **`coleto_analyze`** — applies rule-based classification to each diff item (see below), then computes the Levenshtein distance statistics and frequency counts used by the visualizations.
4. **`coleto_viz`** — renders the progression chart and the distribution bar charts as SVG files with PNG companions. The progression chart shows edit distance for non-script-identifiable, non-transposition edits as blue bars and sentences with script-identifiable edits as red baseline ticks. Transpositions are included in the CSV/statistics outputs and distribution charts, but not in the progression chart. If `smoothing` is enabled, the progression chart uses an adaptive Savitzky-Golay window for the bar series, preserving local edit spikes in shorter chapter-level runs while still making longer full-text charts easier to read.

The progression and simple-statistics files retain a dedicated `structural` series for moved sentences. Their `other` totals exclude moves so the series can be summed.

### The analysis step

The main contribution of Coleto is that it takes each individual difference and attempts to describe and categorize it. The following fields are recorded for each difference in `diff-analysis.csv`.

**Positional and quantitative fields**

| Field | Description |
|---|---|
| `itemid` | Human-readable position reference: `{v1_sentence}_{n}` for edits, `{v1_sentence}_ins{n}` for insertions (underscore separator keeps Excel from auto-converting IDs like `1-2` into dates) |
| `v1_position` | 1-based sentence index in Version 1 (all positions are v1-anchored) |
| `version1` | The changed string in Version 1 |
| `version2` | The changed string in Version 2 |
| `lev-dist` | Levenshtein distance between the two strings |
| `lev-dist-class` | `minor` or `major`, based on `levenshtein_cutoff` |
| `lendiff-chars` | Difference in character length (v2 − v1) |
| `lendiff-words` | Difference in word count (v2 − v1) |
| `target_position` | For transpositions only: the v1 boundary where the passage appears in v2 |
| `similarity` | For transpositions only: Jaccard similarity score of the source and target texts |

**Classification fields**

Each difference is assigned a `main-type` (the specific rule that matched) and a `category` (the broader group).

| `main-type` | `category` | Description |
|---|---|---|
| `capitalization` | script-identifiable | Strings differ only in upper/lower case |
| `whitespace` | script-identifiable | Strings differ only in whitespace |
| `italics` | script-identifiable | Strings differ only in italic markers (`*` or `_`) |
| `punctuation` | script-identifiable | Strings differ only in punctuation |
| `hyphenation` | script-identifiable | Strings differ only in hyphenation (e.g. `mark-up` vs `markup`) |
| `numbers` | script-identifiable | Difference changes numeric content, including short digit-to-word changes |
| `combined` | script-identifiable | Combination of case, spacing, italic-marker or punctuation changes |
| `insertion` | other | String 1 is empty (new content in Version 2) |
| `deletion` | other | String 2 is empty (content removed in Version 2) |
| `condensation` | other | String 2 is more than 3 characters shorter than String 1 |
| `expansion` | other | String 2 is more than 3 characters longer than String 1 |
| `substitution` | other | Replacement of similar length after the preceding rules have been tried |
| `transposition` | other | The passage appears to have moved within the text. Each transposition is one row: `version1` holds the source text, `version2` holds the target text, and `target_position` records where the passage appears in v2. |

---

## For developers

The four modules expose a clean Python API and can be used without the command-line runner:

```python
from coleto import coleto_config, coleto_diff, coleto_analyze, coleto_viz

config = coleto_config.make_config(dataset="MyDataset", version1="v1.txt", version2="v2.txt")
prep   = coleto_diff.preprocess(config)
edits, transpositions = coleto_diff.diff(config, prep)
result = coleto_analyze.analyze(config, edits, transpositions, prep)
coleto_viz.visualize(config, result)
coleto_config.write_metadata(config, result)
```

Errors are reported as typed exceptions (`ColetoConfigError`, `ColetoInputError`, `ColetoNoDifferencesError`) importable from the `coleto` package, so they can be caught in scripts that run multiple comparisons in a loop without killing the interpreter on a single failure.
