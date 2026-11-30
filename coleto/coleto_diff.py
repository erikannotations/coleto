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
  Aligns sentences by normalized token keys, pairs revised sentences by
  similarity, groups changed words into phrases and detects moved sentences.
  Returns (list[Edit], list[TranspositionPair]).
  Transpositions are a separate collection; they do not appear in the Edit list.

Part of coleto, see: https://github.com/dh-trier/coleto.
"""


import bisect
import difflib
import json
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from os.path import basename, join

import nltk

from coleto import ColetoInputError, ColetoNoDifferencesError
from coleto.coleto_config import Config, PAIRING_THRESHOLD, TRANSPOSITION_MIN_WORDS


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
    # Zero-based sentence indices starting a paragraph, used to constrain merges.
    paragraph_starts1: set[int] = field(default_factory=set)
    paragraph_starts2: set[int] = field(default_factory=set)


# =============================================================================
# Preprocessing
# =============================================================================

_CHAPTER_TAG_RE = re.compile(
    r"^[^\S\n]*\[CHAPTER:[^\S\n]*(.+?)[^\S\n]*\][^\S\n]*$",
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
    markers = []
    removed = 0
    for tag in _CHAPTER_TAG_RE.finditer(raw):
        markers.append((tag.start() - removed, tag.group(1)))
        removed += tag.end() - tag.start()
    return markers, _CHAPTER_TAG_RE.sub("", raw)


def _prepare_witness(filepath: str, language: str, encoding: str | None):
    markers, text = _extract_chapter_markers(filepath, encoding)
    sentences = []
    paragraph_starts = set()
    offsets = []
    start = 0
    for chunk in re.split(r"(\n{2,})", text):
        if chunk.strip():
            paragraph_starts.add(len(sentences))
            flat = chunk.replace("\n", " ")
            try:
                parts = nltk.sent_tokenize(flat, language=language)
            except LookupError as exc:
                raise ColetoInputError(
                    "NLTK sentence tokenizer data missing. Run: "
                    "python -c \"import nltk; nltk.download('punkt_tab')\""
                ) from exc
            cursor = 0
            for part in parts:
                cursor = flat.index(part, cursor)
                offsets.append(start + cursor)
                sentences.append(" ".join(part.split()))
                cursor += len(part)
        start += len(chunk)

    chapter_map = {}
    for pos, label in markers:
        index = bisect.bisect_left(offsets, pos)
        if index < len(sentences):
            chapter_map.setdefault(index + 1, label)
    print(f"{basename(filepath)}: {len(sentences)} sentences.")
    return sentences, paragraph_starts, chapter_map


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
    sentences1, starts1, chapter_markers = _prepare_witness(config.input_file1, language, enc)
    _save_sentences(sentences1, config.sentences_file1)
    if chapter_markers:
        print(f"Chapter markers found: {len(chapter_markers)} "
              f"({list(chapter_markers.values())})")
    else:
        print("No chapter markers found in v1 (feature is opt-in).")

    with open(config.chapter_markers_file, "w", encoding="utf-8") as f:
        json.dump({str(k): v for k, v in chapter_markers.items()},
                  f, ensure_ascii=False, indent=2)

    # v2: extract markers only to clean the text (v2 markers are discarded)
    sentences2, starts2, _ = _prepare_witness(config.input_file2, language, enc)
    _save_sentences(sentences2, config.sentences_file2)

    # total_sentences is the v1 length; provides one virtual position for empty-v1
    num1 = len(sentences1)
    num2 = len(sentences2)
    total_sentences = max(num1, int(num2 > 0))

    return PreprocessResult(
        sentences1=sentences1,
        sentences2=sentences2,
        chapter_markers=chapter_markers,
        total_sentences=total_sentences,
        paragraph_starts1=starts1,
        paragraph_starts2=starts2,
    )


# =============================================================================
# Differencing — Pass 1: sentence-level alignment
# =============================================================================

def _is_punctuation(char: str) -> bool:
    return unicodedata.category(char).startswith("P")


def _token_key(word: str) -> str:
    word = unicodedata.normalize("NFC", word)
    lo, hi = 0, len(word)
    while lo < hi and _is_punctuation(word[lo]):
        lo += 1
    while hi > lo and _is_punctuation(word[hi - 1]):
        hi -= 1
    return word[lo:hi].lower() or word


def _sentence_keys(sentences):
    return [tuple(_token_key(w) for w in sentence.split()) for sentence in sentences]


# Tie priority is part of the shared model. During traceback a preference
# for an insertion puts an unmatched deletion first in reading order.
_BEADS = ((1, 1), (0, 1), (1, 0), (2, 1), (1, 2))


def _pair_block(a, b, i1, i2, j1, j2, starts1, starts2):
    """Choose ordered sentence pairs, splits, merges and gaps inside one block."""
    m, n = i2 - i1, j2 - j1
    if not m or not n:
        return [(1, 0)] * m + [(0, 1)] * n
    # Only two preceding score rows are needed. Store one byte per cell
    # for traceback on long rewritten passages.
    scores = [[0.0] * (n + 1) for _ in range(3)]
    back = [bytearray(n + 1) for _ in range(m + 1)]
    back[0][1:] = bytes([1]) * n
    for i in range(1, m + 1):
        back[i][0] = 2
        for j in range(1, n + 1):
            best = float("-inf")
            for code, (da, db) in enumerate(_BEADS):
                if i < da or j < db:
                    continue
                gain = 0.0
                if da and db:
                    ia, jb = i1 + i - 1, j1 + j - 1
                    if (da == 2 and ia in starts1) or (db == 2 and jb in starts2):
                        continue
                    left = a[ia] if da == 1 else a[ia - 1] + a[ia]
                    right = b[jb] if db == 1 else b[jb - 1] + b[jb]
                    matcher = difflib.SequenceMatcher(None, left, right, autojunk=False)
                    if matcher.real_quick_ratio() < PAIRING_THRESHOLD or matcher.quick_ratio() < PAIRING_THRESHOLD:
                        continue
                    similarity = matcher.ratio()
                    if similarity < PAIRING_THRESHOLD:
                        continue
                    gain = (similarity - PAIRING_THRESHOLD) * (len(left) + len(right))
                score = scores[(i - da) % 3][j - db] + gain
                if score > best:
                    best = score
                    back[i][j] = code
            scores[i % 3][j] = best

    beads = []
    i, j = m, n
    while i or j:
        da, db = _BEADS[back[i][j]]
        beads.append((da, db))
        i -= da
        j -= db
    beads.reverse()
    return beads


def _word_edits(words1, words2, keys1, keys2):
    """Yield maximal changed runs, split only by verbatim matching tokens."""
    matcher = difflib.SequenceMatcher(None, keys1, keys2, autojunk=False)
    start1 = start2 = 0
    for i, j, size in matcher.get_matching_blocks():
        for offset in range(size):
            x, y = i + offset, j + offset
            if words1[x] == words2[y]:
                if x > start1 or y > start2:
                    yield start1, x, " ".join(words1[start1:x]), " ".join(words2[start2:y])
                start1, start2 = x + 1, y + 1
    if start1 < len(words1) or start2 < len(words2):
        yield start1, len(words1), " ".join(words1[start1:]), " ".join(words2[start2:])


def _detect_transpositions(deleted: list[Edit], inserted: list[Edit], threshold: float):
    def candidates(edits, side):
        for edit in edits:
            words = getattr(edit, side).split()
            if len(words) >= TRANSPOSITION_MIN_WORDS:
                yield edit, {_token_key(word) for word in words}

    targets = list(candidates(inserted, "version2"))
    matched = set()
    moves = []
    for source, a in candidates(deleted, "version1"):
        for target, b in targets:
            if target.itemid in matched:
                continue
            similarity = len(a & b) / len(a | b)
            if similarity >= threshold:
                moves.append(TranspositionPair(
                    source.itemid, source.v1_position, target.v1_position,
                    source.version1, target.version2, round(similarity, 3),
                ))
                matched.update((source.itemid, target.itemid))
                break
    return moves, matched


def _build_diff_items(prep: PreprocessResult, threshold: float):
    a, b = _sentence_keys(prep.sentences1), _sentence_keys(prep.sentences2)
    matcher = difflib.SequenceMatcher(None, a, b, autojunk=False)
    edits = []
    deleted, inserted = [], []
    word_counts, ins_counts = Counter(), Counter()

    for tag, i, i2, j, j2 in matcher.get_opcodes():
        if tag == "equal":
            beads = [(1, 1)] * (i2 - i)
        else:
            beads = _pair_block(a, b, i, i2, j, j2, prep.paragraph_starts1, prep.paragraph_starts2)
        for da, db in beads:
            pos = i + 1
            if not da:
                pos = max(i, 1)
                ins_counts[pos] += 1
                itemid = f"{pos}_ins{ins_counts[pos]}"
                text = prep.sentences2[j]
                edit = Edit(itemid, pos, "", text, "insert")
                edits.append(edit)
                inserted.append(edit)
            elif not db:
                word_counts[pos] += 1
                itemid = f"{pos}_{word_counts[pos]}"
                text = prep.sentences1[i]
                edit = Edit(itemid, pos, text, "", "delete")
                edits.append(edit)
                deleted.append(edit)
            elif da != 1 or db != 1 or prep.sentences1[i] != prep.sentences2[j]:
                left = " ".join(prep.sentences1[i:i + da]).split()
                right = " ".join(prep.sentences2[j:j + db]).split()
                keys1 = a[i] if da == 1 else a[i] + a[i + 1]
                keys2 = b[j] if db == 1 else b[j] + b[j + 1]
                for start, end, v1, v2 in _word_edits(left, right, keys1, keys2):
                    # Anchor a changed phrase on its first A token. A word
                    # insertion uses the first A sentence of the bead.
                    pos = i + 1 + int(da == 2 and start < end and start >= len(a[i]))
                    word_counts[pos] += 1
                    kind = "replace"
                    if not v1:
                        kind = "insert"
                    elif not v2:
                        kind = "delete"
                    edits.append(Edit(f"{pos}_{word_counts[pos]}", pos, v1, v2, kind))
            i += da
            j += db

    moves, matched = _detect_transpositions(deleted, inserted, threshold)
    return [e for e in edits if e.itemid not in matched], moves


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
    Runs the shared alignment model on the preprocessed sentences.
    Returns (edits, transpositions) — transpositions are NOT included in edits.
    """
    print("\n== coleto: running text diff. ==")
    edits, transpositions = _build_diff_items(prep, config.transposition_threshold)
    _report_counts(edits, transpositions)
    if config.debug_diff_output:
        _save_debug_dump(edits, transpositions, config.output_directory)
    return edits, transpositions
