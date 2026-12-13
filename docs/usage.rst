.. _usage:

Usage
#######################################################################

.. _quickview:

Overview
***********************************************************************

``babilonia`` can be used in two ways. As a Python library, it gives
you classes that read bank statements and invoices in the formats
issued by Brazilian banks and the national NFSe system, turn them into
plain ``pandas`` tables, and compute cash flow summaries from them. As
a set of command-line tools, it runs that same machinery over a folder
of statements, year after year, writing reports, tables and plots next
to your data.

The library is the foundation and the tools are a thin layer on top,
so anything the tools do can also be reproduced in a script or a
notebook.

.. seealso::

   For those who want to contribute, see :ref:`Development <development>`


.. _installation:

Installation
***********************************************************************

Install the latest release from PyPI into a Python 3.10+ environment:

.. code-block:: console

    python -m pip install babilonia

To try unreleased changes, install a branch straight from GitHub instead:

.. code-block:: console

    python -m pip install git+https://github.com/iporepos/babilonia.git@main


.. _guides:

Python library
***********************************************************************

All public classes live in :mod:`babilonia.accounting`. The examples
below cover the most common tasks; the :ref:`API <api>` pages document
every class and option.

Parse a bank statement
============================================

Each supported account has its own parser class, since every bank
exports its statements with different columns, encodings and sign
conventions. The parser loads the raw export and ``standardize()``
converts it to the canonical layout used everywhere else in the
library: ``Data``, ``Valor``, ``Categoria`` and ``Descricao``, with
dates parsed and values as signed numbers (inflows positive, outflows
negative).

Take a savings account statement exported from Banco do Brasil:

.. code-block:: text

    "Data","Histórico","Valor",
    "01/08/2025","Juros","3,83 C",
    "01/08/2025","Reajuste Monetário - BACEN","16,67 C",
    "11/08/2025","Transferência de Crédito","1.000,00 C",
    "15/09/2025","Saque","200,00 D",

.. code-block:: python

    from babilonia.accounting import CashFlowBBPP

    cf = CashFlowBBPP()
    cf.load_data(file_data="./extrato_poupanca.csv")
    cf.standardize()
    print(cf.data)

.. code-block:: text

            Data    Valor                   Categoria Descricao
    0 2025-08-01     3.83                       Juros
    1 2025-08-01    16.67  Reajuste Monetário - BACEN
    2 2025-08-11  1000.00    Transferência de Crédito
    3 2025-09-15  -200.00                       Saque

The available parsers are :class:`~babilonia.accounting.CashFlowBBCC`
(Banco do Brasil checking account), :class:`~babilonia.accounting.CashFlowBBCCPJ`
(the business variant), :class:`~babilonia.accounting.CashFlowBBPP`
(savings account), :class:`~babilonia.accounting.BBCDB` (CDB
investments) and :class:`~babilonia.accounting.CashFlowNUCredit`
(Nubank credit card invoices).

Analyze a cash flow
============================================

Once a statement is in the canonical layout, the base
:class:`~babilonia.accounting.CashFlow` class aggregates it. Its
``get_cashflow_report()`` method returns two tables for a given year:
a monthly panel with inflows, outflows, one column per category and a
running balance (``"Pannel"``), and a yearly summary per category with
totals, monthly averages and each category's share of total inflows
(``"Summary"``).

.. code-block:: python

    from babilonia.accounting import CashFlow

    cf = CashFlow()
    cf.load_data(file_data="./caixa_diario.csv")

    dc = CashFlow.get_cashflow_report(df=cf.data, year=2025, initial_cash=5000.0)
    print(dc["Summary"])

.. code-block:: text

        Ano                   Categoria    Total  Media  % Entradas
    0  2025                    ENTRADAS  1020.50  85.04      100.00
    1  2025                      SAIDAS  -200.00 -16.67       19.60
    2  2025                       Juros     3.83   0.32        0.38
    3  2025  Reajuste Monetário - BACEN    16.67   1.39        1.63
    4  2025    Transferência de Crédito  1000.00  83.33       97.99
    5  2025                       Saque  -200.00 -16.67       19.60

The panel always spans the twelve months of the year, so months
without movements show zero flow and carry the balance forward.
``CashFlow`` also provides the plotting methods used by the
command-line tools, including the balance-versus-levels chart.

Read NFSe invoices
============================================

:class:`~babilonia.accounting.NFSe` loads a single *Nota Fiscal de
Serviços Eletrônica* XML file, as downloaded from ``nfse.gov.br``, and
exposes its key fields as attributes:

.. code-block:: python

    from babilonia.accounting import NFSe

    nf = NFSe()
    nf.load_data(file_data="./nfse.xml")
    print(nf.date)           # '2025-09-01'
    print(nf.emitter)        # '27543216700666 -- PRESTADOR LTDA'
    print(nf.taker)          # '07704429000666 (CNPJ) -- TOMADOR LTDA'
    print(nf.service_value)  # 6666.0

For a folder of invoices, :class:`~babilonia.accounting.NFSeColl`
loads them all at once and gathers them in a single catalog table:

.. code-block:: python

    from babilonia.accounting import NFSeColl

    coll = NFSeColl()
    coll.load_folder(folder="./notas_fiscais/")
    print(coll.catalog[["name", "Date", "ValorServico", "Prestador"]])


Command-line tools
***********************************************************************

The modules in ``babilonia.tools`` are scripts that process a whole
account folder in one call. They are run as Python modules and share
the same basic arguments: ``--folder`` points to the account folder,
``--type`` names the account type and ``--year`` optionally limits the
run to a single year. The account types are ``bb-cc``, ``bb-pp``,
``bb-ccpj``, ``bb-cdb`` and ``nubank-credito``.

Folder layout
============================================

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
============================================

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

When statements arrive without categories, :mod:`babilonia.tools.categorize`
fills the ``Categoria`` column of the ``_T1`` files from a keyword
dictionary kept in the account folder, then reports the year's flows
broken down by category. Labels set by hand are kept, so the dictionary
only needs to cover recurring merchants. Use ``--dry-run`` to preview
the result without writing anything.

.. code-block:: console

    python -m babilonia.tools.categorize --folder ./bb/cc --type bb-cc --year 2025

Finally, :mod:`babilonia.tools.report` reads the daily tables written by
``cashflow`` together with a table of opening balances and prints a
formatted yearly report to the terminal.

.. code-block:: console

    python -m babilonia.tools.report --folder ./bb/cc --type bb-cc --year 2025

Optional files in the account folder adjust how the tools behave: a
``cashflow.json`` or ``categorize.json`` sets the plot style and report
language, and a ``levels.json`` makes ``cashflow`` also track the
account balance against target or alert levels, as described in
:ref:`Balance levels <levels>`. Each tool's API page describes its
inputs, outputs and options in full.
