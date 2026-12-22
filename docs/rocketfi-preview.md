# RocketFI preview

This branch adds a preview of RocketFI at `/fi` on the existing Rocket Logic marketing site.

## Scope

- Product introduction and interactive synthetic-data demonstration
- Existing validated verification engine reused unchanged
- Engine outputs precomputed for the 36 bundled synthetic scenarios
- No production deploy, domain change, or hosting migration

## Isolation

The demonstration accepts only a bundled scenario identifier. It has no banking access, no financial-record uploads, no payment execution, and no connection to Rocket Core or live financial systems.

## Regenerating demonstration outputs

```bash
python3 -m pip install 'pydantic>=2.10,<2.15'
python3 scripts/generate-fi-demo.py
python3 scripts/validate-fi-demo.py
```

The engine and its results must not be altered. Presentation copy in the original demonstration is preserved in the precomputed payloads. Downloaded `verification_run_summary.json` files store `scenario_dir` as `fixtures/scenarios/<id>`.
