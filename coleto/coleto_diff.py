#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Authors: Christof Schöch, Erik Ketzan, 2016-2026.
from __future__ import annotations

"""
Handles all text preparation and differencing.

Step 1 — Preprocessing (preprocess):
  Reads the two input text files, splits each into one sentence per line
  using NLTK's sentence tokenizer (language-aware), and saves the results.
  Returns a PreprocessResult with sentences in memory.

Step 2 — Differencing (diff):
  Aligns and diffs the two sentence lists using a three-pass approach:
    Pass 1: sentence-level alignment via difflib.SequenceMatcher.
    Pass 2: word-level diff within each changed sentence pair.
    Pass 3: transposition detection — compares unmatched deletions against
            unmatched insertions to identify moved passages.
  Returns (list[Edit], list[TranspositionPair]).
  Transpositions are a separate collection; they do not appear in the Edit list.

Part of coleto, see: https://github.com/dh-trier/coleto.
"""


import bisect
import difflib
import json
import os
import re
import sys
from dataclasses import dataclass
from os.path import basename, join

import nltk

from coleto import ColetoInputError, ColetoNoDifferencesError
from coleto.coleto_config import Config


# =============================================================================
# Data model
# =============================================================================

@dataclass
class Edit:
    """A single classified difference between the two texts."""
    itemid: str       # human-readable position reference, e.g. "42_3" or "42_ins1"
    v1_position: int  # 1-based v1 sentence index (all positions are v1-anchored)
    version1: str     # text from variant 1
    version2: str     # text from variant 2
    diff_type: str    # 'replace' | 'insert' | 'delete'


@dataclass
class TranspositionPair:
    """A passage that moved position between the two texts."""
    source_itemid: str    # itemid of the passage in v1
    source_position: int  # v1 sentence index where the passage appeared
    target_position: int  # v1 boundary near where the passage appears in v2
    source_text: str      # the passage as it appeared in v1
    target_text: str      # the passage as it appears in v2 (may differ slightly)
    similarity: float     # Jaccard similarity score


@dataclass
class PreprocessResult:
    """All outputs of the preprocessing step, kept in memory."""
    sentences1: list[str]
    sentences2: list[str]
    chapter_markers: dict[int, str]  # {1-based sentence index: chapter label}
    total_sentences: int              # len(sentences1), or 1 for empty-v1 edge case


# =============================================================================
# Preprocessing
# =============================================================================

_CHAPTER_TAG_RE = re.compile(
    r"^\s*\[CHAPTER:\s*(.+?)\s*\]\s*$",
    re.MULTILINE | re.IGNORECASE,
)

_WESTERN_EUROPEAN_ENCODINGS = {
    "cp1252", "cp1250", "iso8859_1", "latin_1", "latin1",
    "iso8859_15", "iso_8859_1", "iso_8859_15",
}


def _decode_file(filepath: str, encoding_hint: str | None = None) -> str:
    with open(filepath, "rb") as f:
        raw = f.read()
    raw = raw.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    fname = basename(filepath)

    if encoding_hint:
        return raw.decode(encoding_hint, errors="replace")

    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        pass

    from charset_normalizer import from_bytes
    result = from_bytes(raw).best()

    if result is not None:
        detected = result.encoding.lower().replace("-", "_")
        if detected in _WESTERN_EUROPEAN_ENCODINGS:
            print(f"Note: {fname} is not UTF-8 — detected Western European "
                  f"encoding ({result.encoding}), reading as cp1252.")
            return raw.decode("cp1252", errors="replace")
        else:
            print(f"Note: {fname} is not UTF-8 — detected {result.encoding}, "
                  "converting automatically.")
            return raw.decode(result.encoding, errors="replace")

    print(f"Warning: could not detect encoding of {fname}. "
          "Falling back to UTF-8 — some characters may be garbled. "
          "Set input_encoding in config.yaml to specify the encoding manually.")
    return raw.decode("utf-8", errors="replace")


def _extract_chapter_markers(
    filepath: str, encoding_hint: str | None = None
) -> tuple[list[tuple[int, str]], str]:
    """
    Strips [CHAPTER: label] tags from the raw text before sentence splitting.
    Returns (markers_in_cleaned, cleaned_text) where markers maps char offsets
    in the cleaned text to labels.
    """
    raw = _decode_file(filepath, encoding_hint)
    tags = list(_CHAPTER_TAG_RE.finditer(raw))
    if not tags:
        text = re.sub("\n", " ", raw)
        text = re.sub("  +", " ", text)
        return [], text

    markers_raw = [(m.end(), m.group(1)) for m in tags]
    cleaned_raw = _CHAPTER_TAG_RE.sub("", raw)
    cleaned_text = re.sub("\n", " ", cleaned_raw)
    cleaned_text = re.sub("  +", " ", cleaned_text)

    offset_shift = 0
    markers_in_cleaned = []
    for m, (raw_pos, label) in zip(tags, markers_raw):
        offset_shift += len(m.group(0))
        cleaned_pos = raw_pos - offset_shift
        markers_in_cleaned.append((max(0, cleaned_pos), label))

    return markers_in_cleaned, cleaned_text


def _map_markers_to_sentences(
    markers_in_cleaned: list[tuple[int, str]],
    cleaned_text: str,
    sentences: list[str],
) -> dict[int, str]:
    if not markers_in_cleaned or not sentences:
        return {}

    offsets = []
    pos = 0
    for sent in sentences:
        offsets.append(pos)
        pos += len(sent) + 1

    chapter_map: dict[int, str] = {}
    for char_pos, label in markers_in_cleaned:
        sent_idx = max(0, bisect.bisect_right(offsets, char_pos) - 1)
        key = sent_idx + 1
        if key in chapter_map:
            print(f"Warning: two chapter markers map to sentence {key}; "
                  f"keeping '{chapter_map[key]}', discarding '{label}'.")
        else:
            chapter_map[key] = label

    return chapter_map


def _sentence_split(filepath: str, text: str, language: str) -> list[str]:
    fname = basename(filepath)
    if not text.strip():
        print(f"Note: {fname} is empty; treating it as a one-sided comparison.")
        return []

    try:
        sentences = nltk.sent_tokenize(text, language=language)
    except LookupError:
        raise ColetoInputError(
            "NLTK sentence tokenizer data not found.\n"
            "Run: python -c \"import nltk; nltk.download('punkt_tab')\""
        )

    n = len(sentences)
    if n > 5:
        print(f"Looking good: {fname} has {n} sentences.")
    elif n > 0:
        print(f"Warning: are there really only {n} sentences in {fname}? "
              "This tool works best with more text.")
    else:
        raise ColetoInputError(
            f"No sentences found in {fname}. Is there text in your input files?"
        )
    return sentences


_LANGUAGE_MAP = {
    "en": "english", "fr": "french", "de": "german", "cs": "czech",
    "da": "danish", "nl": "dutch", "et": "estonian", "fi": "finnish",
    "el": "greek", "it": "italian", "nb": "norwegian", "pl": "polish",
    "pt": "portuguese", "ru": "russian", "sl": "slovene", "es": "spanish",
    "sv": "swedish", "tr": "turkish",
}


def _save_sentences(sentences: list[str], filepath: str) -> None:
    with open(filepath, "w", encoding="utf-8") as f:
        f.write("\n".join(sentences))
    print(f"Sentences saved to {basename(filepath)}.")


def load_sentences(filepath: str) -> list[str]:
    """Loads a sentence-per-line file. Utility function for inspection."""
    with open(filepath, "r", encoding="utf-8") as f:
        return [line.rstrip("\n") for line in f if line.strip()]


def preprocess(config: Config) -> PreprocessResult:
    """
    Reads both input texts, splits into sentences, writes sentence files,
    and returns a PreprocessResult with all data in memory.
    """
    print("\n== coleto: running preprocessing. ==")
    language = _LANGUAGE_MAP.get(config.language, "english")
    enc = config.input_encoding

    # v1: extract chapter markers, split sentences
    markers1, text1 = _extract_chapter_markers(config.input_file1, enc)
    sentences1 = _sentence_split(config.input_file1, text1, language)
    _save_sentences(sentences1, config.sentences_file1)

    chapter_markers = _map_markers_to_sentences(markers1, text1, sentences1)
    if chapter_markers:
        print(f"Chapter markers found: {len(chapter_markers)} "
              f"({list(chapter_markers.values())})")
    else:
        print("No chapter markers found in v1 (feature is opt-in).")

    with open(config.chapter_markers_file, "w", encoding="utf-8") as f:
        json.dump({str(k): v for k, v in chapter_markers.items()},
                  f, ensure_ascii=False, indent=2)

    # v2: extract markers only to clean the text (v2 markers are discarded)
    _, text2 = _extract_chapter_markers(config.input_file2, enc)
    sentences2 = _sentence_split(config.input_file2, text2, language)
    _save_sentences(sentences2, config.sentences_file2)

    # total_sentences is the v1 length; provides one virtual position for empty-v1
    num1 = len(sentences1)
    num2 = len(sentences2)
    total_sentences = max(num1, 1) if num1 == 0 and num2 > 0 else num1

    return PreprocessResult(
        sentences1=sentences1,
        sentences2=sentences2,
        chapter_markers=chapter_markers,
        total_sentences=total_sentences,
    )


# =============================================================================
# Differencing — Pass 1: sentence-level alignment
# =============================================================================

def _align_sentences(sentences1: list[str], sentences2: list[str]):
    # autojunk=False: short repeated phrases (dialogue tags) must not be
    # silently excluded from alignment in literary prose.
    matcher = difflib.SequenceMatcher(None, sentences1, sentences2, autojunk=False)
    return matcher.get_opcodes()


# =============================================================================
# Differencing — Pass 2: word-level diff within changed pairs
# =============================================================================

def _tokenize(text: str) -> list[str]:
    return re.findall(r"\S+", text)


def _word_level_diff(sent1: str, sent2: str) -> list[tuple[str, str]]:
    words1 = _tokenize(sent1)
    words2 = _tokenize(sent2)
    matcher = difflib.SequenceMatcher(None, words1, words2, autojunk=False)
    pairs = []
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            continue
        pairs.append((" ".join(words1[i1:i2]), " ".join(words2[j1:j2])))
    return pairs


# =============================================================================
# Differencing — Pass 3: transposition detection
# =============================================================================

def _jaccard(set1: set, set2: set) -> float:
    if not set1 and not set2:
        return 1.0
    if not set1 or not set2:
        return 0.0
    return len(set1 & set2) / len(set1 | set2)


# Passages shorter than this word count are excluded from transposition matching
# to avoid false positives from short repeated phrases.
_TRANSPOSITION_MIN_WORDS = 8


def _detect_transpositions(
    deleted_blocks: list[dict],
    inserted_blocks: list[dict],
    threshold: float,
) -> tuple[list[dict], set[str], set[str]]:
    transpositions = []
    matched_del_ids: set[str] = set()
    matched_ins_ids: set[str] = set()

    def _cache(text):
        words = _tokenize(text)
        return len(words), {w.lower() for w in words}

    del_cache = {d["itemid"]: _cache(d["version1"]) for d in deleted_blocks}
    ins_cache = {i["itemid"]: _cache(i["version2"]) for i in inserted_blocks}

    for d in deleted_blocks:
        if d["itemid"] in matched_del_ids:
            continue
        d_count, d_words = del_cache[d["itemid"]]
        if d_count < _TRANSPOSITION_MIN_WORDS:
            continue
        for ins in inserted_blocks:
            if ins["itemid"] in matched_ins_ids:
                continue
            i_count, i_words = ins_cache[ins["itemid"]]
            if i_count < _TRANSPOSITION_MIN_WORDS:
                continue
            sim = _jaccard(d_words, i_words)
            if sim >= threshold:
                transpositions.append({
                    "del_itemid": d["itemid"],
                    "ins_itemid": ins["itemid"],
                    "similarity": round(sim, 3),
                    "del_position": d["src_position"],
                    "ins_position": ins["src_position"],
                })
                matched_del_ids.add(d["itemid"])
                matched_ins_ids.add(ins["itemid"])
                break

    return transpositions, matched_del_ids, matched_ins_ids


# =============================================================================
# Differencing — assembly
# =============================================================================

def _itemid_to_position(itemid: str) -> int:
    """Extracts the v1-anchored sentence index from an itemid string."""
    return int(itemid.split("_")[0])


def _build_diff_items(
    sentences1: list[str],
    sentences2: list[str],
    opcodes,
    threshold: float,
) -> tuple[list[Edit], list[TranspositionPair]]:
    """
    Assembles Edit and TranspositionPair objects from sentence-level opcodes.

    All positions are v1-anchored (1-based indices into sentences1).
    Transpositions are returned as a separate list and do NOT appear in edits.
    """
    raw_items: list[dict] = []
    deleted_blocks: list[dict] = []
    inserted_blocks: list[dict] = []
    insertion_counters: dict[int, int] = {}

    for tag, i1, i2, j1, j2 in opcodes:
        if tag == "equal":
            continue

        if tag == "replace":
            block1 = sentences1[i1:i2]
            block2 = sentences2[j1:j2]

            for k, (s1, s2) in enumerate(zip(block1, block2)):
                v1_pos = i1 + k + 1
                pairs = _word_level_diff(s1, s2)
                if not pairs and s1 != s2:
                    pairs = [(s1, s2)]
                for item_number, (w1, w2) in enumerate(pairs, start=1):
                    raw_items.append({
                        "itemid": f"{v1_pos}_{item_number}",
                        "v1_position": v1_pos,
                        "version1": w1,
                        "version2": w2,
                        "diff_type": "replace",
                    })

            shorter = min(len(block1), len(block2))

            for k, extra in enumerate(block1[shorter:]):
                v1_pos = i1 + shorter + k + 1
                itemid = f"{v1_pos}_1"
                raw_items.append({
                    "itemid": itemid, "v1_position": v1_pos,
                    "version1": extra, "version2": "", "diff_type": "delete",
                })
                deleted_blocks.append({
                    "itemid": itemid, "version1": extra, "src_position": v1_pos,
                })

            boundary = max(1, i2)
            for extra in block2[shorter:]:
                n = insertion_counters.get(boundary, 0) + 1
                insertion_counters[boundary] = n
                itemid = f"{boundary}_ins{n}"
                raw_items.append({
                    "itemid": itemid, "v1_position": boundary,
                    "version1": "", "version2": extra, "diff_type": "insert",
                })
                inserted_blocks.append({
                    "itemid": itemid, "version2": extra, "src_position": boundary,
                })

        elif tag == "delete":
            for k, sent in enumerate(sentences1[i1:i2]):
                v1_pos = i1 + k + 1
                itemid = f"{v1_pos}_1"
                raw_items.append({
                    "itemid": itemid, "v1_position": v1_pos,
                    "version1": sent, "version2": "", "diff_type": "delete",
                })
                deleted_blocks.append({
                    "itemid": itemid, "version1": sent, "src_position": v1_pos,
                })

        elif tag == "insert":
            boundary = max(1, i1)
            for sent in sentences2[j1:j2]:
                n = insertion_counters.get(boundary, 0) + 1
                insertion_counters[boundary] = n
                itemid = f"{boundary}_ins{n}"
                raw_items.append({
                    "itemid": itemid, "v1_position": boundary,
                    "version1": "", "version2": sent, "diff_type": "insert",
                })
                inserted_blocks.append({
                    "itemid": itemid, "version2": sent, "src_position": boundary,
                })

    raw_trans, matched_del_ids, matched_ins_ids = _detect_transpositions(
        deleted_blocks, inserted_blocks, threshold
    )

    matched_ids = matched_del_ids | matched_ins_ids

    # Edits: exclude items that were reclassified as transpositions
    edits = [
        Edit(
            itemid=item["itemid"],
            v1_position=item["v1_position"],
            version1=item["version1"],
            version2=item["version2"],
            diff_type=item["diff_type"],
        )
        for item in raw_items
        if item["itemid"] not in matched_ids
    ]

    # Transpositions: one TranspositionPair per matched deletion/insertion pair
    del_dict = {d["itemid"]: d for d in deleted_blocks}
    ins_dict = {i["itemid"]: i for i in inserted_blocks}
    transpositions = [
        TranspositionPair(
            source_itemid=t["del_itemid"],
            source_position=t["del_position"],
            target_position=t["ins_position"],
            source_text=del_dict[t["del_itemid"]]["version1"],
            target_text=ins_dict[t["ins_itemid"]]["version2"],
            similarity=t["similarity"],
        )
        for t in raw_trans
    ]

    return edits, transpositions


def _report_counts(edits: list[Edit], transpositions: list[TranspositionPair]) -> None:
    total = len(edits) + len(transpositions)
    n_replace = sum(1 for e in edits if e.diff_type == "replace")
    n_insert = sum(1 for e in edits if e.diff_type == "insert")
    n_delete = sum(1 for e in edits if e.diff_type == "delete")
    n_trans = len(transpositions)

    if total > 5:
        print(
            f"Looking good: {total} differences found "
            f"({n_replace} replacements, {n_insert} insertions, "
            f"{n_delete} deletions, {n_trans} transpositions)."
        )
    elif total > 0:
        print(f"Warning: only {total} differences found. Is this really a variant text?")
    else:
        raise ColetoNoDifferencesError("No differences found. Stopping.")


def _save_debug_dump(
    edits: list[Edit],
    transpositions: list[TranspositionPair],
    output_directory: str,
) -> None:
    outpath = join(output_directory, "diff_items_debug.json")
    import dataclasses
    with open(outpath, "w", encoding="utf-8") as f:
        json.dump(
            {
                "edits": [dataclasses.asdict(e) for e in edits],
                "transpositions": [dataclasses.asdict(t) for t in transpositions],
            },
            f, ensure_ascii=False, indent=2,
        )
    print(f"Debug dump written to {basename(outpath)}.")


# =============================================================================
# Public entry points
# =============================================================================

def diff(config: Config, prep: PreprocessResult) -> tuple[list[Edit], list[TranspositionPair]]:
    """
    Runs the three-pass diff on the preprocessed sentences.
    Returns (edits, transpositions) — transpositions are NOT included in edits.
    """
    print("\n== coleto: running text diff. ==")
    opcodes = _align_sentences(prep.sentences1, prep.sentences2)
    edits, transpositions = _build_diff_items(
        prep.sentences1, prep.sentences2, opcodes, config.transposition_threshold
    )
    _report_counts(edits, transpositions)
    if config.debug_diff_output:
        _save_debug_dump(edits, transpositions, config.output_directory)
    return edits, transpositions
