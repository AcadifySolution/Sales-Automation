# NEXUS system guide

This guide describes the toolkit's intended local workflow and its externally visible operations. Use synthetic data for experiments. The project is a prototype and does not establish compliance or safe delivery for real campaigns.

## Data flow

1. The lead discovery module can request external sources and write `data/leads.csv`.
2. The outreach pipeline reads leads, may send lead context to a model provider, can update HubSpot and can send SMTP email; it writes a local report.
3. The social module can generate a calendar or profile draft through a model provider and can publish content through configured social APIs.
4. The follow-up module reads a local report or tracker and can send further email. The dashboard displays local data, logs and workflow status.

All integrations depend on valid credentials, provider permissions, API compatibility and network access. These steps do not guarantee delivery, data accuracy or provider availability. External requests can incur provider costs.

## Preview first

```bash
python run.py --dry-run
python run.py --dry-run --leads data/leads.local.csv
```

The first command reads the checked-in synthetic `data/leads.csv`; the second reads your chosen local CSV. Preview does not contact model, discovery, CRM, SMTP or social services and does not write or advance local reports, calendars or trackers. It is a local inspection of input data, not a provider connection check or a realistic model-generated message.

`--leads` is a preview-only input; live engines use their configured default files. Keep your own lead list in an access-controlled file and do not commit it. **The checked-in `data/leads.csv` is tracked even if a broad Git ignore rule exists.** Do not replace it with real prospect data. Generated `data/*.csv` files other than the synthetic sample and `logs/` are excluded from new commits, but Git ignore rules do not protect already tracked files.

The current sample contains only synthetic reserved `.invalid` addresses. Earlier public Git history still contains previous real-looking lead records: replacing the file on the latest branch does not remove historical copies. Coordinate any historical cleanup through the repository owner and appropriate GitHub procedures.

## Live mode and migration

The runner requires `--live` for live operations. Direct engine scripts can initiate external actions independently; do not treat the runner flag as an authorization boundary for them. Before enabling any live operation, verify recipient authorization and suppression, applicable provider and legal requirements, intended content, credentials, rate and spend limits, access controls, a recovery procedure, and an explicit human review appropriate to the risk. The current prototype has no comprehensive approval or unsubscribe/suppression workflow and does not guarantee deduplication or idempotency. Do not use it for real outreach until the missing controls are implemented and independently assessed.

```bash
# Only use after reviewing the input, recipients and configuration.
python run.py --live --scrape-only
python run.py --live --pipeline-only
python run.py --live --followup-only
python run.py --live --social-only
```

A full `python run.py --live` can execute multiple external stages. Individual stages can produce side effects even if a later stage fails. The scraper may replace its output file; back up authorized local data before running it. Inspect the runner's help for other live modes and provider prerequisites.

**Migration:** Previous versions treated `--dry-run` as a social-only option despite broader help text, and bare runner commands could start live actions. Upgrade to this version before depending on the offline preview, and update scripts and schedules to make any intended live execution explicit with `--live`. Review each existing automation and local data path; the change does not retrofit campaign approval, suppression or exactly-once behavior.

## Configuration and generated files

Copy `.env.example` to `.env` only when configuring integrations. Set only the credentials and options needed for the selected action. Secrets and prospect data should remain outside version control and be limited to authorized users. The included sample is not a real campaign.

Local reports, calendars, follow-up trackers, content drafts and logs may contain personal information or generated claims. Restrict their access, review their content and determine retention/deletion policies for your use case. Never rely on model output as proof of a customer result, client relationship, certification or other factual claim.

## Dashboard scope

The dashboard is a local development interface. Do not expose it to the internet or a shared network, or use it as a multi-user application without a separate security and access-control review. A local browser session and masked display values are not a substitute for authentication, authorization, CSRF protection or secret management.

For installation and the first offline run, see [README.md](README.md); for tests and contribution instructions, see [CONTRIBUTING.md](CONTRIBUTING.md).
