.. _about:

About
############################################

``babilonia`` is a Python library for handling accounting and personal
finances in Brazil. It grew out of a practical need: bank statements,
credit card invoices and service invoices (NFSe) arrive in formats that
differ from bank to bank and change over time, and keeping track of
cash flow across several accounts and years quickly turns into manual
spreadsheet work. The library reads those documents as they are
issued, converts them to one common table layout, and builds the
summaries, reports and plots on top of that layout.

Support is driven by real use, so it covers the institutions and
documents its author deals with: Banco do Brasil checking, business,
savings and CDB accounts, Nubank credit card invoices, and NFSe XML
files from the national portal. New formats are added as parsers that
inherit from the same base classes, which keeps everything after the
parsing step unchanged.

Column names in the data follow the Portuguese terms used by the banks
themselves, such as ``Data``, ``Valor``, ``Entradas`` and ``Saidas``.
The cash flow tool can print its tables with English or Portuguese
headers, set in its configuration file.

The project is developed by Iporã Possantti and released under the
GNU General Public License v3.0 or later. Source code, issues and
releases are on `GitHub <https://github.com/iporepos/babilonia>`_, and
the package is published on `PyPI <https://pypi.org/project/babilonia/>`_.
