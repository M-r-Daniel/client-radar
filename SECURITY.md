# Security Policy

## Scope and deployment

ClientRadar is a local-first Python research workbench. Its local browser UI and experimental shared queue listen on loopback. The shared queue is single-workspace staging, not a multi-tenant or production internet service. Treat imported archives, public evidence, URLs, HTTP requests, MCP tool inputs and provider responses as untrusted. User data directories, SQLite files, import directories, API credentials, agent identities, lease secrets and evidence are protected assets.

## Reporting a vulnerability

Please use the repository's private vulnerability reporting feature if enabled (the **Security** tab), or open a minimal issue asking the maintainers to establish a private reporting channel. Do not post credentials, personal data, working exploit details or customer records in a public issue. Include affected components/version, expected and observed behavior, impact, and safe reproduction steps using synthetic data. Allow maintainers reasonable time to assess and remediate before public disclosure.

## Security invariants

- Keep the local UI and staging queue bound to loopback. Do not trust arbitrary Host/Origin headers or untrusted forwarded headers. No public exposure is supported.
- Require valid, expiring scoped tokens for shared queue requests; do not log secrets. One active fenced lease per worker; completion must check ownership, expiry and lease token. Idempotent retries must not create duplicate tasks or replay secret material.
- Bound input sizes and rows, validate schemas, reject unsafe paths and URL forms, and prevent unauthorized filesystem access.
- No implicit network fetch of evidence URLs; no unauthorized scraping, hidden credential access, or outgoing messages. Provider integrations must be explicit and authorized.
- Preserve source provenance, evidence states and conflicting identities; missing or blocked evidence must not become a verified result. Local drafts do not authorize transmission.
- Keep user records and licensed datasets out of source control. Use appropriate filesystem permissions, encrypted backups and retention controls.

## Reportable findings

Authorization bypass, cross-origin or Host validation bypass, secret disclosure, path traversal, injection, unsafe file handling, lease fencing failure, source-data or identity corruption, resource exhaustion from crafted inputs, unauthorized outbound requests and unintended external mutations are reportable. Assess risk in the actual supported local/staging boundary. A deployment outside that boundary can increase impact but does not make a flaw harmless.

## Known limitations

The shared staging queue uses local-disk SQLite and static, scoped bearer token configuration. It does not implement production OAuth discovery/authorization, automatic token rotation, per-tenant isolation, production rate quotas or horizontal queue replication. MCP transport is implemented locally; interoperability with all external providers is not certified. Do not publicly deploy it without an independent security review and production authorization, TLS, quotas, secret management, audit logging, tenant/data isolation where needed, backup/restore and load tests.

These limitations describe the present implementation; they are not acceptance of exploitable vulnerabilities. No unsupported guarantee or remediation SLA is implied.
