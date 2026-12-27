# Crawl4AI optional offline evidence review (candidate)

**Disabled by default; not installed or enabled.** This component does not crawl websites. It operates on one bounded UTF-8 HTML document already obtained from an explicitly permitted owner page (or synthetic fixture), provided through stdin. It is a secondary text-review aid, not a source of facts about whether a company lacks a website or provides development services. It never collects contacts or initiates outreach.

The only supported package entry is the fixed version `LXMLWebScrapingStrategy.scrap` with sanitized static text, no image processing, no link scoring, and no link previews. Raw markup, links, scripts, iframe content, styles, SVG, media, forms and tables are removed before the parser sees input. The response is a short JSON record of fixed keyword labels with origin host, input size/hash, and all qualification/absence decisions set to unknown. No raw page, contact, arbitrary excerpts, or clickable extracted links are returned. No content is persisted in ClientRadar.

The CLI requires an explicit authorized passive-HTML assertion and a source label; the URL is never fetched. It refuses common social platforms, query/credential-bearing URLs, IP literals and non-HTTPS labels. The adapter does not itself prove a URL is owner-controlled or that a fetch complied with terms: the caller must ensure that before supplying any HTML. An existing verified bounded fetcher remains the only possible network gateway. No automated X, LinkedIn, Instagram or other restricted platform access is provided.

## Invocation

After independent dependency and sandbox approval, on non-root Linux:

    python clientradar/crawl4ai_offline.py --source-url https://example.invalid/ --authorized-passive-html < synthetic.html

This CLI returns exit 2 and an unavailable/unknown JSON record when the explicit assertion, reviewed optional environment, or isolation is missing. Windows is intentionally unsupported until an equivalent independently reviewed OS sandbox exists; never silently substitute an unrestricted local Python process.

## Required release gate

1. Version 0.9.7 wheel only; official SHA-256 `467d24e60e218d1372f5d314dac0faf5e8b6983f4419a0e2a3e2732281cab949`. Verify the distribution and all transitive wheels, record exact versions and hashes, audit import side effects and dependencies, and run a dependency vulnerability scan. Do not use an unversioned package, Git checkout, source distribution, extras, or automatic installer.
2. Provision a clean, credential-free dedicated virtual environment at `.crawl4ai-offline-env/` only after approval. The marker `APPROVAL.json` is an operator-controlled attestation, not an independent proof of integrity: it must contain the exact keys version, wheel_sha256, lock_sha256, reviewed_and_approved, matching the package pin, the verified wheel, SHA-256 of the complete `requirements.lock`, and boolean true. The release does not create either the lock or marker. The marker does not verify the installed wheel or transitive files at runtime. The operator must independently compare installed distributions with the approved hashed lock before running; all mounted runtime paths must be credential-free. Do not place secrets, browser profiles, DBs, or external data in the environment.
3. Verify the actual runtime sandbox with the approved environment before first use. The launcher requires Linux Bubblewrap (`/usr/bin/bwrap`), non-root, a new user/network/PID namespace, cleared environment, no host home/project mount, read-only worker/venv/system library mounts, temporary HOME, no retained browser state, no elevated capabilities, resource caps and deadline. Failure is fail-closed; do not relax network isolation. The child double-checks namespace and interface separation before importing the package.
4. Run held-out synthetic fixture tests with real pinned parser in the approved isolated environment. Verify non-HTML, malformed UTF-8, oversize input, hostile embedded HTML/markup, ambiguous service descriptions, negative statements, and unauthorized source rejection. Test network denial and attempts to read outside mounted paths; do not run live untrusted website requests to validate this adapter.
5. Keep it optional, no exposed server or MCP endpoint, no LLM API keys, no LLM extraction, no deep crawl, no proxy, stealth, downloading, CAPTCHA solving, JavaScript, persistent browser/context, or auto-retries. A failure does not alter lead status.

## Static audit and test boundary

- Official release: 24 Dec 2026, [v0.9.7](https://github.com/unclecode/crawl4ai/releases/tag/v0.9.7), tag short ID 2bcbc0d.
- [PyPI file metadata](https://pypi.org/project/Crawl4AI/0.9.7/) records no provenance/Trusted Publishing. Static wheel download verified SHA above, 512,334 bytes, 92 RECORD entries, every recorded hash matched; no unsafe zip path, symlink or .pth/sitecustomize hook observed.
- [Tagged setup.py](https://github.com/unclecode/crawl4ai/blob/v0.9.7/setup.py) and [tagged installer](https://github.com/unclecode/crawl4ai/blob/v0.9.7/crawl4ai/install.py) can delete pre-existing cache directories. Setup installs both standard Chromium and undetected-browser components; doctor disables TLS verification for a test crawl. They must not be used for this adapter.
- Actual wheel `crawl4ai/config.py:4` imports dotenv and calls load_dotenv; `__init__.py` imports broad browser/LLM modules. `content_scraping_strategy.py:973+` offers optional network link previews. Therefore only OS isolation with a clean environment is acceptable, even when invoking an apparently passive parser. Package dependency lock and full transitive audit are still missing; no real package import or execution performed.
- [0.9.7 changelog](https://github.com/unclecode/crawl4ai/blob/main/CHANGELOG.md) fixes six advisories, including three library issues. This is not evidence of no remaining vulnerabilities.
- 10 mock-only unit tests pass. Bubblewrap isolation preflight on development cloud failed with NETLINK_ROUTE permission error. Actual package installation, end-to-end parsing, resource bounds, and OS isolation remain unverified. Do not claim activated or production-ready.

Dependency costs: open-source local library has no usage fees, but uses machine resources and dependency distribution storage. The hosted Crawl4AI cloud search API is separate; no account, token, hosted API or network search is used by this adapter. The package itself does not supply a free general search index.
