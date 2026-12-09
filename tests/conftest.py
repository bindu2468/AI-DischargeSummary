# =============================================================================
#  Filename: conftest.py
#
#  Short Description: Shared fixtures: the two synthetic charts and the drug
#                     reference, loaded once per session.
#
#  Creation date: 2026-11-26
#  Author: Asif Qamar
#
#  SupportVectors AI Labs  |  AI Agents Interview Drill 01: The Discharge Summary
#  Copyright (c) 2026 SupportVectors AI Labs, Fremont, California.
#  All rights reserved. For the personal use of drill participants only;
#  not to be copied, shared, or used for training without written permission.
# =============================================================================
"""Shared fixtures for the drill's tests."""

from pathlib import Path

import pytest

from discharge.chart import Chart, ChartReader
from discharge.safety import DrugSafety

DATA = Path(__file__).parent.parent / "data"


@pytest.fixture(scope="session")
def data_dir() -> Path:
    """Return the directory holding the synthetic charts and the drug reference."""
    return DATA


@pytest.fixture(scope="session")
def brennan() -> Chart:
    """Return Harold Brennan's chart (heart failure; three planted narrative errors)."""
    return ChartReader.load(path=DATA / "brennan.json")


@pytest.fixture(scope="session")
def delgado() -> Chart:
    """Return Rosa Delgado's chart (cellulitis; shuffled events; a clean narrative)."""
    return ChartReader.load(path=DATA / "delgado.json")


@pytest.fixture(scope="session")
def reference() -> DrugSafety:
    """Return the illustrative drug reference, wrapped for the safety checks."""
    return DrugSafety.load(path=DATA / "drug_reference.json")
