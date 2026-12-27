# ClientRadar 3.4 RC2: shared cloud queue candidate (private staging only)

This is an isolated additive candidate, not a deployed service or a merged release.
One package and one listener expose real MCP SDK Streamable HTTP and REST over the
same transactional SQLite queue. The existing desktop/CLI/native verifier and its
database remain untouched. All agents in this service share one business-research
workspace; this is **not multitenant**. Nothing automatically searches, fetches an
evidence URL, contacts a business, generates outreach, or publishes anything.

## Local operation

Use Python 3.12, installed/tested versions in requirements-cloud.txt (review and
lock the full dependency graph before production). Create a dedicated owner-only
persistent directory outside the native data directory. The CLI only binds
127.0.0.1, disables proxy headers and access logging, and denies unexpected Host
and Origin headers. No browser cross-origin access.

Offline import and export, using the *same existing package entry point*:
```sh
python -m clientradar cloud-service --data-dir /private/clientradar-cloud --import-intake /private/example-intake.json
python -m clientradar cloud-service --data-dir /private/clientradar-cloud --export-archive > /private/cloud-archive.json
python -m clientradar cloud-service --data-dir /private/clientradar-cloud --export-evidence > /private/cloud-evidence.jsonl
```
Import preserves historical raw statuses as archived labels, maps "strong" to
pending plus explicit prior label; imports only broad named entities, records
safe public references separately, and seeds one stable verification job per
nonexcluded archive ID. It is idempotent. No status is a new qualification.
Reject invalid references with ID report; the original archive remains authoritative.
Grouped projection passes RC2 `_archive_rows` and may be explicitly imported by
the owner into the native local verifier, never automatically overwriting proof.
Exact normalized name+city groups are **provisional**, not a globally verified
entity count; independent fuzzy alias and branch review remain necessary.
Evidence versions are append-only for distinct observation/status/source, exact
duplicates are suppressed. Native archive export is a conservative summary;
evidence JSONL preserves all accepted references and versions.

To serve, use an owner-only token configuration (chmod 600; do not commit), with
one independent randomly generated 32-byte URL-safe secret per agent. Store *only*
its SHA-256 hexadecimal digest in a JSON array:
```json
[{"agent":"planner","sha256":"<64-hex-digest>","scopes":["enqueue","status","evidence_page"],"expires":1234567890},
 {"agent":"worker-01","sha256":"<64-hex-digest>","scopes":["claim","complete","status","evidence_page"],"expires":1234567890}]
```
Set future UTC Unix expiry, provision actual secrets outside code/chat through
an approved secret manager. File read on startup; revoke by removing token and
restarting. Placeholder expiry is not valid. Same token principal cannot own
multiple active leases; never share a token among agents.

```sh
python -m clientradar cloud-service --data-dir /private/clientradar-cloud --token-file /private/agent-hashes.json --port 8765
```

| Operation | MCP | REST |
|---|---|---|
| enqueue | radar_enqueue | POST /api/v1/queue/enqueue |
| claim | radar_claim | POST /api/v1/queue/claim |
| complete | radar_complete | POST /api/v1/queue/complete |
| status | radar_status | GET /api/v1/queue/status |
| read | radar_evidence_page | POST /api/v1/queue/evidence_page |

MCP endpoint: http://127.0.0.1:8765/mcp; stateless, JSON responses; GET and
DELETE return 405. All methods require Authorization: Bearer <secret>. MCP SDK
handles initialize/tools/list/tools/call and protocol framing. This is SDK 1.29.0
transport negotiated at 2025-11-25, not a comprehensive conformance or platform
certification. Private static bearer staging is **not MCP OAuth compliance**.
REST and MCP methods share exact same operations, no implicit outbound requests.

Enqueue example:
```json
{"request_key":"planner-0001","campaign":"Iraq","kind":"agency_discovery","country":"IQ","city":"Baghdad","query":"advertising agencies"}
```
Claim uses a unique request_key and lease_seconds (30–900); one active lease per
worker, atomic SQLite BEGIN IMMEDIATE across workers, expired lease recycled,
old token fenced. Same claim key never creates another lease. A lost response
cannot replay the secret; it returns a stable receipt and the worker waits for
expiry before requesting a new key. Keep returned lease token out of logs.
Complete uses request_key/task_id/lease_token/evidence array (max 50 records):
```json
{"request_key":"done-0001","task_id":"<id>","lease_token":"<secret>","evidence":[{"name":"Example Agency","city":"Baghdad","source_url":"https://agency.example.org/services","observation":"Public commercial service evidence","status":"pending"}]}
```
Only discovery/pending/hold/excluded evidence labels accepted. No verified
eligibility labels, personal data, contact details, or secrets permitted by
workflow. Use name/city/public business URLs only; server does not verify factual
truth or inspect URL content. URL validation rejects credentials, private/IP
literals, local suffixes, arbitrary queries, unsafe fragments; narrow exceptions
for existing public Google Maps place references and PDF page fragments. No
network fetch or Maps scraping. Evidence page cursor empty string then returned
next_after, limit 1–100; paging is not a consistent snapshot under concurrent
writes. Owner offline export is a read transaction snapshot.

## Before private Remote HTTPS or public access

No provider access or platform credentials tested. Deploy only after independent
security review and explicit owner approval. HTTPS reverse proxy or private
network gateway with exact external host/origin allowlists and redirects disabled,
TLS cert renewal, rate limits and request/connection timeouts; no blanket CORS.
Never simply disable DNS rebinding protection or forward untrusted proxy headers.
Implement production authorization as a separate audited revision: MCP OAuth
protected-resource metadata/discovery, authorized issuer, resource/audience and
expiry validation, short-lived scoped tokens, revocation/rotation, issuer trust,
separate per-agent identities; test supported authorization flows for each target
provider and reject wrong audience. Read-only/status scopes are distinct from
enqueue/claim/complete. No shared raw keys or live secrets in GitHub. Rate/storage
quotas, audit events with secrets redacted, alerts, consent and retention policy
for public business evidence. This candidate has 64 KiB body bounds but no
production rate quotas, automatic token rotation, long-term lease renewal,
tenant segregation, or downtime SLA.

Grok Bot official MCP docs describe private Remote HTTPS servers with bearer or
custom header settings: https://docs.grok.com/grok-bot/mcp. Future configuration
concept (not live): server URL https://radar.YOUR-DOMAIN/mcp, authentication
private bearer, per-agent secret from secret manager, allowed tools
radar_claim/radar_complete/radar_status/radar_evidence_page. Verify provider
interface and test authorization in private staging after HTTPS/OAuth gate;
current localhost endpoint is **not** accessible to Grok Bot/ChatGPT. ChatGPT
remote connector support depends on plan and provider-specific auth; consult
official MCP docs https://modelcontextprotocol.io/specification/2025-11-25/basic/transports
and https://modelcontextprotocol.io/specification/2025-11-25/basic/authorization.
Do not claim Arena/Grok/ChatGPT compatibility until actual client tests.

## Storage and PostgreSQL migration

SQLite WAL is single-server local-disk staging, BEGIN IMMEDIATE serializes writes.
No NFS/shared network mount, no horizontally replicated SQLite or multi-node
queue. Use persistent disk, filesystem permissions and encrypted backups;
capture consistent backups using SQLite backup API, not copying live WAL files
individually; test restore/rollback. Production migration: PostgreSQL tables
with same unique idempotency and evidence/entity indexes, claim transaction with
FOR UPDATE SKIP LOCKED, DB-time lease expiry, unique partial active owner index
or row-locked principal record, unique task/idempotency constraints and
ON CONFLICT handling; transactional completion checks owner and lease fence,
retains historical evidence. Run parity, concurrent workers, failure injection,
backups/restores and load tests before cutover. DB migrations and OAuth/TLS
configuration aren't implemented here.

## Verification

8 added tests for SDK protocol, REST parity, auth/expiry/scopes, Host/Origin,
body bounds, URL safety, idempotence, fencing/expiry, one active lease, seven
separate processes and persistence, cross-agent evidence dedupe/grouping,
offline import and native export. 1144-name snapshot: 1138 records imported,
2626 safe distinct evidence references, 775 verify jobs for nonexcluded rows,
6 explicit rejected IDs; repeat import 0 new evidence/jobs; grouped native
archive parser accepted 1138. Snapshot SHA unchanged. Existing complete suite
baseline 241 tests has 13 failures, 4 errors, 4 skips in current runtime; candidate
249 total same 13 legacy failures, 4 legacy errors, 4 skips and 8 new passes.
No accuracy or eligibility guarantee. No real customer or provider touched.

Independent final rerun: 1186-name cumulative snapshot accepted 1180, skipped 6
unsupported URL query references (preserved in the original archive), 2690
evidence rows and 814 unique nonexcluded verification jobs, no queued prior
exclusions; repeat import inserted zero evidence/jobs. Native index import
accepted 1180. Seven live protocol claims were distinct. Running both full
test suites with TZ=UTC eliminated identical inherited local-calendar/UTC date
fixture failures: baseline 241 tests (237 passed/4 skipped); candidate 249
(245 passed/4 skipped). The new eight tests pass independently; local-date
boundary remains a known native regression issue, not a production claim.
See QA-CLOUD-MCP.ar.md for the launch gate and skipped record IDs.
