"""Textual TUI: the interactive installer wizard (spec §13.6, ADR-0042).

A terminal wizard, never a web app exposed on the exercise network. The TUI calls the same
application service as the CLI; it does not invoke infrastructure directly. It needs the ``tui``
extra, so only :mod:`adlab.tui.wizard` and what it imports know Textual.
"""
