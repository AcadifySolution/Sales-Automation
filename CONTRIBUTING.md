# Contributing

This project includes integrations that can send messages, publish content and modify CRM records. Use synthetic fixtures and stubbed network/SMTP clients when developing and reviewing; do not test against real recipients or provider accounts without the appropriate authorization.

## Setup and checks

Use Python 3.11 or newer and work from the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m compileall -q app.py run.py engine
python run.py --dry-run
```

The preview reads synthetic `data/leads.csv`, makes no external requests and does not modify files. Use `python run.py --dry-run --leads data/leads.local.csv` to inspect another local CSV; that override applies to preview only. Never commit real lead data, `.env`, output, provider responses or secrets. Current and historical handling of the former tracked lead file is described in the [system guide](NEXUS_SYSTEM_GUIDE.md#preview-first).

## Making a change

1. Start a focused branch from the current default branch and preserve unrelated work.
2. Describe the behavior, authorization boundary and side effects. Make live operations explicit and keep preview paths side-effect free.
3. Add meaningful regression tests for the change, including failure paths and absence of external calls where applicable. Stub provider, email and social APIs.
4. Update the README, system guide and example configuration when commands, data paths or integrations change.
5. Open a focused pull request with the exact checks run, skipped checks, migration impact and whether any live provider was exercised. Do not describe mock tests as live integration proof.

Generated outreach and marketing content must not invent customer details, relationships, outcomes, metrics or testimonials. Report security concerns privately using [SECURITY.md](SECURITY.md); do not publish sensitive lead records or credential-bearing logs in issues.
