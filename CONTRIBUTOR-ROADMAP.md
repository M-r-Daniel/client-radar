# Contributor roadmap

These are suggested beginner-friendly contributions. Check existing Issues and Pull Requests before beginning, and use synthetic data only.

## 1. Add a dependency-free locale regression test
**Labels:** good first issue, testing, accessibility
**Problem:** The workspace has an Arabic/English switch, but locale regressions can be easy to miss.
**Scope:** Add a small Node.js test for `clientradar/static/i18n.js` with a minimal DOM/storage fixture. No npm packages needed.
**Acceptance criteria:**
- Assert the selected language sets both `lang` and `dir`.
- Assert switching language persists and cancellation preserves the current language.
- Assert original evidence and form enum values remain unchanged.
- Document the test command and run it against both locales.
**Out of scope:** Rewriting the UI or translating customer data.

## 2. Add documented synthetic archive fixture examples
**Labels:** good first issue, documentation
**Problem:** New contributors need a clear, safe sample for the local verifier's archive import.
**Scope:** Add a small synthetic JSON file under `examples/` with pending, excluded, and weak/discovery cases supported by the current schema. Explain authorization attestation and temporary directories.
**Acceptance criteria:**
- Every company is invented and any URL uses a reserved example domain.
- The documented CLI import and search commands execute successfully.
- Archived data never becomes qualified automatically, and no outreach is enabled.
**Out of scope:** Real business archives, scraping, or new providers.

## 3. Expand conservative Arabic service-menu regression fixtures
**Labels:** good first issue, testing, multilingual
**Problem:** Tiny differences in Arabic service-menu wording can distinguish a web-development offer from a job listing, denial, or client reference.
**Scope:** Add 6–10 synthetic cases to the existing `tests/test_service_menu47.py` or `tests/test_service_headings34.py` (whichever best fits), using exact expected decisions.
**Acceptance criteria:**
- Include one clear owner service offer, one explicit denial, one hiring statement, and one physical-location use of “مواقع”.
- Never promote an unknown/no-link case to qualified.
- Existing tests remain green; document any intentionally unresolved cases.
**Out of scope:** Rule expansion without test evidence, and live verification.

## 4. Document the offline demo workflow in Arabic
**Labels:** good first issue, documentation, multilingual
**Problem:** The project supports Arabic, but the public onboarding flow should be easy to follow in both languages.
**Scope:** Add an Arabic quick-start guide linked from the README. Cover Python setup, launching the loopback UI, selecting Arabic or English, a synthetic example, and safe data-directory handling.
**Acceptance criteria:**
- Commands match the current README and run on the stated Python version.
- Preserve CLI options in English; describe them in Arabic.
- Explicitly distinguish local verification from live evidence and forbid automatic outreach.
- No credentials, private data, or cloud deployment claims.
**Out of scope:** Translation of evidence, public MCP hosting, or new features.
