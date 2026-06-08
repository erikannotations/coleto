#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Authors: Christof Schöch, Erik Ketzan, 2016-2026.
from __future__ import annotations

"""
Handles edit classification and all statistical analysis.

analyze() is the single entry point. It runs classification, progression
statistics, and distribution statistics entirely in memory, then writes
the output CSVs as terminal save steps. Returns an AnalysisResult.

Classification rules (in priority order):
  insertion, deletion → zero-length version1/version2
  capitalization      → texts equal when lowercased
  whitespace          → equal after stripping spaces
  italics             → equal after stripping * and _
  punctuation         → equal after stripping punctuation characters
  hyphenation         → equal after stripping hyphens, en-dashes, and spaces
  numbers             → digit-only difference or digit/word-form change
  condensation        → version1 more than 3 characters longer than version2
  expansion           → version2 more than 3 characters longer than version1
  tbc                 → none of the above

Transpositions are received as TranspositionPair objects and classified
directly into the structural category — no special filtering is needed.

Part of coleto, see: https://github.com/dh-trier/coleto.
"""


import re
from dataclasses import dataclass
from os.path import basename

import Levenshtein as lev
import numpy as np
import pandas as pd

from coleto import ColetoNoDifferencesError
from coleto.coleto_config import Config
from coleto.coleto_diff import Edit, PreprocessResult, TranspositionPair


# =============================================================================
# Data model
# =============================================================================

@dataclass
class AnalysisResult:
    """All in-memory outputs of the analysis step, consumed by viz and metadata."""
    classification_df: pd.DataFrame
    progression_df: pd.DataFrame
    simple_stats: pd.DataFrame
    complex_stats: pd.DataFrame
    chapter_markers: dict[int, str]
    total_sentences: int
    num_differences: int
    num_transpositions: int


# =============================================================================
# Classification
# =============================================================================

# Built from chr() to avoid literal non-ASCII characters in source:
# some editors normalise straight quotes to curly, corrupting regex delimiters.
_PUNCT_STRIP_RE = re.compile(
    chr(91)                  # [
    + chr(34)                # "
    + chr(44)                # ,
    + chr(39)                # '
    + chr(59)                # ;
    + chr(58)                # :
    + chr(33)                # !
    + chr(63)                # ?
    + chr(46)                # .
    + chr(40)                # (
    + chr(41)                # )
    + chr(92) + chr(91)      # \[
    + chr(92) + chr(93)      # \]
    + chr(0x201c)            # "
    + chr(0x201d)            # "
    + chr(0x2018)            # '
    + chr(0x2019)            # '
    + chr(0x201e)            # „
    + chr(0x2013)            # –
    + chr(0x2014)            # —
    + chr(93)                # ]
)

_COLUMNS = [
    "itemid", "v1_position", "version1", "version2",
    "main-type", "category",
    "lev-dist", "lev-dist-class",
    "lendiff-chars", "lendiff-words",
    "target_position", "similarity",
]


def _classify_edit(edit: Edit, lev_cutoff: int) -> dict:
    v1, v2 = edit.version1, edit.version2

    if len(v1) == 0:
        main_type, category = "insertion", "other"
    elif len(v2) == 0:
        main_type, category = "deletion", "other"
    elif v1.lower() == v2.lower():
        main_type, category = "capitalization", "script-identifiable"
    elif v1.replace(" ", "") == v2.replace(" ", ""):
        main_type, category = "whitespace", "script-identifiable"
    elif re.sub(r"[*_]", "", v1) == re.sub(r"[*_]", "", v2):
        main_type, category = "italics", "script-identifiable"
    elif _PUNCT_STRIP_RE.sub("", v1) == _PUNCT_STRIP_RE.sub("", v2):
        main_type, category = "punctuation", "script-identifiable"
    elif re.sub(r"[-–\s]", "", v1) == re.sub(r"[-–\s]", "", v2):
        main_type, category = "hyphenation", "script-identifiable"
    elif (
        (set(re.findall(r"\d+", v1)) != set(re.findall(r"\d+", v2))
         and re.sub(r"\d+", "", v1).strip() == re.sub(r"\d+", "", v2).strip())
        or (
            max(len(v1.split()), len(v2.split())) <= 3
            and (re.match(r"^\d", v1) or re.match(r"^\d", v2))
        )
    ):
        main_type, category = "numbers", "script-identifiable"
    elif len(v1) > len(v2) + 3:
        main_type, category = "condensation", "other"
    elif len(v2) > len(v1) + 3:
        main_type, category = "expansion", "other"
    else:
        main_type, category = "tbc", "other"

    lev_dist = lev.distance(v1, v2)
    return {
        "itemid": edit.itemid,
        "v1_position": edit.v1_position,
        "version1": v1,
        "version2": v2,
        "main-type": main_type,
        "category": category,
        "lev-dist": lev_dist,
        "lev-dist-class": "major" if lev_dist > lev_cutoff else "minor",
        "lendiff-chars": len(v2) - len(v1),
        "lendiff-words": len(re.findall(r"\w+", v2)) - len(re.findall(r"\w+", v1)),
        "target_position": None,
        "similarity": None,
    }


def _classify_transposition(t: TranspositionPair, lev_cutoff: int) -> dict:
    lev_dist = lev.distance(t.source_text, t.target_text)
    return {
        "itemid": t.source_itemid,
        "v1_position": t.source_position,
        "version1": t.source_text,
        "version2": t.target_text,
        "main-type": "transposition",
        "category": "structural",
        "lev-dist": lev_dist,
        "lev-dist-class": "major" if lev_dist > lev_cutoff else "minor",
        "lendiff-chars": len(t.target_text) - len(t.source_text),
        "lendiff-words": (
            len(re.findall(r"\w+", t.target_text))
            - len(re.findall(r"\w+", t.source_text))
        ),
        "target_position": t.target_position,
        "similarity": t.similarity,
    }


def _classify(
    edits: list[Edit],
    transpositions: list[TranspositionPair],
    lev_cutoff: int,
) -> pd.DataFrame:
    if not edits and not transpositions:
        raise ColetoNoDifferencesError(
            "No differences were passed to the classifier."
        )
    rows = [_classify_edit(e, lev_cutoff) for e in edits]
    rows += [_classify_transposition(t, lev_cutoff) for t in transpositions]
    df = pd.DataFrame(rows, columns=_COLUMNS)
    print(f"Looking good: {len(df)} differences have been classified.")
    return df


# =============================================================================
# Progression statistics
# =============================================================================

def _compute_progression(df: pd.DataFrame, total_sentences: int) -> pd.DataFrame:
    """
    Sums Levenshtein distances per v1 sentence position, split by category.
    Returns a DataFrame with columns: line, script, other, structural.

    Uses df["v1_position"] directly (no itemid string parsing needed).
    Transpositions appear in df as single rows with category="structural" and
    v1_position=source_position — no special filtering required.
    """
    lines = list(range(1, total_sentences + 1))
    full = pd.DataFrame({"v1_position": lines})

    def _series_for(cat: str) -> np.ndarray:
        sub = (
            df[df["category"] == cat]
            .groupby("v1_position")["lev-dist"]
            .sum()
            .reset_index()
        )
        merged = full.merge(sub, on="v1_position", how="left")
        return merged["lev-dist"].fillna(0).to_numpy(dtype=float)

    return pd.DataFrame({
        "line": lines,
        "script": _series_for("script-identifiable"),
        "other": _series_for("other"),
        "structural": _series_for("structural"),
    })


# =============================================================================
# Distribution statistics
# =============================================================================

def _compute_distribution(
    df: pd.DataFrame, progression_df: pd.DataFrame
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Produces frequency counts per edit type and aggregate Levenshtein totals.
    Returns (simple_stats DataFrame, complex_stats pivot DataFrame).
    """
    counts = df["main-type"].value_counts()

    simple_types = [
        "condensation", "expansion", "deletion", "insertion",
        "capitalization", "whitespace", "italics",
        "punctuation", "hyphenation", "numbers", "transposition",
    ]
    stats: dict = {}
    for t in simple_types:
        stats[t] = int(counts.get(t, 0))
    stats["to be confirmed"] = int(counts.get("tbc", 0))

    stats["lev_allscript"] = int(progression_df["script"].sum())
    stats["lev_allother"] = int(progression_df["other"].sum())
    stats["lev_allstructural"] = int(progression_df["structural"].sum())

    stats["script-identifiable"] = sum(
        stats[t] for t in ["capitalization", "whitespace", "italics",
                            "punctuation", "hyphenation", "numbers"]
    )
    stats["other edits"] = sum(
        stats[t] for t in ["condensation", "expansion", "deletion",
                            "insertion", "to be confirmed"]
    )
    stats["structural"] = stats["transposition"]

    simple_stats = pd.DataFrame.from_dict(stats, orient="index", columns=["values"])

    complex_stats = df.pivot_table(
        index="main-type", columns="lev-dist-class", aggfunc="size", fill_value=0
    )
    if complex_stats.shape[0] > 0:
        complex_stats["sums"] = complex_stats.sum(axis=1)

    return simple_stats, complex_stats


# =============================================================================
# Save helpers
# =============================================================================

# utf-8-sig writes a BOM so Excel (incl. Excel for Mac) decodes the CSV as
# UTF-8 instead of a legacy single-byte code page, which otherwise garbles
# characters like ’ and – into mojibake (e.g. ‚Äô, ‚Äì).
def _save_classification(df: pd.DataFrame, filepath: str) -> None:
    df.to_csv(filepath, sep=",", index=False, encoding="utf-8-sig")
    print(f"Analysis results saved to {basename(filepath)}.")


def _save_progression(df: pd.DataFrame, filepath: str) -> None:
    df.to_csv(filepath, sep=",", index=False, encoding="utf-8-sig")
    print(f"Levenshtein distance data saved to {basename(filepath)}.")


def _save_distribution(
    simple_stats: pd.DataFrame,
    simple_path: str,
    complex_stats: pd.DataFrame,
    complex_path: str,
) -> None:
    simple_stats.to_csv(simple_path, sep=",", encoding="utf-8-sig")
    print(f"Statistics saved to {basename(simple_path)}.")
    complex_stats.to_csv(complex_path, sep=",", encoding="utf-8-sig")


# =============================================================================
# Public entry point
# =============================================================================

def analyze(
    config: Config,
    edits: list[Edit],
    transpositions: list[TranspositionPair],
    prep: PreprocessResult,
) -> AnalysisResult:
    """
    Classifies all edits and transpositions, computes progression and
    distribution statistics, writes output CSVs, and returns an AnalysisResult.

    Data flows entirely in memory between the three stages. CSVs are written
    as terminal side effects — they are research artifacts, not IPC.
    """
    print("\n== coleto: running classification and analysis. ==")

    classification_df = _classify(edits, transpositions, config.levenshtein_cutoff)
    _save_classification(classification_df, config.analysis_file)

    print("\n== coleto: running progression statistics. ==")
    progression_df = _compute_progression(classification_df, prep.total_sentences)
    _save_progression(progression_df, config.levdists_file)

    print("\n== coleto: running distribution statistics. ==")
    simple_stats, complex_stats = _compute_distribution(classification_df, progression_df)
    _save_distribution(simple_stats, config.simplestatistics_file,
                       complex_stats, config.complexstatistics_file)

    return AnalysisResult(
        classification_df=classification_df,
        progression_df=progression_df,
        simple_stats=simple_stats,
        complex_stats=complex_stats,
        chapter_markers=prep.chapter_markers,
        total_sentences=prep.total_sentences,
        num_differences=len(classification_df),
        num_transpositions=len(transpositions),
    )
