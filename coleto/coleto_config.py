#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Authors: Christof Schöch, Erik Ketzan, 2016-2026.
from __future__ import annotations

"""
Handles configuration loading and run metadata.

Provides:
  load()        — reads config.yaml and returns a Config
  make_config() — constructs a Config from keyword arguments (notebook use)
  write_metadata() — writes run-metadata.json to the output directory

Part of coleto, see: https://github.com/dh-trier/coleto.
"""


import codecs
import hashlib
import json
import os
import platform
import importlib.metadata
from dataclasses import dataclass
from datetime import datetime, timezone
from os.path import basename, join

import yaml

from coleto import ColetoConfigError

COLETO_VERSION = "0.2.2"
OUTPUT_SCHEMA_VERSION = "0.2.2"
PAIRING_THRESHOLD = 0.4
TRANSPOSITION_MIN_WORDS = 8

# Languages with a Punkt tokenizer model shipped by NLTK.
SUPPORTED_LANGUAGES = {
    "en", "fr", "de", "cs", "da", "nl", "et", "fi",
    "el", "it", "nb", "pl", "pt", "ru", "sl", "es", "sv", "tr",
}

# Languages that have been systematically tested with coleto.
# Others in SUPPORTED_LANGUAGES use NLTK Punkt but results have not been
# validated — sentence-splitting quality should be verified on a text sample.
TESTED_LANGUAGES = {"en", "fr", "de"}


@dataclass(frozen=True)
class Config:
    """Immutable, fully-resolved configuration for one coleto run."""
    # User settings
    dataset: str
    version1: str
    version2: str
    language: str
    smoothing: bool
    levenshtein_cutoff: int
    transposition_threshold: float
    debug_diff_output: bool
    input_encoding: str | None
    # Directories
    working_directory: str
    dataset_directory: str
    input_directory: str
    output_directory: str
    # Input files (absolute or working-directory-relative paths)
    input_file1: str
    input_file2: str
    # Intermediate files written by preprocessing
    sentences_file1: str
    sentences_file2: str
    # Output CSV files
    analysis_file: str
    levdists_file: str
    simplestatistics_file: str
    complexstatistics_file: str
    # Output chart paths; PNG companions are written with the same stems.
    progressionplot: str
    simpletypesplot: str
    complextypesplot: str
    # Metadata files
    chapter_markers_file: str
    run_metadata_file: str


def _build_config(user_params: dict, working_directory: str = ".") -> Config:
    """Validates user parameters, creates the output directory, and returns a Config."""
    required = {"dataset", "version1", "version2", "language",
                "smoothing", "levenshtein_cutoff"}
    missing = required - set(user_params)
    if missing:
        raise ColetoConfigError(f"Missing required config keys: {sorted(missing)}")

    if user_params["version1"] == user_params["version2"]:
        raise ColetoConfigError("version1 and version2 must be different files.")

    _cutoff = user_params["levenshtein_cutoff"]
    if not isinstance(_cutoff, int) or _cutoff < 0:
        raise ColetoConfigError(
            f"levenshtein_cutoff must be a non-negative integer (got: {_cutoff!r}).")

    _threshold = user_params.get("transposition_threshold", 0.85)
    if not isinstance(_threshold, (int, float)) or not (0.0 <= _threshold <= 1.0):
        raise ColetoConfigError(
            f"transposition_threshold must be a number between 0 and 1 "
            f"(got: {_threshold!r}).")

    _enc = user_params.get("input_encoding") or None
    if _enc:
        try:
            codecs.lookup(_enc)
        except LookupError:
            raise ColetoConfigError(
                f"Unknown encoding '{_enc}'. "
                "Check Python's codec list for valid names (e.g. utf-8, cp1252).")

    _lang = user_params["language"]
    if _lang not in SUPPORTED_LANGUAGES:
        print(
            f"Warning: '{_lang}' is not in coleto's NLTK-supported language list. "
            f"Sentence splitting will fall back to English.\n"
            f"  Supported codes: {sorted(SUPPORTED_LANGUAGES)}\n"
            f"  If your language is not listed, sentence quality may be poor. "
            f"Consider pre-splitting your text into one sentence per line."
        )
    elif _lang not in TESTED_LANGUAGES:
        print(
            f"Note: '{_lang}' has an NLTK Punkt model but has not been systematically "
            f"tested with coleto. Verify sentence-splitting quality on a short sample "
            f"before running a full analysis.\n"
            f"  Well-tested languages: {sorted(TESTED_LANGUAGES)}"
        )

    dataset_dir = join(working_directory, "data", user_params["dataset"])
    input_dir = join(dataset_dir, "input", "")
    output_dir = join(dataset_dir, "output", "")

    input_file1 = join(input_dir, user_params["version1"])
    input_file2 = join(input_dir, user_params["version2"])

    for f in (input_file1, input_file2):
        if not os.path.exists(f):
            raise ColetoConfigError(
                f"Input file not found: {f}\n"
                f"Check the version1/version2 filenames.")

    for f in (input_file1, input_file2):
        ext = os.path.splitext(f)[1].lower()
        if ext not in {".txt", ".md", ".xml"}:
            print(f"Warning: unexpected file type '{ext}' for {basename(f)}. "
                  "Coleto expects plain text files (.txt).")

    if not os.path.exists(output_dir):
        try:
            os.makedirs(output_dir)
        except PermissionError:
            raise ColetoConfigError(
                f"Cannot create output directory: {output_dir}\n"
                "Check that you have write permission.")

    v1_stem = os.path.splitext(basename(input_file1))[0]
    v2_stem = os.path.splitext(basename(input_file2))[0]

    print(f"Version 1 (base):       {user_params['version1']}")
    print(f"Version 2 (comparison): {user_params['version2']}")

    return Config(
        dataset=user_params["dataset"],
        version1=user_params["version1"],
        version2=user_params["version2"],
        language=_lang,
        smoothing=bool(user_params["smoothing"]),
        levenshtein_cutoff=int(_cutoff),
        transposition_threshold=float(_threshold),
        debug_diff_output=bool(user_params.get("debug_diff_output", False)),
        input_encoding=_enc,
        working_directory=working_directory,
        dataset_directory=dataset_dir,
        input_directory=input_dir,
        output_directory=output_dir,
        input_file1=input_file1,
        input_file2=input_file2,
        sentences_file1=join(output_dir, v1_stem + "_split.txt"),
        sentences_file2=join(output_dir, v2_stem + "_split.txt"),
        analysis_file=join(output_dir, "diff-analysis.csv"),
        levdists_file=join(output_dir, "diff-levenshtein-data.csv"),
        simplestatistics_file=join(output_dir, "diff-simple-statistics.csv"),
        complexstatistics_file=join(output_dir, "diff-complex-statistics.csv"),
        progressionplot=join(output_dir, "edits-over-textual-progression.svg"),
        simpletypesplot=join(output_dir, "simple-types-plot.svg"),
        complextypesplot=join(output_dir, "complex-types-plot.svg"),
        chapter_markers_file=join(output_dir, "chapter-markers.json"),
        run_metadata_file=join(output_dir, "run-metadata.json"),
    )


def load() -> Config:
    """Loads config from config.yaml in the project root and returns a Config."""
    print("\n== coleto: loading configuration. ==")
    config_path = join(os.path.dirname(__file__), "..", "config.yaml")
    try:
        with open(config_path, "r", encoding="utf-8") as f:
            user_params = yaml.safe_load(f)
    except FileNotFoundError:
        raise ColetoConfigError(f"config.yaml not found at: {config_path}")
    except yaml.YAMLError as e:
        raise ColetoConfigError(f"config.yaml has a syntax error:\n{e}")

    working_directory = user_params.get("working_directory", ".")
    config = _build_config(user_params, working_directory)
    print("Looking good: configuration loaded.")
    return config


def make_config(
    dataset: str,
    version1: str,
    version2: str,
    language: str = "en",
    smoothing: bool = True,
    levenshtein_cutoff: int = 5,
    transposition_threshold: float = 0.85,
    debug_diff_output: bool = False,
    input_encoding: str | None = None,
    working_directory: str = ".",
) -> Config:
    """Constructs a Config from keyword arguments (for notebook use, bypasses config.yaml)."""
    return _build_config(
        {
            "dataset": dataset,
            "version1": version1,
            "version2": version2,
            "language": language,
            "smoothing": smoothing,
            "levenshtein_cutoff": levenshtein_cutoff,
            "transposition_threshold": transposition_threshold,
            "debug_diff_output": debug_diff_output,
            "input_encoding": input_encoding,
        },
        working_directory,
    )


# =============================================================================
# Run metadata
# =============================================================================

def _sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _dep_version(name: str) -> str:
    try:
        return importlib.metadata.version(name)
    except importlib.metadata.PackageNotFoundError:
        return "unknown"


def write_metadata(config: Config, analysis_result) -> None:
    """
    Writes run-metadata.json to the output directory.

    Records config, input file hashes, run results, and environment (dependency
    versions, Python version, NLTK tokenizer) so that published results can be
    reproduced from the same inputs and settings.
    """
    print("\n== coleto: writing run metadata. ==")

    dep_names = ["pandas", "numpy", "scipy", "Levenshtein",
                 "charset-normalizer", "matplotlib", "PyYAML", "nltk"]

    metadata = {
        "coleto_version": COLETO_VERSION,
        "output_schema_version": OUTPUT_SCHEMA_VERSION,
        "alignment_model": "Coleto/Collatus 0.2",
        "run_timestamp": datetime.now(timezone.utc).isoformat(),
        "config": {
            "dataset": config.dataset,
            "version1": config.version1,
            "version2": config.version2,
            "language": config.language,
            "smoothing": config.smoothing,
            "levenshtein_cutoff": config.levenshtein_cutoff,
            "sentence_pairing_threshold": PAIRING_THRESHOLD,
            "transposition_min_words": TRANSPOSITION_MIN_WORDS,
            "transposition_threshold": config.transposition_threshold,
            "input_encoding": config.input_encoding,
        },
        "input_files": {
            "version1": {
                "filename": config.version1,
                "sha256": _sha256(config.input_file1),
            },
            "version2": {
                "filename": config.version2,
                "sha256": _sha256(config.input_file2),
            },
        },
        "run_results": {
            "total_sentences_v1": analysis_result.total_sentences,
            "num_differences": analysis_result.num_differences,
            "num_transpositions": analysis_result.num_transpositions,
        },
        "environment": {
            "python_version": platform.python_version(),
            "platform": platform.platform(),
            "nltk_tokenizer": "punkt_tab",
            **{f"{pkg}_version": _dep_version(pkg) for pkg in dep_names},
        },
    }

    with open(config.run_metadata_file, "w", encoding="utf-8") as f:
        json.dump(metadata, f, ensure_ascii=False, indent=2)
    print(f"Looking good: run metadata saved to {basename(config.run_metadata_file)}.")
