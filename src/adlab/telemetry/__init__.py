"""Run-scoped records and observability (scope register, asset register, evidence ledger).

Evidence never includes passwords, hashes, tickets, tokens or keys destined for the
student. Control-plane telemetry is kept separate from telemetry handed to the student,
and clocks are synchronized so consecutive runs are not mixed.
"""
