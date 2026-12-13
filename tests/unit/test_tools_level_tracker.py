# SPDX-License-Identifier: GPL-3.0-or-later
#
# Copyright (C) 2025 The Project Authors
# See pyproject.toml for authors/maintainers.
# See LICENSE for license details.
"""
Unit tests for :mod:`babilonia.tools.level_tracker`.

Two synthetic accounts with different spans: totals, goal and benchmark
scope, card figures, the config file and the page itself.

From the terminal, run:

.. code-block:: bash

    python -m tests.unit.test_tools_level_tracker


"""

# ***********************************************************************
# IMPORTS
# ***********************************************************************
# import modules from other libs

# Native imports
# =======================================================================
import tempfile
import unittest
from pathlib import Path

# External imports
# =======================================================================
import pandas as pd

# Project-level imports
# =======================================================================
from babilonia.accounting import CashFlow
from babilonia.tools.level_tracker import (
    THEMES,
    build_html,
    combine_panels,
    load_tracker_config,
    summarize_account,
)

# ***********************************************************************
# CLASSES
# ***********************************************************************


class TestLevelTracker(unittest.TestCase):

    # Setup methods
    # -------------------------------------------------------------------

    @staticmethod
    def _account(label, rows, levels):
        df = pd.DataFrame(rows, columns=["Data", "Valor", "Categoria"])
        df["Data"] = pd.to_datetime(df["Data"])
        panel = CashFlow.get_balance_panel(df=df, levels=levels)
        return {"label": label, "color": "tab:blue", "panel": panel, "levels": levels}

    def setUp(self):
        """
        Runs before each test method.
        """
        self.tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self.tmp.name)
        # A: Jan to Mar, a goal, a warning and a benchmark
        levels_a = [
            {"name": "goal", "value": 3000, "kind": "reference"},
            {"name": "alert", "value": 500, "kind": "warning"},
            {
                "name": "selic",
                "kind": "reference",
                "follow": "contributions",
                "categories": ["aplicacao"],
                "growth_yearly": 0.0,
            },
        ]
        rows_a = [
            ("2026-01-05", 1000.0, "aplicacao"),
            ("2026-02-05", 1000.0, "aplicacao"),
            ("2026-03-31", 10.0, "rendimento"),
        ]
        # B: Feb to Apr, no levels
        rows_b = [
            ("2026-02-10", 400.0, "aplicacao"),
            ("2026-04-10", 100.0, "aplicacao"),
        ]
        self.accounts = [
            self._account(label="A", rows=rows_a, levels=levels_a),
            self._account(label="B", rows=rows_b, levels=None),
        ]
        return None

    # Testing methods
    # -------------------------------------------------------------------

    def test_combine_span_and_zero_before_start(self):
        table, _ = combine_panels(accounts=self.accounts)
        # first month with data to the last month both share (A ends Mar)
        self.assertEqual(list(table.index), ["2026-01", "2026-02", "2026-03"])
        self.assertEqual(table.loc["2026-01", "B"], 0.0)
        self.assertEqual(table.loc["2026-03", "Total"], 2010.0 + 400.0)

    def test_goal_and_benchmark_scope(self):
        table, covered = combine_panels(accounts=self.accounts)
        # only A has them: B's balance must not count toward them
        self.assertEqual(covered, {"Goal": ["A"], "Bench_selic": ["A"]})
        self.assertEqual(table.loc["2026-03", "Goal_base"], 2010.0)
        self.assertEqual(table.loc["2026-03", "Bench_selic"], 2000.0)

    def test_summary(self):
        s = summarize_account(account=self.accounts[0])
        self.assertEqual(s["month"], "2026-03")
        self.assertEqual(s["goal"], 3000.0)
        self.assertEqual(s["next_line"][1], "alert")
        name, bench, gap = s["benchmarks"][0]
        self.assertEqual((name, bench, gap), ("selic", 2000.0, 10.0))

    def test_html(self):
        table, covered = combine_panels(accounts=self.accounts)
        summaries = [summarize_account(account=a) for a in self.accounts]
        page = build_html(
            title="Test <reserves>",
            table=table,
            covered=covered,
            accounts=self.accounts,
            summaries=summaries,
        )
        self.assertIn("Test &lt;reserves&gt;", page)  # escaped
        self.assertIn("2,410.00", page)  # total
        self.assertIn("Goals of A", page)  # partial scope is named
        self.assertEqual(page.count("<svg"), 2)
        # A ends in March, B in April: only A is behind
        self.assertEqual(page.count("behind the others"), 1)

    def test_html_dark(self):
        table, covered = combine_panels(accounts=self.accounts)
        summaries = [summarize_account(account=a) for a in self.accounts]
        page = build_html(
            title="T",
            table=table,
            covered=covered,
            accounts=self.accounts,
            summaries=summaries,
            theme="dark",
        )
        bg = THEMES["dark"]["bg"]
        self.assertIn(f"--bg: {bg}", page)  # page
        self.assertGreaterEqual(page.lower().count(f"fill: {bg}"), 2)  # charts
        self.assertNotIn(THEMES["light"]["bg"], page)

    def test_config_rejects_unknown_theme(self):
        file_config = self.folder / "tracker.json"
        file_config.write_text(
            '{"theme": "sepia", "accounts": [{"folder": "x", "type": "bb-cdbdi"}]}',
            encoding="utf-8",
        )
        with self.assertRaises(ValueError):
            load_tracker_config(file_config=file_config)

    def test_config_toml(self):
        text = (
            'title = "T"\n'
            "[[accounts]]\n"
            'folder = "bb/cdbdi"\n'
            'type = "bb-cdbdi"\n'
            'label = "DI"  # comment\n'
            "[[accounts]]\n"
            'folder = "bb/cdbpg"\n'
            'type = "bb-cdbpg"\n'
        )
        file_config = self.folder / "tracker.toml"
        file_config.write_text(text, encoding="utf-8")
        config = load_tracker_config(file_config=file_config)
        first, second = config["accounts"]
        self.assertEqual(first["folder"], (self.folder / "bb/cdbdi").resolve())
        self.assertEqual(second["label"], "bb-cdbpg")  # defaults to the type
        self.assertNotEqual(first["color"], second["color"])

    def test_config_rejects_unknown_type(self):
        file_config = self.folder / "tracker.json"
        file_config.write_text(
            '{"accounts": [{"folder": "x", "type": "bb-nope"}]}', encoding="utf-8"
        )
        with self.assertRaises(ValueError):
            load_tracker_config(file_config=file_config)

    # Tear down methods
    # -------------------------------------------------------------------
    def tearDown(self):
        """
        Runs after each test method.
        """
        self.tmp.cleanup()
        return None


# ***********************************************************************
# SCRIPT
# ***********************************************************************
# standalone behaviour as a script
if __name__ == "__main__":

    # Call all tests in the module
    # ===================================================================
    unittest.main()
