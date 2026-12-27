# Activepieces integration contract (disabled by default)

**Reference only — not an installable Activepieces flow, not a running service.** The sibling JSON is a ClientRadar-owned static blueprint, not Activepieces' native import schema. The upstream release reference is Activepieces v0.95.0. No Activepieces code, containers, credentials or configuration have been downloaded, installed, executed, published or connected by creating this contract.

## One workbench, optional orchestration

ClientRadar remains the sole research/evidence, eligibility and decision authority. Its local workbench performs bounded transformations on operator-supplied evidence. Activepieces could later coordinate these actions as a separate self-hosted sidecar, not duplicate the search engine, replace the existing system, or run arbitrary third-party connectors. The direct ClientRadar interface works without a sidecar.

### Fixed manual interface

| Method and route | Action | Inputs and result |
| --- | --- | --- |
| GET /api/workbench | capability catalog | Read only; external integration remains off. |
| POST /api/workbench | site_fit | lead, snapshot; analyzes already captured public HTML and reports observations/gaps. |
| POST /api/workbench | buyer_fit | record, service; evidence-based suitability, not verified qualification. |
| POST /api/workbench | local_draft | record, service, confirmed; held unless evidence, service match, review and suppression checks pass. Output stays local, sent=false. |
| POST /api/workbench | crm_preview | records (bounded list); local company projection, sent=false and mutated=false. |

Every POST body is an object with action and inputs; the JSON's empty objects/nulls are shape placeholders, not valid live inputs. Supported service identifiers: website, web_app, mobile_app, ecommerce, erp, design. Confirmed must be grounded in genuine human review, never filled in by an AI. A qualifying-looking score does not authorize contact. URLs in an evidence record are reference data, never a network destination. No automatic sending, scheduling, billing, CRM syncing, publish/import, scraping or new external integrations. A local draft is not consent to send.

## Future activation, after owner approval

1. Keep the present preview loopback-only; do not weaken its Host/Origin checks or expose that development server publicly. Verify the workbench REST contract against the final package first.
2. Bind the exact ClientRadar origin and routes in an authenticated, separately reviewed gateway. Use TLS, per-workbench least-privilege service identity, secret storage outside JSON/logs, request size/rate validation, revocation, and timeouts. Prevent URL, methods, headers, credentials, actions and network destinations from being selected by a model. Reject redirects and all unknown requests. Verify evidence trust and suppression flags independently server-side; a caller-provided boolean is not authentication or authorization.
3. Use a pinned, reviewed v0.95.0 deployment only after verifying image provenance and resources. The upstream release Compose uses PostgreSQL (pgvector PG14), Redis 7, app and workers. Reduce the default worker replica count for a small pilot and start with one concurrent worker. Hobby PGlite/memory queue is not a durable scalable deployment; production hosting, storage, maintenance and providers can cost money even if the community code has no license charge.
4. Restrict worker network egress to the authorized ClientRadar gateway only, via an infrastructure firewall. Activepieces documents AP_NETWORK_MODE=STRICT as a best-effort guard, not a network boundary; independently verify any exact internal host allowance. Choose a tested sandbox mode (e.g. AP_EXECUTION_MODE=SANDBOX_CODE_ONLY) and AP_WORKER_CONCURRENCY=1. Never allow a free-form HTTP piece to let an agent choose URL, method, headers or redirects.
5. Construct the flows by hand from the static blueprint in a reviewed workspace. No native import compatibility is asserted. Use a manual owner-reviewed trigger only; no timers, inbound third-party webhooks, autonomous chains, publishing or credentials in workflow data. Gate local_draft on the actual human review. No implicit retries; if future durable work is introduced, use idempotency and bounded queue execution.
6. Keep external AI access behind ClientRadar's own scoped MCP facade if added. Activepieces documents OAuth project MCP at /mcp and platform-wide /mcp/platform; built-in administrative capabilities can alter/delete/publish flows. Do not expose administrative tools or platform-wide access; verify authorization and licensing before enabling any remote MCP. If appropriate restrictions cannot be enforced, leave it disabled and use ClientRadar's narrow interface instead.
7. Before any pilot: mock fixed REST only with synthetic evidence; test every allowed action, invalid action/field/secret, missing confirmation, suppression holds, forged evidence, blocked private destinations, redirects, unknown routes, duplicate requests and zero external sends/schedules/CRM writes. Inspect logs for private data and secrets. Require owner review of results. Disable/revoke the identity immediately if a test fails.

## License and upstream references

- [Release v0.95.0](https://github.com/activepieces/activepieces/releases/tag/0.95.0)
- [Pinned upstream Compose](https://raw.githubusercontent.com/activepieces/activepieces/0.95.0/docker-compose.yml)
- [License](https://github.com/activepieces/activepieces/blob/main/LICENSE): MIT core, except enterprise directories (packages/ee and packages/server/api/src/app/ee); those have separate terms. Maintain notices for any reused code and review every dependency/license. The present blueprint copies no upstream code.
- [Docker installation](https://www.activepieces.com/docs/install/options/docker), [configuration/production sizing](https://www.activepieces.com/docs/install/configuration/overview), [environment variables](https://www.activepieces.com/docs/install/configuration/environment-variables)
- [HTTP piece source, v0.95.0](https://raw.githubusercontent.com/activepieces/activepieces/0.95.0/packages/pieces/core/http/src/index.ts): generic request action; not safe as unrestricted model-facing capability.
- [MCP overview](https://www.activepieces.com/docs/mcp/overview), [embedded MCP](https://www.activepieces.com/docs/embedding/embeddable-mcp). Enterprise/embedded capabilities and hosted credit costs may apply; no entitlement, pricing or hosted usage is assumed or activated.

Verification scope: the official docs and release-pinned source were reviewed, and this blueprint's JSON structure can be checked locally. No import, deployment, remote authentication, connectivity, real data, or paid integration was tested. It is an implementation handoff, not an operating sidecar.
