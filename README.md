# NEXUS Sales Automation

A Python toolkit for experimenting with lead discovery, outreach, follow-up and social content workflows, with a local Flask dashboard. Start with the offline preview to inspect a synthetic CSV without provider accounts or sending messages.

The project is a **prototype**. Live workflows can send email, modify HubSpot contacts and publish posts. They do not yet provide a complete approval workflow, suppression or unsubscribe handling, reliable duplicate prevention, or durable idempotency. Review and implement those controls for your use case before using real prospects or credentials.

## Try the offline preview

Use Python 3.11 or newer. From the project root:

```bash
git clone https://github.com/AcadifySolution/Sales-Automation.git
cd Sales-Automation
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python run.py --dry-run
```

The preview reads the included [`data/leads.csv`](data/leads.csv), a small **synthetic** dataset with reserved `.invalid` addresses. It prints a local summary without making network calls, sending email, changing a CRM, publishing or modifying files. It does not validate credentials or prove that a provider integration works.

To preview your own authorized CSV, keep it outside Git and pass it explicitly:

```bash
python run.py --dry-run --leads data/leads.local.csv
```

`--leads` is a preview input; live engines use their configured default files. Do not add actual prospect data to tracked `data/leads.csv`. The current sample replaced prior real-looking records, but **previous public Git history still contains the old file**. Replacing the current file does not erase that history.

## Use the local dashboard

```bash
python app.py
```

Open <http://127.0.0.1:5000> on the same machine. The dashboard is intended for local development, not a public-facing or multi-user deployment. Treat anyone with local access as potentially able to see prospect data and run actions. Review the dashboard's safeguards and your environment before entering credentials. Generated CSVs and logs can contain personal or business information; restrict access and apply your retention policy.

## Workflow and live actions

| Component | Entry point | What it can do in live mode |
| --- | --- | --- |
| Lead discovery | `engine/lead_scraper.py` | Request public-source and enrichment APIs; write the local leads file. |
| Outreach | `engine/pipeline.py` | Use model-generated content, update HubSpot and send SMTP email. |
| Follow-up | `engine/followup_engine.py` | Read delivery records and send follow-up email. |
| Social | `engine/social_manager.py` | Generate content through a model provider or publish to connected social accounts. |
| Dashboard | `app.py` | Display local state and start supported actions. |

See the [system guide](NEXUS_SYSTEM_GUIDE.md) for commands, files and migration details. Use runner `--live` only for an explicitly intended live action, with reviewed data, recipients, credentials and provider permissions. Direct engine scripts may initiate actions independently, so the runner flag is not a security boundary. The flag acknowledges side effects; it does not establish that the workflow is safe or compliant. Preview the data and content, validate applicable consent and unsubscribe requirements, and verify outcomes through the relevant providers.

Model output is untrusted and may contain invented facts. Review all content against verified evidence before any external use. Do not include sensitive data in model requests without an approved basis and an understanding of provider handling and retention.

## Configuration and development

Copy [`.env.example`](.env.example) to `.env` only when configuring an integration. `ANTHROPIC_MODEL` selects the model; check current availability and pricing with the provider. Never commit real credentials, lead lists or provider responses. Keep `.env`, local lead files, logs and generated outputs access-controlled. See the [contribution instructions](CONTRIBUTING.md) for the test command and use [the security policy](SECURITY.md) to report security concerns privately.

The [GitHub workflow](.github/workflows/quality.yml) runs the checks defined in this repository. A successful test does not establish live-provider behavior, deliverability, privacy compliance or production readiness. No live integration is needed for the offline preview.

## License

There is no standalone `LICENSE` in this repository. Public availability alone does not grant permission to copy, adapt or redistribute the project; ask the owner about reuse terms.
