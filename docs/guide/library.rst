.. _library:

Python library
#######################################################################

All public classes live in :mod:`babilonia.accounting`. The examples
below cover the most common tasks; the :ref:`API <api>` pages document
every class and option.

Parse a bank statement
***********************************************************************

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
***********************************************************************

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
***********************************************************************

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
