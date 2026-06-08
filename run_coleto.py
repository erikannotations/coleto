#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Authors: Christof Schöch, Erik Ketzan, 2016-2026.

"""
Main script that runs the coleto text collation pipeline.

Usage: python run_coleto.py  (from the project root)

Pipeline:
  1. Load configuration from config.yaml
  2. Preprocess: decode, sentence-split, detect chapter markers
  3. Diff: sentence alignment, word-level diff, transposition detection
  4. Analyze: classify edits, compute progression and distribution statistics
  5. Visualize: produce SVG charts and PNG companions
  6. Write run-metadata.json

For more information, see README.md and HOWTO.md.
Part of coleto, see: https://github.com/dh-trier/coleto.
"""

import sys

from coleto import ColetoError
from coleto import coleto_config, coleto_diff, coleto_analyze, coleto_viz


def main():
    try:
        config = coleto_config.load()
        prep = coleto_diff.preprocess(config)
        edits, transpositions = coleto_diff.diff(config, prep)
        result = coleto_analyze.analyze(config, edits, transpositions, prep)
        coleto_viz.visualize(config, result)
        coleto_config.write_metadata(config, result)
        print("\n== coleto: All done. ==\n")
    except ColetoError as e:
        print(f"\nError: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
