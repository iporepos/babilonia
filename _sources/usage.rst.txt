.. _usage:

User Guide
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

Install the latest release from PyPI into a Python 3.11+ environment:

.. code-block:: console

    python -m pip install babilonia

To try unreleased changes, install a branch straight from GitHub instead:

.. code-block:: console

    python -m pip install git+https://github.com/iporepos/babilonia.git@main


Guides
***********************************************************************

:ref:`Python library <library>` shows how to parse a bank statement,
compute a cash flow report and read NFSe invoices from your own code.
:ref:`Command-line tools <tools>` covers the folder layout the tools
expect and the pipeline that turns raw bank exports into reports and
plots. :ref:`Balance levels <levels>` explains how to track an
account's balance against targets and alert thresholds.

.. toctree::
   :maxdepth: 1
   :hidden:

   guide/library
   guide/tools
   guide/levels
