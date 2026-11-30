#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Authors: Christof Schöch, Erik Ketzan, 2016-2026.

"""
Coleto: a pipeline for comparing two variant texts.

Modules:
  coleto_config   — configuration loading and run metadata
  coleto_diff     — preprocessing and text differencing
  coleto_analyze  — classification and statistics
  coleto_viz      — visualizations

Exceptions:
  ColetoError               — base class
  ColetoConfigError         — invalid or missing configuration
  ColetoInputError          — unreadable or unusable input files
  ColetoNoDifferencesError  — texts produced no classifiable differences
"""


class ColetoError(Exception):
    """Base exception for all coleto errors."""


class ColetoConfigError(ColetoError):
    """Raised when configuration is invalid or missing."""


class ColetoInputError(ColetoError):
    """Raised when input files cannot be read or produce no usable content."""


class ColetoNoDifferencesError(ColetoError):
    """Raised when no differences are found between the two texts."""
