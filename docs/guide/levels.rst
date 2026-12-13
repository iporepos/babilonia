.. _levels:

Balance levels
#######################################################################

Cash flow tables tell you what came in and went out, but often the
question is whether an account holds enough: an emergency reserve that
should stay above a target, an investment that must never fall below
a floor, a portfolio that should not shrink from its peak. Balance
levels answer that. You describe the lines that matter in a small
levels file, and the account's month-end balance is checked
against them, giving each month a status and a plot that shows when
the balance was in trouble.

The feature is off unless the account folder holds a levels file.
Without it, :mod:`babilonia.tools.cashflow` runs exactly as described
in :ref:`Command-line tools <tools>`.


The levels file
***********************************************************************

The levels file sits in the account folder, next to the ``cashflow``
config. The two files have different jobs: the ``cashflow`` config only
changes how plots look, while the levels file defines what the balance
means. It can be written as ``levels.toml`` or ``levels.json``. TOML is
the better choice, since it takes comments to record why each level is
set where it is, and it is read first when both files exist. Either way
it holds a list of levels and an optional plot title:

.. list-table::
   :widths: auto
   :header-rows: 1

   * - Key
     - Type
     - Required
     - Meaning
   * - ``title``
     - string
     - no
     - Plot title. A ``title`` passed to
       :meth:`~babilonia.accounting.CashFlow.plot_balance` overrides it.
   * - ``levels``
     - list of objects
     - yes
     - The levels, in any order and any number. A file without this key
       raises ``ValueError``.

Each level is a table in TOML, or an object in JSON, with these keys:

.. list-table::
   :widths: auto
   :header-rows: 1

   * - Key
     - Type
     - Required
     - Default
     - Meaning
   * - ``name``
     - string
     - yes
     - --
     - Unique name, used as the suffix of the panel column
       ``Level_<name>``.
   * - ``kind``
     - string
     - yes
     - --
     - What crossing it means: ``"reference"``, ``"warning"`` or
       ``"critical"``.
   * - ``value``
     - number
     - yes, unless ``follow`` is set
     - --
     - The level in currency units, e.g. ``30000``.
   * - ``growth_yearly``
     - number
     - no
     - ``0``
     - Compound yearly growth applied to ``value`` from the first month
       with data, as a fraction. ``0.045`` raises the level 4.5% a year,
       which keeps it indexed to inflation.
   * - ``follow``
     - string
     - no
     - --
     - ``"peak"``: the level ignores ``value`` and tracks the balance's
       own running peak, so it only ever moves up. ``"contributions"``:
       the level is a benchmark built from the account's own deposits
       and withdrawals, see :ref:`levels-benchmark`.
   * - ``fraction``
     - number
     - no
     - ``1.0``
     - Only with ``"peak"``. Multiplies the peak, so ``0.95`` tolerates
       a 5% drawdown.
   * - ``color``
     - string
     - no
     - by ``kind``
     - Line color, any matplotlib color such as ``"tab:green"`` or
       ``"#2E8B57"``. Without it, ``reference`` is gray, ``warning`` amber
       and ``critical`` red.
   * - ``categories``
     - list of strings
     - with ``"contributions"``
     - --
     - The ``Categoria`` values that count as deposits and withdrawals,
       matched without regard to case.
   * - ``rates``
     - list of tables
     - no
     - --
     - Only with ``"contributions"``. Yearly rates, each with the date
       it takes effect (``from``) and its value as a fraction
       (``rate``). Without it, ``growth_yearly`` gives one fixed rate.

The ``kind`` decides what happens when the balance falls below a level.
A ``reference`` level is informative only, typically a target, and is
drawn as a dashed gray line. Falling below a ``warning`` or
``critical`` level gives the month that status and marks it with an
amber or red band across the plot. When several levels are crossed in
the same month, the worst kind wins, and a month that crosses none is
``ok``.

Examples
============================================

A reserve that aims at 30K, warns below 27K and treats anything under
15K as critical:

.. tab-set::
   :sync-group: format

   .. tab-item:: TOML
      :sync: toml

      .. code-block:: toml

            title = "Reserve"

            [[levels]]
            name = "target"
            value = 30000
            kind = "reference"

            [[levels]]
            name = "alert"
            value = 27000
            kind = "warning"

            [[levels]]
            name = "minimum"
            value = 15000       # three months of fixed costs
            kind = "critical"

   .. tab-item:: JSON
      :sync: json

      .. code-block:: json

            {
                "title": "Reserve",
                "levels": [
                    {"name": "target", "value": 30000, "kind": "reference"},
                    {"name": "alert", "value": 27000, "kind": "warning"},
                    {"name": "minimum", "value": 15000, "kind": "critical"}
                ]
            }

A single floor of 10K that grows 4.5% a year:

.. tab-set::
   :sync-group: format

   .. tab-item:: TOML
      :sync: toml

      .. code-block:: toml

            [[levels]]
            name = "floor"
            value = 10000
            kind = "critical"
            growth_yearly = 0.045   # about the yearly inflation target

   .. tab-item:: JSON
      :sync: json

      .. code-block:: json

            {
                "levels": [
                    {
                        "name": "floor",
                        "value": 10000,
                        "kind": "critical",
                        "growth_yearly": 0.045
                    }
                ]
            }

A portfolio that must never shrink. There is no fixed value: any month
below a previous high is critical, and setting ``fraction`` to ``0.95``
would tolerate a 5% drawdown instead:

.. tab-set::
   :sync-group: format

   .. tab-item:: TOML
      :sync: toml

      .. code-block:: toml

            title = "Long-term portfolio"

            [[levels]]
            name = "peak"
            follow = "peak"
            kind = "critical"
            # fraction = 0.95   # tolerate a 5% drawdown

   .. tab-item:: JSON
      :sync: json

      .. code-block:: json

            {
                "title": "Long-term portfolio",
                "levels": [
                    {"name": "peak", "follow": "peak", "kind": "critical"}
                ]
            }


.. _levels-benchmark:

Benchmark against a rate
============================================

For an investment the useful question is often not how much it holds
but how it did against a reference rate, such as the Selic or the CDI.
A level with ``follow`` set to ``"contributions"`` answers that. It
starts from the account's opening balance, adds every movement whose
``Categoria`` is listed in ``categories`` on its own date, and
compounds the result daily at the yearly rate in force. The line shows
what the same deposits and withdrawals would be worth had they earned
that rate, so interest and other movements left out of ``categories``
are exactly what the account is measured on.

Rates can follow a schedule. Each entry of ``rates`` takes effect on
its ``from`` date and holds until the next one, and the first entry
also covers any earlier day, which is enough to replay a year of rate
decisions. Compounding runs over calendar days, so a full year at a
rate grows by exactly that rate, while the path within the year can
differ slightly from an instrument that accrues on business days only.
After the last month of data the line keeps compounding to December.

The Selic target through 2026, with each decision taking effect the
day after the meeting:

.. tab-set::
   :sync-group: format

   .. tab-item:: TOML
      :sync: toml

      .. code-block:: toml

            [[levels]]
            name = "selic"
            follow = "contributions"
            categories = ["aplicacao", "resgate"]
            kind = "reference"
            rates = [
                { from = 2026-01-01, rate = 0.1500 },
                { from = 2026-03-19, rate = 0.1475 },  # Copom decision 18 Mar
                { from = 2026-04-30, rate = 0.1450 },  # Copom decision 29 Apr
                { from = 2026-06-18, rate = 0.1425 },  # Copom decision 17 Jun
                { from = 2026-08-06, rate = 0.1400 },  # Copom decision 5 Aug
                { from = 2026-09-17, rate = 0.1375 },  # Copom decision 16 Sep
            ]

   .. tab-item:: JSON
      :sync: json

      .. code-block:: json

            {
                "levels": [
                    {
                        "name": "selic",
                        "follow": "contributions",
                        "categories": ["aplicacao", "resgate"],
                        "kind": "reference",
                        "rates": [
                            {"from": "2026-01-01", "rate": 0.1500},
                            {"from": "2026-03-19", "rate": 0.1475},
                            {"from": "2026-04-30", "rate": 0.1450},
                            {"from": "2026-06-18", "rate": 0.1425},
                            {"from": "2026-08-06", "rate": 0.1400},
                            {"from": "2026-09-17", "rate": 0.1375}
                        ]
                    }
                ]
            }

As a ``reference`` the benchmark only draws a line, plus a small
section in the lower right of the plot with the benchmark, the balance
and the gain or loss between them on the latest month. As a
``warning`` or ``critical`` level it also flags every month in which the
balance trails the benchmark.


Observed balances
***********************************************************************

A balance needs more than movements. Statements often miss what the
bank does on its own, such as interest, fees or tax withheld on an
investment, so adding up the flows alone drifts away from the real
balance. To anchor the series, the tool reads observed balances from
one ``SALDOS`` file per year, kept in the year subfolder next to the
statements:

::

    bb/
    └── cdb/
        ├── levels.toml                 # turns the feature on
        ├── 2025/
        │   ├── EXTRATO_BB_CDB_2025-12_T1.csv
        │   └── SALDOS_BB_CDB_2025.csv
        └── 2026/
            ├── EXTRATO_BB_CDB_2026-01_T1.csv
            └── SALDOS_BB_CDB_2026.csv

A ``SALDOS`` file has the same columns as a T1 statement, but each row
is a balance rather than a movement: ``Valor`` is the balance at the
end of ``Data``. One row per month is typical, though any number works
and months can be missing:

.. code-block:: text

    Data;Categoria;Valor;Descricao
    2026-01-31;Saldo;48210.55;saldo do extrato
    2026-02-28;Saldo;47390.10;saldo do extrato
    2026-03-31;Saldo;48020.87;saldo do extrato

Observed balances anchor the series and the T1 flows fill in the months
between them. With a levels file but no ``SALDOS`` files, the
balance is built from the flows alone, starting at zero, and the tool
says so in the terminal. The reverse also works: with ``SALDOS`` files
and no statements at all, each month shows the latest observed balance
and the flows panel stays empty.

These per-year files are not the ``SALDOS_{BANK}_{ACCOUNT}.csv`` read
by :mod:`babilonia.tools.report`, which sits at the account root and
holds one opening balance per year.


What to transcribe
***********************************************************************

Some accounts have no export that a parser can read. Take a CDB whose
monthly statements are only available as screenshots, each one listing
every movement of the month, interest included, between the opening and
the closing balance. The library does not read images, so each
statement has to be transcribed, by hand or with an OCR tool, into the
files the tool reads. There is no raw ``_T0`` file in this case: the
``_T1`` statements and the ``SALDOS`` files are written directly, the
:mod:`~babilonia.tools.parse` step is skipped, and
:mod:`~babilonia.tools.cashflow` runs with ``--type bb-cdb`` as usual.

A month's movements go into its own T1 file, with dates as
``YYYY-MM-DD``, a dot as decimal separator, and the sign seen from the
CDB: deposits and interest are positive, withdrawals and tax withheld
are negative. ``Categoria`` can be filled in at the same time, and
:mod:`~babilonia.tools.categorize` will keep those labels. An August
with a withdrawal, saved as ``2025/EXTRATO_BB_CDB_2025-08_T1.csv``:

.. code-block:: text

    Data;Valor;Categoria;Descricao
    2025-08-20;-15000.00;resgate;RESGATE CDB DI
    2025-08-20;-310.42;imposto;IR RETIDO NO RESGATE
    2025-08-31;459.79;rendimento;RENDIMENTO BRUTO

The closing balance of the same statement becomes one row of
``2025/SALDOS_BB_CDB_2025.csv``. A reading includes every movement
dated on or before it, so interest credited on the last day is not
counted twice:

.. code-block:: text

    Data;Categoria;Valor;Descricao
    2025-08-31;saldo;48858.37;saldo atual

Both files are not strictly needed. Each combination below works, and
they differ in what is lost:

.. list-table::
   :widths: auto
   :header-rows: 1

   * - Transcribed
     - Result
     - Caveat
   * - Only ``SALDOS``, one row per month
     - Balance plot and levels. Each month shows its reading.
     - No flows panel, no cash flow tables, no way to tell interest
       from deposits.
   * - Only T1, interest and tax included
     - Everything, with the balance summed from the flows.
     - The balance starts at zero, which is right only if the first
       deposit is in the data. A typo shifts every later month.
   * - T1, plus a few ``SALDOS`` readings
     - Everything. Readings reset the balance and the flows fill the
       months between them; one reading is enough to anchor the series.
     - A typo only affects the months up to the next reading.
   * - Both, every month
     - Everything, anchored every month.
     - Only the extra transcription.

For a CDB, complete T1 files with a reading at least once a year are a
good balance. The T1 files stay short, since a typical month holds one
interest line and the occasional deposit, withdrawal or tax line, and
the closing balance is already read from each screenshot anyway. The
tool does not flag a mismatch between flows and readings: a wrong value
between two readings only shows as a balance change that no longer
matches the month's flows. The statement itself is the best check,
since the opening balance plus the month's movements must equal the
closing balance before the month is saved.

A withdrawal lowers the balance like any other outflow, so a level that
follows the peak will count it as a drawdown. Levels for an account
with planned withdrawals should be set with that in mind.


Outputs
***********************************************************************

The run writes three extra files to the account folder:

::

    bb/
    └── cdb/
        ├── CAIXA_BB_CDB_SALDO.csv      # monthly balance, levels, status
        ├── CAIXA_BB_CDB_SALDO.jpg      # balance vs levels + flows, all years
        └── CAIXA_BB_CDB_SALDO_2026.jpg # the same, zoomed on one year

The plot draws the month-end balance as a black step line over the
dashed levels, each labeled with its value, and shades every month in
warning or critical status across both panels, so a bad period lines up
with the flows that caused it. The badge above the frame sums up the
latest month, and each benchmark level adds a section with its gain or
loss.

.. figure:: ../figs/balance_levels.jpg
   :width: 100%
   :alt: Balance step line against three dashed levels, with warning months shaded and monthly flows below

   A synthetic checking account with a 35K target, a 20K alert and a 12K
   minimum. The balance starts under the alert, climbs past the target,
   and drops back into warning after a large expense in June 2025.

The full plot always covers the whole history, since a balance is
cumulative, and is padded to whole calendar years: months ahead of the
data are left blank while the levels stay drawn to December. On a long
series the latest months get squeezed at the right edge, so a second
plot zooms on one year, the latest with a balance or the one given with
``--year``. The zoom is a slice of the full series, so levels that
depend on history, such as a peak or inflation growth, keep the same
values in both plots.

The same machinery is available from Python through
:meth:`~babilonia.accounting.CashFlow.load_levels`,
:meth:`~babilonia.accounting.CashFlow.get_balance_panel` and
:meth:`~babilonia.accounting.CashFlow.plot_balance`.
