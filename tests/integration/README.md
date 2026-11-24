# Integration tests

Integration tests exercise the engine against a **segregated runner** with test resources —
never against production hosts (spec §9). They are gated behind markers and are not run in the
default `make test`. Infrastructure integration tests arrive with the provider adapters (M1).

Run (once implemented):

```bash
pytest -m integration
```
