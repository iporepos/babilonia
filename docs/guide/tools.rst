.. _tools:

Command-line tools
#######################################################################

The modules in ``babilonia.tools`` are scripts that process a whole
account folder in one call. They are run as Python modules and share
the same basic arguments: ``--folder`` points to the account folder,
``--type`` names the account type and ``--year`` optionally limits the
run to a single year. The account types are ``bb-cc``, ``bb-pp``,
``bb-ccpj``, ``bb-cdb`` and ``nubank-credito``.

Folder layout
***********************************************************************

The tools expect one folder per bank account, with one subfolder per
year holding that year's statements. File names follow a fixed
convention, built from the bank and account codes of the account type,
so a ``bb-cc`` account looks like this:

::

    bb/
    └── cc/                                 # --folder points here
        ├── 2024/
        │   ├── EXTRATO_BB_CC_2024-01_T0.csv
        │   └── EXTRATO_BB_CC_2024-02_T0.csv
        └── 2025/
            └── EXTRATO_BB_CC_2025-01_T0.csv

Files ending in ``_T0`` are the raw exports, exactly as downloaded from
the bank. The tools never modify them. Every later stage writes new
files beside them, which keeps the original data intact and lets any
stage be rerun from scratch.

The processing pipeline
***********************************************************************

The first step is :mod:`babilonia.tools.parse`, which reads each
``_T0`` file with the matching parser and writes its standardized
version as a ``_T1`` file in the same folder. Existing ``_T1`` files
are left alone, so a run only processes new statements.

.. code-block:: console

    python -m babilonia.tools.parse --folder ./bb/cc --type bb-cc

Next, :mod:`babilonia.tools.cashflow` gathers all ``_T1`` files and
writes daily, monthly and annual cash flow tables for each year, plus
merged tables covering the whole history and bar charts of the monthly
flows. Transactions are grouped by their actual date rather than by the
folder they were filed in, which matters for credit card invoices that
include purchases from the end of the previous year.

.. code-block:: console

    python -m babilonia.tools.cashflow --folder ./bb/cc --type bb-cc

Each yearly chart shows the monthly inflows above zero and outflows
below it, next to a histogram of the same values with their averages.
All years share one scale, so their charts can be compared side by side.

.. figure:: ../figs/cashflow_monthly.jpg
   :width: 100%
   :alt: Monthly inflow and outflow bars for one year, with a side histogram

   Monthly cash flow of a synthetic checking account. The large outflow
   in June is a one-off expense.

When statements arrive without categories, :mod:`babilonia.tools.categorize`
fills the ``Categoria`` column of the ``_T1`` files from a keyword
dictionary kept in the account folder, then reports the year's flows
broken down by category. Labels set by hand are kept, so the dictionary
only needs to cover recurring merchants. Use ``--dry-run`` to preview
the result without writing anything.

.. code-block:: console

    python -m babilonia.tools.categorize --folder ./bb/cc --type bb-cc --year 2025

Besides the tables, the report ranks the year's categories by total in
two charts, one for inflows and one for outflows, so that a large
income category does not flatten every expense bar.

.. figure:: ../figs/category_ranking.jpg
   :width: 80%
   :alt: Horizontal bars ranking expense categories by yearly total

   Outflow ranking for the same account. Each label gives the total and
   its share of the year's inflows.

Finally, :mod:`babilonia.tools.report` reads the daily tables written by
``cashflow`` together with a table of opening balances and prints a
formatted yearly report to the terminal.

.. code-block:: console

    python -m babilonia.tools.report --folder ./bb/cc --type bb-cc --year 2025

Optional files in the account folder adjust how the tools behave:
``cashflow`` and ``categorize`` configs set the plot style, the first
one also the language of the printed tables, and a ``levels`` file makes
``cashflow`` also track the account balance against target or alert
levels, as described in :ref:`Balance levels <levels>`. Each of these
files can be written in TOML, as ``cashflow.toml`` for instance, or in
JSON, as ``cashflow.json``. TOML is recommended because it takes
comments, and it is read first when both exist. Each tool's API page
describes its
inputs, outputs and options in full.

Tracking several accounts
***********************************************************************

Once a few accounts have their levels, :mod:`babilonia.tools.level_tracker`
puts them side by side. It reads a config file listing the accounts, in
TOML or JSON like the other config files, builds each balance from its
folder exactly as ``cashflow`` does, and writes one self-contained HTML
page: the total, a card per account with its status and distance to its
lines, the balances stacked into the total, every account on the same
scale with its own levels, and a table of month-end balances.

.. code-block:: console

    python -m babilonia.tools.level_tracker --config reserves.toml

The page has no external resources, so it opens offline and can be kept
as a monthly record. Setting ``theme = "dark"`` in the config, or passing
``--theme dark``, gives the page and its charts a dark palette. Totals stop at the latest month every account has a
balance for, so an account that is behind holds the total back rather
than silently dropping out of it. Goals and benchmarks add up across
accounts, compared only with the balances of the accounts that have
them, while warning and critical lines stay per account.
