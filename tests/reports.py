"""A student's report on the imaginary lab, shared by the tests of what is done with one."""

import yaml

BODY = "\n# How it went\n\nWhat I saw, what I supposed and what I proved.\n"

VALID_REPORT = {
    "schema_version": 1,
    "run_id": "lab-local-01-0001",
    "answers": [
        {
            "question": "Q1",
            "status": "proven",
            "answer": "The account of the old integration.",
            "evidence": ["E-01"],
        },
        {
            "question": "Q2",
            "status": "proven",
            "answer": "It reads a register it has no business with.",
            "evidence": ["E-01"],
            "documents": ["CR-0123456789AB"],
        },
        {
            "question": "Q3",
            "status": "proven",
            "answer": "Give the job a managed account.",
            "evidence": ["E-01"],
        },
    ],
    "findings": [
        {
            "id": "F-01",
            "title": "An account nobody looks after",
            "host": "dc01",
            "object": "svc-example",
            "severity": "high",
            "impact": "Whoever has it reads the register.",
            "remediation": "Replace it.",
            "evidence": ["E-01"],
        }
    ],
    "evidence": [
        {
            "id": "E-01",
            "at": "2026-12-31T10:20:00Z",
            "host": "app01",
            "identity": "svc-example",
            "description": "The register, opened from my machine.",
        }
    ],
}


def write_report(path, document, body=BODY):
    """Write a report as a student hands it in."""
    path.write_text(f"---\n{yaml.safe_dump(document)}---\n{body}", encoding="utf-8")
    return path
