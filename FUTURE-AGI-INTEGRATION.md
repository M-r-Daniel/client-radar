# Future AGI: offline evaluation export (optional, disabled networking)

ClientRadar is the system of record and performs deterministic classification. This original module, which requires only Python's standard library and is covered by the ClientRadar MIT license, adds a local aggregate-only report. It does not install Future AGI, use its SDK, enable tracing, contact servers, modify campaigns, read campaign records automatically, run models, copy any upstream code, or enable Enterprise modules.

## Local usage

Prepare a JSON array containing **only** independently assigned gold and observed result labels and optionally elapsed milliseconds. Use synthetic cases or your locally approved status-only evaluations:

```json
[
  {"expected":"qualified","observed":"qualified","latency_ms":12},
  {"expected":"excluded","observed":"hold","latency_ms":15},
  {"expected":"unknown","observed":"discovery"}
]
```

From the ClientRadar source/release folder:

```sh
python -m clientradar.futureagi_export < status-only-cases.json > aggregate.jsonl
```

On PowerShell use a pipeline with UTF-8 input, or run the redirections via cmd.exe. Input maximum 10,000 rows and 1 MiB, one flat JSONL row returned. The input accepts only status and elapsed numeric latency, rejects additional fields, duplicate keys, invalid status and excessive sizes. No case IDs, business names, links, prompts, credentials, contact details, notes, raw records or arbitrary strings are supported. JSONL errors never echo supplied contents. No automatic export to disk: the operator chooses output redirection. Keep files private.

Expected labels: qualified, excluded, unknown. Observed labels: qualified, excluded, unknown, hold, pending, strong, discovery; the last four become unknown/abstention. Unknown gold labels are not considered success/failure and unknown predicted cases are separately counted. Accuracy over known gold includes abstentions as misses; precision over known gold excludes unlabelled predicted positives and reports their count separately; precision/recall with no denominator are null. Quantiles are nearest-rank; latency is optional. The report supports evaluating a labelled cohort, not proving real-world 95% accuracy or coverage. Do not infer accuracy from historical classifications or a synthetic demonstration.

## Optional manual import into Future AGI

After the owner reviews the aggregate file, a separately installed, secured self-hosted Future AGI workspace may upload the JSONL row via Datasets → New dataset → Upload a file. This is a file-format compatibility path based on official documented JSONL upload support, not a tested remote integration or live upload. No API key, endpoint, cloud trace, automatic transmission or network request is implemented. Do not upload real case-level data.

Future AGI's Apache-2.0 core is separate from its Enterprise License directories (ee/); neither is bundled. Self-host deployment telemetry is enabled by default and may send install owner/admin/staff emails/domains. If the owner later chooses to deploy, review its version, network, license and retention; disable deployment telemetry before startup using FUTURE_AGI_TELEMETRY_DISABLED=true or --no-telemetry; configure private TLS/auth and generated credentials. Do not use auto-instrumentation or prompt/trace capture. A live OTLP bridge requires independent design/security review and explicit owner approval; not present here.

References:
- https://github.com/future-agi/future-agi
- https://github.com/future-agi/future-agi/blob/main/LICENSE
- https://github.com/future-agi/future-agi/blob/main/LICENSE-EE
- https://docs.futureagi.com/docs/dataset/guides/create-a-dataset/
- https://github.com/future-agi/future-agi/blob/main/INSTALLATION.md
