<p align="center">
  <img src="assets/client-radar.svg" alt="ClientRadar radar mark" width="112" height="112">
</p>

<h1 align="center">ClientRadar</h1>

<p align="center">Evidence-first business discovery and lead research.<br>Bring discovery, verification, review, and research collaboration into one workflow.</p>

<p align="center">
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-1b8f79"></a>
  <img alt="Python 3.12" src="https://img.shields.io/badge/python-3.12-3776AB">
  <img alt="Development: release candidate" src="https://img.shields.io/badge/status-release_candidate-orange">
</p>

## Why ClientRadar?

Finding the right business opportunity is more than collecting names. It requires traceable evidence, deliberate identity matching, service and website review, and an understanding of what has already been researched. ClientRadar is an open-source workbench built to make that process reproducible, with local processing as the default and optional collaboration between research agents.

**Our goal:** build a useful, affordable and transparent research system for businesses, developers, sales teams, researchers, and agent builders — not a black-box lead generator.

### What is implemented

- **Discovery planning:** generate bounded multilingual search queries for businesses, buyer projects, employment and tenders. Query planning is not live search.
- **Evidence and review:** organize public business records, observations, source links and review states; distinguish candidate, pending, hold and excluded records.
- **Local campaigns:** an Arabic and English browser-based workspace on the local machine, backed by SQLite.
- **Deterministic local verifier:** index authorized JSON archives and licensed OSM GeoJSON data, search by business name/city/link, suggest possible duplicates and review the evidence without using an AI model. Suggestions do not automatically merge businesses or qualify leads.
- **Review workbench:** inspect authorized HTML snapshots, evaluate buyer evidence, preview local draft messages and CRM records. Nothing is sent or synchronized automatically.
- **Local MCP:** expose bounded read-oriented research tools via stdio.
- **Shared queue (experimental staging):** a single-host SQLite-backed queue with scoped agent identities, bounded task claims, lease fencing, idempotent operations, evidence paging, REST and MCP Streamable HTTP. Agents supply their own research evidence.

There are no bundled customer databases, API credentials, or scraped platform datasets. A missing website field, failed request, inaccessible profile, or undated directory record does **not** prove that a business has no website. Accuracy and coverage depend on the evidence; no minimum accuracy guarantee is made.

### Try the offline verifier with synthetic data

This short demo uses two invented agency records. Import, search and review run locally; an archived exclusion stays excluded. No AI key, login, network access or customer data is required.

```sh
python -m examples.synthetic_demo
```

![Actual local verifier output using purely synthetic data](assets/demo-output.svg)

*CLI transcript rendered from an executed synthetic demonstration; not a browser screenshot or a performance benchmark.*

## Quick start

Use Python 3.12. From the repository root:

```sh
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1

python -m clientradar --help
python -m clientradar sources
python -m clientradar plan business --countries IQ --city Baghdad --sector marketing --languages ar en --limit 12
```

The core local commands can be used without an AI API or paid search key.

### Run the local research desk

```sh
python -m clientradar.server3 --port 8770 --data-dir ./local-data --no-browser
```

Open `http://127.0.0.1:8770/` on your machine. Use the Arabic / English language switch in the sidebar. Arabic uses right-to-left layout; English uses left-to-right layout. First-visit language follows the browser (Arabic for Arabic locales, English otherwise); explicit preferences are saved. Application-owned verification guidance is bilingual, while original evidence, user notes and unknown provider responses remain in their source language. Keep the data directory private and separate from the source tree and any production or older database.

### Use the local verifier

```sh
python -m clientradar local-verifier status --data-dir ./local-data
python -m clientradar local-verifier search --data-dir ./local-data --dataset archive --query "Baghdad marketing"
```

To import an authorized archive, place a compatible JSON file in the sibling `imports/` directory first:

```sh
python -m clientradar local-verifier import --data-dir ./local-data --filename approved-archive.json --authorized
```

The `--authorized` flag is an explicit attestation, not a way to bypass permissions. For licensed OSM imports, use the `local-verifier import-osm` command, and provide `--licensed` and the dataset release identifier. Keep datasets separate and preserve attribution. OpenStreetMap data is © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL 1.0. The code repository license does not replace data licenses.

Windows users can also launch the desk using `Start-ClientRadar.cmd`.

### Agent integration (experimental)

Optional MCP and cloud staging commands require additional dependencies. Review and lock the full dependency graph before deploying any service.

```sh
python -m pip install -r requirements-cloud.txt
python -m clientradar.mcp_local
python -m clientradar cloud-service --help
```

Local MCP uses stdio. The shared queue implements MCP Streamable HTTP at `/mcp` and REST endpoints for enqueue, claim, completion, status, and paged evidence. It is a **private, loopback-only staging candidate**, not a public hosting service or a verified integration with any specific AI platform.

Run it only with an isolated owner-controlled data directory and a token file containing scoped, expiring SHA-256 digests. Read [CLOUD-MCP-STAGING.md](CLOUD-MCP-STAGING.md) before trying it. Do not bind the service publicly, disable Host/Origin checks, commit tokens, or share a single bearer secret across agents.

## Optional interoperability

- [LinkedIn and X buyer-post review](LINKEDIN-X-BUYER-IMPORT.md) ([العربية](LINKEDIN-X-BUYER-IMPORT.ar.md)): native offline preview of individually authorized original project requests, with manual campaign import. No account login, live searching, automatic import or outreach. The upstream LinkedIn skills and MCP server are reference-only and not installed.

- [Obscura](OBSCURA.md): import a bounded, explicitly authorized HTML/text snapshot for offline structural review. An [experimental Linux static renderer](OBSCURA-LINUX.md) runs a separately installed and pinned non-stealth Obscura binary without network access. Live website navigation remains disabled; a failed or blocked capture stays unknown.
- [Future AGI](FUTURE-AGI-INTEGRATION.md) ([العربية](FUTURE-AGI-INTEGRATION.ar.md)): export aggregate-only evaluation metrics in JSONL for optional human-reviewed manual import. No telemetry, external API calls, traces or case-level customer data.

- [Crawl4AI](CRAWL4AI-OFFLINE.md): optional, **disabled** local HTML review candidate. It has mock tests and a static wheel audit only; actual Crawl4AI import, dependency lock, Linux sandbox and Windows support remain unverified. No live crawl, social automation, or package is bundled.

The core and offline interoperability previews run with the Python standard library; optional upstream projects are neither vendored nor required. See [third-party notices](THIRD-PARTY-NOTICES.md).

## Design

```text
Authorized sources / manual research
                 │
                 ▼
        Query planning & evidence
                 │
                 ▼
     Local campaigns + verifier
        SQLite, review, dedupe
                 │
        ┌────────┴────────┐
        ▼                 ▼
   Review desk      Local MCP tools

Optional shared staging queue
   REST / MCP ⇄ scoped research agents
```

The queue is single-workspace and single-host. Agent work is submitted as evidence; the server does not independently verify factual truth or fetch source URLs. No automatic outreach, search-engine scraping, credential reuse, or blanket cross-origin access is enabled by design.

## Development

ClientRadar is under active development. The repository is a release candidate and not a production-hosted service. Some source adapters and third-party integrations are planned or intentionally disabled until their authorization, terms, quality, and security are validated.

Potential community roadmap:

- improve evidence quality measurement and multilingual matching;
- broaden authorized source adapters and better document data provenance;
- strengthen resilient, auditable queue processing and private remote deployment;
- expand the optional offline Obscura and Future AGI interfaces only after live renderer sandbox, authorization and telemetry boundaries are independently validated;
- improve documentation, accessibility, internationalization, and review workflows.

Want to help? Explore our [beginner-friendly contributor roadmap](CONTRIBUTOR-ROADMAP.md), read [CONTRIBUTING.md](CONTRIBUTING.md), open an issue describing a concrete use case, or send a focused pull request. For security concerns, see [SECURITY.md](SECURITY.md).

## Testing

Run tests in an isolated worktree using synthetic fixtures and temporary databases:

```sh
TZ=UTC python -m unittest discover -s tests -p 'test_*.py'
node tests/test_i18n_owned.js
```

On Windows PowerShell, use `$env:TZ = 'UTC'` where supported. Historical upgrade tests require older release trees that are intentionally not included; they skip when these trees are absent. Investigate other failures instead of suppressing them. The suite is evidence about code behavior, not a measurement of real-world customer qualification accuracy.

## Responsible use

Use only public, authorized business information and sources whose terms permit your use. Do not bypass authentication or anti-abuse controls, collect unnecessary personal information, infer sensitive attributes, or send unsolicited messages through the system. Human review and relevant permissions remain essential before any outreach.

## License

The source code is distributed under the [MIT License](LICENSE). Third-party libraries and separately acquired datasets retain their own licenses and usage terms.
