# Contributing to ClientRadar

ClientRadar is actively being developed and welcomes focused, reproducible improvements. We want reliable, transparent research workflows usable by humans and research agents alike.

## How to contribute

Start with the [contributor roadmap](CONTRIBUTOR-ROADMAP.md) for small, actionable improvements.

1. Open an issue with a problem statement, expected behavior, and a small synthetic example.
2. Fork the repository, create a topic branch, and work on one change at a time.
3. Write or update tests, keeping changes small and reviewable.
4. In the pull request, explain what changed, why, test results, and known limitations.

Prefer Python 3.12. Run the core commands and tests locally; install optional cloud dependencies from `requirements-cloud.txt` only when needed. Run tests in a temporary data directory and with a consistent timezone:

```sh
TZ=UTC python -m unittest discover -s tests -p 'test_*.py'
```

Do not use real customer data in examples or tests. Never check in a populated database, lead archive, private URL, secret, authorization header, production configuration, or personal contact details.

## What makes a useful contribution?

- Reproducible bug fixes, deterministic parsers, and conservative evidence classification.
- Multilingual support that preserves exact business identity without inferring personal characteristics.
- Authorized data adapters with provenance, licensing, explicit permissions, bounded network behavior and useful tests.
- Accessibility, documentation, improved user workflows, and transparent performance/quality measurements.
- Optional integrations designed around narrowly scoped interfaces and disabled by default.

Do not introduce unsupported performance claims, automatic outreach, aggressive scraping, login bypass, or silent promotion of ambiguous records. An unavailable or empty source must remain unknown. Any feature that might send a message, publish data or modify an external CRM needs explicit user approval and a separate reviewed boundary.

By contributing code, you agree that your contribution is available under the repository's MIT license. Include original authorship and required notices for any third-party material. For vulnerabilities, follow [SECURITY.md](SECURITY.md).

Thank you for helping build a better, more responsible research workbench.
