# Integration tests

Integration tests exercise the engine against a **segregated runner** with test resources —
never against production hosts (spec §9). They are gated behind markers and are not run in the
default `make test`. None exists yet: the provider adapters are covered by
unit tests against stand-ins for Terraform, Ansible and the Proxmox API. A full deployment is
tested by hand, on the controller.

Run (once implemented):

```bash
pytest -m integration
```
