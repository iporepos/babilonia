# SPDX-License-Identifier: GPL-3.0-or-later
#
# Copyright (C) 2025 The Project Authors
# See pyproject.toml for authors/maintainers.
# See LICENSE for license details.
"""
Track the balance of several accounts against their levels, in one page.

This script reads a config file listing accounts, builds each account's
monthly balance panel from its own folder (T1 statements, ``SALDOS``
files and levels file, as :mod:`babilonia.tools.cashflow` does) and
writes a single self-contained HTML page: the total, one card per
account, the balances stacked into the total, every account on the same
scale with its own levels, and a table of month-end balances.

The page has no external resources: charts are inline SVG, so it opens
offline and can be kept as a monthly record. A ``light`` or ``dark``
theme colors both the page and its charts.

Config File
-----------

TOML or JSON, by extension. Account folders are relative to the config
file. ``label`` and ``color`` are optional.

.. tab-set::
    :sync-group: format

    .. tab-item:: TOML
        :sync: toml

        .. code-block:: toml

            title = "Reserves"
            output = "RESERVES.html"   # optional, next to the config
            theme = "dark"             # optional: "light" (default) or "dark"

            [[accounts]]
            label = "CDB PJ"
            folder = "bb/cdbpj"
            type = "bb-cdbpj"

            [[accounts]]
            label = "CDB DI"
            folder = "bb/cdbdi"
            type = "bb-cdbdi"
            color = "tab:purple"

    .. tab-item:: JSON
        :sync: json

        .. code-block:: json

            {
                "title": "Reserves",
                "output": "RESERVES.html",
                "theme": "dark",
                "accounts": [
                    {"label": "CDB PJ", "folder": "bb/cdbpj", "type": "bb-cdbpj"},
                    {"label": "CDB DI", "folder": "bb/cdbdi", "type": "bb-cdbdi",
                     "color": "tab:purple"}
                ]
            }

Totals
------

An account counts as zero before its first month of data. Headline
figures are taken on the latest month every account has a balance for,
so an account that lags behind holds the whole total back instead of
dropping out of it. Only goals and benchmarks add up across accounts: an
account's goal is its first ``reference`` level that is not a benchmark,
and benchmarks (``follow: "contributions"``) are summed by name. Warning
and critical levels stay per account.

Script Examples
---------------

.. code-block:: bash

    python -m babilonia.tools.level_tracker --config reserves.toml

"""

# IMPORTS
# ***********************************************************************

# Native imports
# =======================================================================
import io
import json
import html
import glob
import argparse
import tomllib
from pathlib import Path

# External imports
# =======================================================================
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

# Project-level imports
# =======================================================================
from babilonia.tools.core import *
from babilonia.tools.cashflow import load_saldos
from babilonia.accounting import (
    CashFlow,
    LEVEL_STATUS_STYLE,
    BALANCE_YEAR_TICKS_AFTER,
)

# CONSTANTS
# ***********************************************************************

# account colors: no green, amber or red, which belong to status
ACCOUNT_COLORS = (
    "tab:blue",
    "tab:purple",
    "tab:cyan",
    "tab:brown",
    "tab:pink",
    "tab:olive",
    "tab:gray",
)
LEVEL_KIND_COLORS = {
    "reference": "#555555",
    "warning": LEVEL_STATUS_STYLE["warning"]["color"],
    "critical": LEVEL_STATUS_STYLE["critical"]["color"],
}
MM_PER_INCH = 25.4
# small multiples wrap to a new row past this many panels
PANELS_PER_ROW = 4
# page and chart colors; status and account colors are shared by both
THEMES = {
    "light": {
        "bg": "#ffffff",
        "fg": "#1f2328",
        "muted": "#656d76",
        "line": "#d0d7de",
        "card": "#f6f8fa",
        "reference": "#555555",
    },
    "dark": {
        "bg": "#0d1117",
        "fg": "#e6edf3",
        "muted": "#8d96a0",
        "line": "#30363d",
        "card": "#161b22",
        "reference": "#9aa4ae",
    },
}


# FUNCTIONS
# ***********************************************************************

# Loading
# =======================================================================


def load_tracker_config(file_config):
    """
    Load the tracker config from a TOML or JSON file.

    :param file_config: Path to the config file.
    :type file_config: str or pathlib.Path
    :return: The config, with each account's ``folder`` resolved against
        the config file's folder and a ``label`` and ``color`` set.
    :rtype: dict
    """
    file_config = Path(file_config)
    if file_config.suffix == ".toml":
        with open(file_config, "rb") as f:
            config = tomllib.load(f)
    else:
        with open(file_config, "r", encoding="utf-8") as f:
            config = json.load(f)
    if not config.get("accounts"):
        raise ValueError(f"{file_config} needs an 'accounts' list")
    config.setdefault("theme", "light")
    if config["theme"] not in THEMES:
        raise ValueError(f"theme must be one of {tuple(THEMES)}")
    for i, acc in enumerate(config["accounts"]):
        for key in ("folder", "type"):
            if key not in acc:
                raise ValueError(f"account {i + 1} needs a '{key}'")
        if acc["type"] not in PARSERS:
            raise ValueError(f"account {i + 1}: unknown type {acc['type']!r}")
        acc["folder"] = (file_config.parent / acc["folder"]).resolve()
        acc.setdefault("label", acc["type"])
        acc.setdefault("color", ACCOUNT_COLORS[i % len(ACCOUNT_COLORS)])
    return config


def load_account_panel(folder, data_type):
    """
    Monthly balance panel of one account, built from its folder.

    :param folder: Bank/account folder (year subfolders inside).
    :type folder: pathlib.Path
    :param data_type: Account type, e.g. ``"bb-cdbdi"``.
    :type data_type: str
    :return: The panel from :meth:`CashFlow.get_balance_panel` and the
        level rules (``None`` without a levels file).
    :rtype: tuple
    """
    pattern = get_file_pattern_statement_t0(data_type=data_type, folder=folder)
    ls_files = sorted(glob.glob(pattern.replace("T0.csv", "T1.csv")))
    if ls_files:
        df = concat_dfs(ls_files=ls_files)
        df["Data"] = pd.to_datetime(df["Data"])
        df["Valor"] = df["Valor"].astype(float)
    else:
        df = pd.DataFrame({"Data": pd.to_datetime([]), "Valor": []})
    saldos, _ = load_saldos(folder=folder, data_type=data_type)
    levels = CashFlow.load_levels(folder=folder)
    cols = [c for c in ("Data", "Valor", "Categoria") if c in df.columns]
    panel = CashFlow.get_balance_panel(df=df[cols], levels=levels, saldos=saldos)
    return panel, levels


# Summaries
# =======================================================================


def get_goal(levels):
    """First ``reference`` level that is not a benchmark, or ``None``."""
    for lv in CashFlow._level_list(levels=levels):
        if lv["kind"] == "reference" and lv.get("follow") != "contributions":
            return lv
    return None


def get_benchmarks(levels):
    """Benchmark levels (``follow: "contributions"``) of an account."""
    return [
        lv
        for lv in CashFlow._level_list(levels=levels)
        if lv.get("follow") == "contributions"
    ]


def combine_panels(accounts):
    """
    One table of month-end balances, goals and benchmarks across accounts.

    Goals and benchmarks are compared only with the balances of the
    accounts that have them: an account without a goal must not count
    toward the others' goals.

    :param accounts: Accounts with ``label``, ``panel`` and ``levels``.
    :type accounts: list
    :return: The table and which accounts each total covers. The table is
        indexed by ``Mes``, from the first month with data to the latest
        month every account shares, with one balance column per label
        (zero before an account's first data) and ``Total``; when any
        account has a goal, ``Goal`` (sum of goals) and ``Goal_base`` (sum
        of those accounts' balances); for each benchmark name,
        ``Bench_<name>`` and ``Bench_<name>_base`` likewise. The second
        item maps ``"Goal"`` and each ``Bench_<name>`` to the labels
        covered.
    :rtype: tuple
    """
    firsts, lasts = [], []
    for acc in accounts:
        data = acc["panel"].set_index("Mes")["Saldo"].dropna()
        firsts.append(data.index.min())
        lasts.append(data.index.max())
    months = pd.period_range(min(firsts), min(lasts), freq="M").strftime("%Y-%m")

    out = pd.DataFrame(index=pd.Index(months, name="Mes"))
    sums, covered = {}, {}

    def _add(col, label, level_values, balance):
        # sum one goal or benchmark and the balances it is compared with
        if col not in sums:
            sums[col] = pd.Series(0.0, index=out.index)
            sums[f"{col}_base"] = pd.Series(0.0, index=out.index)
            covered[col] = []
        sums[col] += level_values.fillna(0.0)
        sums[f"{col}_base"] += balance
        covered[col].append(label)

    for acc in accounts:
        p = acc["panel"].set_index("Mes").reindex(out.index)
        balance = p["Saldo"].fillna(0.0)
        out[acc["label"]] = balance
        goal = get_goal(levels=acc["levels"])
        if goal is not None:
            _add("Goal", acc["label"], p[f"Level_{goal['name']}"], balance)
        for b in get_benchmarks(levels=acc["levels"]):
            _add(f"Bench_{b['name']}", acc["label"], p[f"Level_{b['name']}"], balance)
    out["Total"] = out[[a["label"] for a in accounts]].sum(axis=1)
    for col, values in sums.items():
        out[col] = values
    return out, covered


def summarize_account(account):
    """
    Card figures of one account, on its latest month with a balance.

    :param account: Account with ``label``, ``panel`` and ``levels``.
    :type account: dict
    :return: ``month``, ``balance``, ``status``, ``goal`` (or ``None``),
        ``next_line`` (name and value of the nearest warning or critical
        level below the balance, or ``None``) and ``benchmarks`` (name,
        value and gap for each).
    :rtype: dict
    """
    panel, levels = account["panel"], account["levels"]
    last = panel.loc[panel["Saldo"].notna()].iloc[-1]
    goal = get_goal(levels=levels)
    below = [
        (last[f"Level_{lv['name']}"], lv["name"], lv["kind"])
        for lv in CashFlow._level_list(levels=levels)
        if lv["kind"] in ("warning", "critical")
        and last[f"Level_{lv['name']}"] <= last["Saldo"]
    ]
    nearest = max(below) if below else None
    return {
        "month": last["Mes"],
        "balance": last["Saldo"],
        "status": last["Status"] or "ok",
        "goal": None if goal is None else last[f"Level_{goal['name']}"],
        "next_line": None if nearest is None else nearest,
        "benchmarks": [
            (
                b["name"],
                last[f"Level_{b['name']}"],
                last["Saldo"] - last[f"Level_{b['name']}"],
            )
            for b in get_benchmarks(levels=levels)
        ],
    }


# Charts
# =======================================================================


def _svg(fig):
    """Render a figure to an inline SVG string and close it."""
    buf = io.StringIO()
    fig.savefig(buf, format="svg", bbox_inches="tight")
    plt.close(fig)
    svg = buf.getvalue()
    return svg[svg.index("<svg") :]


def _chart_rc(theme):
    """Matplotlib settings that put a chart on the page's theme."""
    t = THEMES[theme]
    return {
        "figure.facecolor": t["bg"],
        "axes.facecolor": t["bg"],
        "savefig.facecolor": t["bg"],
        "axes.edgecolor": t["muted"],
        "text.color": t["fg"],
        "axes.labelcolor": t["fg"],
        "xtick.color": t["muted"],
        "ytick.color": t["muted"],
        "legend.labelcolor": t["fg"],
    }


def _month_axis(ax, months, fontsize=7):
    """
    Month letters with the year under each January (or the first), or,
    past :data:`BALANCE_YEAR_TICKS_AFTER` months, only the Januaries
    labeled with their year and an unlabeled tick on the other months.
    """
    x = np.arange(len(months))
    jan = [i for i, m in enumerate(months) if m[5:7] == "01"]
    if len(months) > BALANCE_YEAR_TICKS_AFTER:
        ax.set_xticks(jan)
        ax.set_xticklabels([months[i][:4] for i in jan], fontsize=fontsize)
        ax.set_xticks([i for i in x if i not in jan], minor=True)
        ax.tick_params(axis="x", which="minor", length=2)
    else:
        labels = []
        for i, m in enumerate(months):
            letter = "JFMAMJJASOND"[int(m[5:7]) - 1]
            year = i in jan or (i == 0 and not jan)
            labels.append(f"{letter}\n{m[:4]}" if year else letter)
        ax.set_xticks(x)
        ax.set_xticklabels(labels, fontsize=fontsize)
    ax.set_xlim(-0.5, len(months) - 0.5)


def plot_stacked(table, accounts, covered, theme="light"):
    """
    Balances stacked into the total, with the summed goal and benchmarks.

    A summed goal or benchmark is drawn only when every account has it,
    since the stack always holds every account.

    :param table: Table from :func:`combine_panels`.
    :type table: pandas.DataFrame
    :param accounts: Accounts with ``label`` and ``color``.
    :type accounts: list
    :param covered: Labels covered by each total, from
        :func:`combine_panels`.
    :type covered: dict
    :param theme: ``"light"`` or ``"dark"``, see :data:`THEMES`.
    :type theme: str
    :return: Inline SVG.
    :rtype: str
    """
    with plt.rc_context(rc=_chart_rc(theme=theme)):
        fig, ax = plt.subplots(figsize=(180 / MM_PER_INCH, 85 / MM_PER_INCH))
        return _draw_stacked(
            fig=fig,
            ax=ax,
            table=table,
            accounts=accounts,
            covered=covered,
            reference=THEMES[theme]["reference"],
        )


def _draw_stacked(fig, ax, table, accounts, covered, reference):
    """Body of :func:`plot_stacked`, drawn under the theme's settings."""
    x = np.arange(len(table))
    ax.stackplot(
        x,
        [table[a["label"]] for a in accounts],
        labels=[a["label"] for a in accounts],
        colors=[a["color"] for a in accounts],
        alpha=0.85,
        step="mid",
    )
    for col, labels in covered.items():
        if len(labels) < len(accounts):
            continue
        is_goal = col == "Goal"
        ax.step(
            x,
            table[col],
            where="mid",
            color=LEVEL_STATUS_STYLE["ok"]["color"] if is_goal else reference,
            linestyle="--",
            linewidth=1,
            label="Goal" if is_goal else col[len("Bench_") :],
        )
    ax.yaxis.set_major_formatter(
        FuncFormatter(lambda v, p: CashFlow.format_compact(x=v, decimals=0))
    )
    ax.tick_params(axis="y", labelsize=7)
    _month_axis(ax=ax, months=list(table.index))
    ax.set_ylim(bottom=0)
    # below the plot, never over the stack
    ax.legend(
        fontsize=7,
        frameon=False,
        loc="upper center",
        bbox_to_anchor=(0.5, -0.18),
        ncol=min(4, len(accounts) + len(covered)),
    )
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    return _svg(fig=fig)


def plot_accounts(table, accounts, theme="light"):
    """
    One panel per account, all on the same y-scale, each with its levels.

    Panels wrap to a new row past :data:`PANELS_PER_ROW`.

    :param table: Table from :func:`combine_panels` (sets the months).
    :type table: pandas.DataFrame
    :param accounts: Accounts with ``label``, ``color``, ``panel`` and
        ``levels``.
    :type accounts: list
    :param theme: ``"light"`` or ``"dark"``, see :data:`THEMES`.
    :type theme: str
    :return: Inline SVG.
    :rtype: str
    """
    with plt.rc_context(rc=_chart_rc(theme=theme)):
        return _draw_accounts(table=table, accounts=accounts, theme=theme)


def _draw_accounts(table, accounts, theme):
    """Body of :func:`plot_accounts`, drawn under the theme's settings."""
    kind_colors = {**LEVEL_KIND_COLORS, "reference": THEMES[theme]["reference"]}
    n = len(accounts)
    ncols = min(n, PANELS_PER_ROW)
    nrows = -(-n // ncols)
    fig, axes = plt.subplots(
        nrows,
        ncols,
        figsize=(180 / MM_PER_INCH, nrows * 60 / MM_PER_INCH),
        sharey=True,
        squeeze=False,
    )
    months = list(table.index)
    x = np.arange(len(months))
    flat = axes.flatten()
    for ax, acc in zip(flat, accounts):
        p = acc["panel"].set_index("Mes").reindex(months)
        for lv in CashFlow._level_list(levels=acc["levels"]):
            color = lv.get("color") or kind_colors[lv["kind"]]
            ax.step(
                x,
                p[f"Level_{lv['name']}"],
                where="mid",
                color=color,
                linestyle="--",
                linewidth=0.8,
            )
        ax.step(x, p["Saldo"], where="mid", color=acc["color"], linewidth=1.6)
        ax.set_title(acc["label"], fontsize=7)
        _month_axis(ax=ax, months=months, fontsize=5)
        ax.yaxis.set_major_formatter(
            FuncFormatter(lambda v, p: CashFlow.format_compact(x=v, decimals=0))
        )
        ax.tick_params(axis="y", labelsize=6)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
    for ax in flat[n:]:
        ax.set_visible(False)
    flat[0].set_ylim(bottom=0)
    fig.subplots_adjust(hspace=0.45, wspace=0.12)
    return _svg(fig=fig)


# Page
# =======================================================================

CSS = """
body { font-family: -apple-system, "Segoe UI", Roboto, sans-serif; color: var(--fg);
       background: var(--bg); max-width: 980px; margin: 24px auto; padding: 0 16px; }
h1 { font-size: 1.4rem; margin: 0 0 4px; }
h2 { font-size: 1.05rem; margin: 28px 0 8px; }
.muted { color: var(--muted); font-size: 0.85rem; }
.headline { display: flex; gap: 32px; flex-wrap: wrap; margin: 16px 0; }
.headline div b { display: block; font-size: 1.5rem; }
.cards { display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: 12px; }
.card { background: var(--card); border: 1px solid var(--line); border-radius: 8px;
        padding: 12px; border-left: 6px solid var(--accent); }
.card .name { font-weight: 600; }
.card .bal { font-size: 1.3rem; margin: 4px 0; }
.badge { display: inline-block; font-size: 0.75rem; padding: 1px 8px; border-radius: 10px;
         color: #fff; background: var(--status); float: right; }
.chart svg { width: 100%; height: auto; }
table { border-collapse: collapse; width: 100%; font-size: 0.8rem; }
th, td { padding: 4px 8px; border-bottom: 1px solid var(--line); text-align: right; }
th:first-child, td:first-child { text-align: left; }
td.total, th.total { font-weight: 600; }
"""


def _css(theme):
    """Page CSS: the theme's colors as variables, then the static rules."""
    t = THEMES[theme]
    root = (
        f":root {{ color-scheme: {theme}; --fg: {t['fg']}; --muted: {t['muted']};"
        f" --line: {t['line']}; --bg: {t['bg']}; --card: {t['card']}; }}"
    )
    return root + CSS


def _money(value):
    """Full currency value, e.g. ``"178,091.96"``."""
    return f"{value:,.2f}"


def _signed(value):
    """Signed currency value, e.g. ``"+1,234.00"`` or ``"-553.21"``."""
    return f"{value:+,.2f}"


def build_html(title, table, covered, accounts, summaries, theme="light"):
    """
    The whole page, as one HTML string.

    :param title: Page title.
    :type title: str
    :param table: Table from :func:`combine_panels`.
    :type table: pandas.DataFrame
    :param covered: Labels covered by each total, from
        :func:`combine_panels`.
    :type covered: dict
    :param accounts: Accounts with ``label``, ``color``, ``panel`` and
        ``levels``.
    :type accounts: list
    :param summaries: Output of :func:`summarize_account`, per account.
    :type summaries: list
    :param theme: ``"light"`` or ``"dark"``, see :data:`THEMES`.
    :type theme: str
    :return: HTML document.
    :rtype: str
    """
    esc = html.escape
    last = table.iloc[-1]
    month = table.index[-1]

    # headline
    n_acc = len(accounts)
    parts = [f"<div>Total<b>{_money(last['Total'])}</b></div>"]
    for col, labels in covered.items():
        base, target = last[f"{col}_base"], last[col]
        if not target:
            continue
        scope = "" if len(labels) == n_acc else " of " + ", ".join(map(esc, labels))
        if col == "Goal":
            parts.append(
                f"<div>Goals{scope}<b>{base / target:.0%}</b>"
                f"<span class='muted'>{_money(base)} of {_money(target)}</span></div>"
            )
        else:
            gap = base - target
            parts.append(
                f"<div>vs {esc(col[len('Bench_'):])}{scope}<b>{_signed(gap)}</b>"
                f"<span class='muted'>({gap / target:+.2%})</span></div>"
            )

    # cards: flag the accounts behind the most recent one
    newest = max(s["month"] for s in summaries)
    cards = []
    for acc, s in zip(accounts, summaries):
        st = LEVEL_STATUS_STYLE[s["status"]]
        lines = []
        if s["goal"]:
            lines.append(f"{s['balance'] / s['goal']:.0%} of goal {_money(s['goal'])}")
        if s["next_line"] is not None:
            value, name, kind = s["next_line"]
            lines.append(f"{_money(s['balance'] - value)} above {esc(name)} ({kind})")
        for name, bench, gap in s["benchmarks"]:
            lines.append(f"vs {esc(name)}: {_signed(gap)} ({gap / bench:+.2%})")
        stale = "" if s["month"] == newest else " &middot; behind the others"
        cards.append(
            f"<div class='card' style='--accent:{acc['color']};--status:{st['color']}'>"
            f"<span class='badge'>{st['label']}</span>"
            f"<div class='name'>{esc(acc['label'])}</div>"
            f"<div class='bal'>{_money(s['balance'])}</div>"
            + "".join(f"<div class='muted'>{l}</div>" for l in lines)
            + f"<div class='muted'>as of {s['month']}{stale}</div></div>"
        )

    # table, newest month first
    labels = [a["label"] for a in accounts]
    head = "".join(f"<th>{esc(l)}</th>" for l in labels)
    rows = "".join(
        f"<tr><td>{m}</td>"
        + "".join(f"<td>{_money(r[l])}</td>" for l in labels)
        + f"<td class='total'>{_money(r['Total'])}</td></tr>"
        for m, r in table.iloc[::-1].iterrows()
    )

    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title><style>{_css(theme=theme)}</style></head>
<body>
<h1>{esc(title)}</h1>
<div class="muted">as of {month} &middot; gross balances (capital + interest)</div>
<div class="headline">{''.join(parts)}</div>
<div class="cards">{''.join(cards)}</div>
<h2>Total</h2>
<div class="chart">{plot_stacked(table=table, accounts=accounts, covered=covered, theme=theme)}</div>
<h2>Accounts, same scale</h2>
<div class="chart">{plot_accounts(table=table, accounts=accounts, theme=theme)}</div>
<h2>Month-end balances</h2>
<table><tr><th>Month</th>{head}<th class="total">Total</th></tr>{rows}</table>
</body></html>
"""


def get_tracker_arguments():
    """
    Parse the command line.

    :return: Arguments with ``config``, ``output`` and ``theme``.
    :rtype: argparse.Namespace
    """
    parser = argparse.ArgumentParser(description="Track balances against levels.")
    parser.add_argument("-c", "--config", required=True, help="TOML or JSON file.")
    parser.add_argument("-o", "--output", default=None, help="HTML file to write.")
    parser.add_argument(
        "--theme", default=None, choices=tuple(THEMES), help="Overrides the config."
    )
    return parser.parse_args()


def main():
    args = get_tracker_arguments()
    file_config = Path(args.config)
    config = load_tracker_config(file_config=file_config)

    accounts = []
    for acc in config["accounts"]:
        panel, levels = load_account_panel(folder=acc["folder"], data_type=acc["type"])
        accounts.append({**acc, "panel": panel, "levels": levels})
        print(f" {acc['label']:<24} {acc['folder']}")

    table, covered = combine_panels(accounts=accounts)
    summaries = [summarize_account(account=acc) for acc in accounts]
    page = build_html(
        title=config.get("title", "Level tracker"),
        table=table,
        covered=covered,
        accounts=accounts,
        summaries=summaries,
        theme=args.theme or config["theme"],
    )

    if args.output:
        file_out = Path(args.output)
    else:
        file_out = file_config.parent / config.get("output", f"{file_config.stem}.html")
    file_out.write_text(page, encoding="utf-8")
    print(f" Output : {file_out}")
    return None


# SCRIPT
# ***********************************************************************
if __name__ == "__main__":
    main()
