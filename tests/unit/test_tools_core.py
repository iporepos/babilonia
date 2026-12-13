# SPDX-License-Identifier: GPL-3.0-or-later
#
# Copyright (C) 2025 The Project Authors
# See pyproject.toml for authors/maintainers.
# See LICENSE for license details.
"""
Unit tests for :mod:`babilonia.tools.core`.

Covers the glob patterns that every tool uses to find its input files,
checked against a real folder tree so they hold on any OS.

From the terminal, run:

.. code-block:: bash

    python -m tests.unit.test_tools_core


"""

# ***********************************************************************
# IMPORTS
# ***********************************************************************
# import modules from other libs

# Native imports
# =======================================================================
import glob
import shutil
import tempfile
import unittest
from pathlib import Path

# ... {develop}

# Project-level imports
# =======================================================================
from babilonia.tools.core import (
    get_file_pattern_statement_t0,
    get_file_pattern_cashflow_daily,
)

# ... {develop}


# ***********************************************************************
# CLASSES
# ***********************************************************************


class TestFilePatterns(unittest.TestCase):

    # Setup methods
    # -------------------------------------------------------------------

    @classmethod
    def setUpClass(cls):
        """
        Runs once before all tests in this class: build a two-year account tree.
        """
        cls.folder = Path(tempfile.mkdtemp())
        ls_files = [
            "2024/EXTRATO_BB_CC_2024-01_T0.csv",
            "2024/EXTRATO_BB_CC_2024-02_T0.csv",
            "2024/CAIXA_BB_CC_2024_DIARIO.csv",
            "2025/EXTRATO_BB_CC_2025-01_T0.csv",
            "2025/EXTRATO_BB_CC_2025-01_T1.csv",
            "2025/CAIXA_BB_CC_2025_DIARIO.csv",
            "2025/EXTRATO_BB_PP_2025-01_T0.csv",  # other account, never matched
        ]
        for f in ls_files:
            file_path = cls.folder / f
            file_path.parent.mkdir(parents=True, exist_ok=True)
            file_path.touch()
        return None

    # Testing methods
    # -------------------------------------------------------------------

    def _names(self, pattern):
        return sorted(Path(f).name for f in glob.glob(pattern))

    def test_statement_all_years(self):
        pattern = get_file_pattern_statement_t0(data_type="bb-cc", folder=self.folder)
        self.assertEqual(
            self._names(pattern=pattern),
            [
                "EXTRATO_BB_CC_2024-01_T0.csv",
                "EXTRATO_BB_CC_2024-02_T0.csv",
                "EXTRATO_BB_CC_2025-01_T0.csv",
            ],
        )

    def test_statement_one_year(self):
        pattern = get_file_pattern_statement_t0(
            data_type="bb-cc", folder=self.folder, year=2025
        )
        self.assertEqual(self._names(pattern=pattern), ["EXTRATO_BB_CC_2025-01_T0.csv"])

    def test_statement_t1_swap(self):
        # tools swap the suffix on the returned string to find T1 files
        pattern = get_file_pattern_statement_t0(data_type="bb-cc", folder=self.folder)
        pattern = pattern.replace("T0.csv", "T1.csv")
        self.assertEqual(self._names(pattern=pattern), ["EXTRATO_BB_CC_2025-01_T1.csv"])

    def test_cashflow_daily(self):
        pattern = get_file_pattern_cashflow_daily(data_type="bb-cc", folder=self.folder)
        self.assertEqual(
            self._names(pattern=pattern),
            ["CAIXA_BB_CC_2024_DIARIO.csv", "CAIXA_BB_CC_2025_DIARIO.csv"],
        )

    # Tear down methods
    # -------------------------------------------------------------------

    @classmethod
    def tearDownClass(cls):
        """
        Runs once after all tests in this class.
        """
        shutil.rmtree(cls.folder)
        return None


# ***********************************************************************
# SCRIPT
# ***********************************************************************
# standalone behaviour as a script
if __name__ == "__main__":

    # Call all tests in the module
    # ===================================================================
    unittest.main()
