# Obscura snapshot adapter (offline prototype)

ClientRadar can review an explicitly authorized public HTML or plain-text export obtained separately using Obscura, without executing a browser itself. This is an initial interoperability boundary, **not** a live Obscura browser integration. Obscura is an external project and stays under its own license; this repository does not bundle, install, download or execute it.

A human operator must first lawfully obtain a public business-only snapshot with appropriate permission. Respect the source's terms and web access restrictions. Do not capture logged-in/private pages, bypass login or anti-abuse mechanisms, use stealth or private-network access, or include cookies, credentials, personal data or arbitrary instructions. Wrap the independently exported content as UTF-8 JSON:

```json
{
  "url": "https://business.example.org/services",
  "checked_date": "2026-12-27",
  "status_code": 200,
  "format": "html",
  "content": "<html><head><title>Synthetic example</title></head><body><h1>Example</h1></body></html>",
  "blocked": false
}
```

Use the actual UTC calendar date/status/blocked state and original public business URL; do not fabricate a successful response. The example is synthetic. This wrapper is ClientRadar's own interchange format, not a claim about Obscura's native export schema. Input is restricted to six fields, a regular local file of at most 256 KiB, and UTF-8 snapshot content up to 64 KiB. Only unambiguous HTTPS business URLs are accepted; social platforms, link hubs and map/directory pointers are rejected.

```sh
python -m clientradar.obscura_adapter --snapshot ./authorized-snapshot.json --confirm-source-permitted
```

The explicit flag attests permission. The adapter invokes ClientRadar's existing offline site audit and syntax-only website target guard, never DNS or a network request. HTML is parsed for structural hints only; scripts, forms, and external resources are never executed or fetched. Plain text is retained only in the operator's input file; it is not converted into HTML or evaluated as website evidence. Output is review-only metadata, never an ownership confirmation or site absence claim, and no lead is qualified or persisted.

The live renderer remains deliberately disabled until dependency provenance, licensing, source terms, a constrained browser sandbox, network/DNS pinning and redirect policy, explicit host approval, rate/size/time bounds, and hostile-input tests are validated. A renderer implementation must not expose arbitrary browser commands, cookies, JavaScript evaluation, private-network access, stealth, or proxies. The optional [Linux static renderer](OBSCURA-LINUX.md) can now exercise the verified engine against local passive HTML only; it remains separate from live website navigation. This prototype does not replace authorized browser usage or promise Obscura compatibility with any platform.
