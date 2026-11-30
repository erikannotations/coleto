#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Authors: Christof Schöch, Erik Ketzan, 2016-2026.
from __future__ import annotations

"""
Handles all visualizations.

visualize() is the single entry point. It produces three SVG files plus
same-name PNG companions:
  1. Stacked bar chart of edit intensity across the text (progression)
  2. Horizontal bar chart of script-identifiable edit type frequencies
  3. Horizontal bar chart of semantically open and structural edit type frequencies

All charts are rendered with matplotlib. Data is received in-memory via
AnalysisResult — no CSV reads occur during a normal pipeline run.

Optional Savitzky-Golay smoothing is applied to the progression chart when
config.smoothing is True.

Part of coleto, see: https://github.com/dh-trier/coleto.
"""


import numpy as np
import matplotlib
matplotlib.use("Agg")  # non-interactive backend; must be set before pyplot import
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
from pathlib import Path
from scipy.signal import savgol_filter as sf

from coleto.coleto_config import Config
from coleto.coleto_analyze import AnalysisResult


# =============================================================================
# Shared helpers
# =============================================================================

def _apply_smoothing(series, smoothing: bool) -> np.ndarray:
    """
    Returns a numpy float array. If smoothing is True, applies two-pass
    Savitzky-Golay smoothing: a short window (3) then an adaptive longer window
    scaled to 10% of the series length. The long window is only applied for
    texts of 50+ sentences.
    """
    data = np.asarray(series, dtype=float)
    if not smoothing:
        return data
    n = len(data)
    if n < 3:
        return data
    data = sf(data, window_length=3, polyorder=1, mode="mirror")
    if n >= 50:
        long_window = min(35, n // 10)
        if long_window % 2 == 0:
            long_window -= 1
        if long_window >= 5:
            data = sf(data, window_length=long_window, polyorder=1, mode="mirror")
    return data


def _save_svg_and_png(fig, svg_path: str, *, dpi: int = 200, **savefig_kwargs) -> None:
    """Save a chart as SVG plus a same-name PNG companion file."""
    png_path = str(Path(svg_path).with_suffix(".png"))
    fig.savefig(svg_path, format="svg", **savefig_kwargs)
    fig.savefig(png_path, format="png", dpi=dpi, **savefig_kwargs)


# =============================================================================
# Progression visualization
# =============================================================================

def _progression_viz(config: Config, result: AnalysisResult) -> None:
    """
    Progression chart: semantically open edit intensity per sentence across
    the full text, with baseline ticks for script-identifiable edits.

    Blue (#2980B9) = edit distance for non-script-identifiable,
    non-transposition edits. Sentences containing script-identifiable edits are
    shown as red baseline ticks, because their small Levenshtein distances make
    them easy to miss as bars. Transpositions remain in the CSV/statistics
    outputs and distribution charts, but are not plotted here because they are
    relational rather than intensity events. Chapter boundaries are marked with
    labelled vertical lines if chapter markers were detected in preprocessing.
    """
    print("\n== coleto: running progression visualization. ==")
    data = result.progression_df
    lines = data["line"].tolist()

    other = _apply_smoothing(data["other"], config.smoothing)
    script_positions = data.loc[data["script"] > 0, "line"].to_numpy(dtype=float)

    fig, ax = plt.subplots(figsize=(20, 10))

    ax.bar(lines, other, color="#2980B9",
           label="Edit distance", width=1.0)

    if len(script_positions):
        ax.vlines(
            script_positions,
            ymin=0,
            ymax=0.035,
            transform=ax.get_xaxis_transform(),
            color="#C0392B",
            linewidth=1.6,
            alpha=0.95,
            label="Sentences with script-identifiable edits",
            zorder=5,
        )

    # Chapter markers
    chapter_markers = result.chapter_markers
    if chapter_markers:
        y_max = ax.get_ylim()[1]
        ax.set_ylim(0, y_max * 1.18)
        y_top = ax.get_ylim()[1]
        for pos, label in sorted(chapter_markers.items()):
            ax.axvline(x=pos, color="#555555", linewidth=0.8,
                       linestyle="--", alpha=0.7)
            ax.text(pos + 0.4, y_top * 0.97, f"▶ {label}",
                    fontsize=14, color="#333333", rotation=90,
                    va="top", ha="left")
        print(f"  Chapter markers applied: {list(chapter_markers.values())}")

    # X-axis ticks: show roughly every 25th position
    n = len(lines)
    step = max(1, n // 25)
    ax.set_xticks(lines[::step])
    ax.set_xticklabels(lines[::step], rotation=60, fontsize=17)
    ax.xaxis.set_minor_locator(ticker.NullLocator())
    ax.tick_params(axis="y", labelsize=17)

    y_label = ("Levenshtein distance (smoothed)"
               if config.smoothing else "Levenshtein distance")
    ax.set_xlabel("Sentences in order", fontsize=21)
    ax.set_ylabel(y_label, fontsize=21)
    ax.set_title("Edits across the variant texts", fontsize=27, pad=18)
    legend_columns = 2 if len(script_positions) else 1
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.18),
              ncol=legend_columns, fontsize=21, frameon=False)

    fig.subplots_adjust(left=0.07, right=0.995, top=0.90, bottom=0.24)
    _save_svg_and_png(fig, config.progressionplot)
    plt.close(fig)
    print("Looking good: the progression visualization has been saved.")


# =============================================================================
# Distribution visualizations
# =============================================================================

def _make_barchart(
    labels: list[str],
    values: list,
    title: str,
    output_file: str,
) -> None:
    """Generic horizontal bar chart. Used for both distribution charts."""
    int_values = [int(v) for v in values]
    height = max(3.5, len(labels) * 0.55)
    fig, ax = plt.subplots(figsize=(10, height))

    y_pos = list(range(len(labels)))
    bars = ax.barh(y_pos, int_values, color="DarkSlateGray", align="center", height=0.6)
    ax.set_yticks(y_pos)
    ax.set_yticklabels(labels, fontsize=12)
    ax.bar_label(bars, padding=6, fontsize=11, color="DarkSlateGray")

    max_val = max(int_values) if int_values else 0
    ax.set_xlim(0, max(max_val * 1.25, 5))
    ax.set_xlabel("Count", fontsize=12)
    ax.set_title(title, fontsize=14, pad=12)
    ax.invert_yaxis()  # highest-count bar at top
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    plt.tight_layout()
    _save_svg_and_png(fig, output_file, bbox_inches="tight")
    plt.close(fig)


def _distribution_viz(config: Config, result: AnalysisResult) -> None:
    print("\n== coleto: running distribution visualizations. ==")
    stats = result.simple_stats
    complex_data = result.complex_stats

    # Chart 1: script-identifiable types
    script_types = ["italics", "whitespace", "hyphenation",
                    "capitalization", "punctuation", "numbers", "combined"]
    script_values = [
        int(stats.loc[t, "values"]) if t in stats.index else 0
        for t in script_types
    ]
    _make_barchart(
        labels=script_types,
        values=script_values,
        title="Frequency of Script-Identifiable Edits",
        output_file=config.simpletypesplot,
    )
    print("Looking good: script-identifiable edit type visualization has been saved.")

    # Chart 2: semantically open + structural types (from pivot table)
    keys = [
        ("substitution - all", "substitution", "sums"),
        ("condensation - minor", "condensation", "minor"),
        ("expansion - minor", "expansion", "minor"),
        ("condensation - major", "condensation", "major"),
        ("expansion - major", "expansion", "major"),
        ("deletion - all", "deletion", "sums"),
        ("insertion - all", "insertion", "sums"),
        ("transposition - all", "transposition", "sums"),
    ]
    other_labels = []
    other_values = []
    for label, row, col in keys:
        try:
            val = int(complex_data.loc[row, col])
        except KeyError:
            val = 0
        other_labels.append(label)
        other_values.append(val)

    _make_barchart(
        labels=other_labels,
        values=other_values,
        title="Frequency of Semantically Open and Structural Edits",
        output_file=config.complextypesplot,
    )
    print("Looking good: semantically open edits visualization has been saved.")


# =============================================================================
# Public entry point
# =============================================================================

def visualize(config: Config, result: AnalysisResult) -> None:
    """Renders all charts from in-memory AnalysisResult data."""
    _progression_viz(config, result)
    _distribution_viz(config, result)
