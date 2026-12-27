# Third-party licenses and data notices
ClientRadar original source: MIT, Copyright (c) 2026 M-r-Daniel. Vision Software is project branding. Third-party software/data retain respective licenses. No external data, dependencies, browsers or client records bundled.

- MCP Python SDK 1.29.0: MIT, https://github.com/modelcontextprotocol/python-sdk/blob/main/LICENSE
- Uvicorn 0.52.1: BSD-3-Clause, https://github.com/Kludex/uvicorn/blob/main/LICENSE.md
- Starlette 1.6.0: BSD-3-Clause, https://github.com/Kludex/starlette/blob/main/LICENSE.md
- Optional DuckDB: MIT, https://duckdb.org/faq
- Optional Apache Arrow/PyArrow: Apache-2.0, https://github.com/apache/arrow/blob/main/LICENSE.txt
- Optional GDAL: principally MIT, individual files and builds may have additional licensing conditions, https://gdal.org/en/stable/license.html
- Playwright test/benchmark: Apache-2.0, https://github.com/microsoft/playwright-python/blob/main/LICENSE; browser binaries separately licensed.
- Python/standard library: PSF terms, https://docs.python.org/3/license.html

Dependencies are installed from upstream; this list does not license or bundle them. Before packaging executables/containers with dependencies, lock and inventory all transitive dependencies and actual binary builds; retain applicable license/copyright/NOTICE files.

Independent services: Twenty predominant AGPL plus separately licensed enterprise components and application exception, https://github.com/twentyhq/twenty/blob/main/LICENSE. Activepieces core MIT, EE components separate, https://github.com/activepieces/activepieces/blob/main/LICENSE. Separate optional services only; no upstream code vendored.

Data: Overture dataset-specific terms and attribution https://docs.overturemaps.org/attribution/; OpenStreetMap contributors, ODbL 1.0, https://www.openstreetmap.org/copyright. The MIT license does not cover these datasets, external service terms, company research records, copyrighted data, or authorize scraping/outreach. No real data or research evidence included.


Optional interoperability targets (not bundled or installed):
- Obscura: Apache-2.0, https://github.com/h4ckf0r0day/obscura/blob/main/LICENSE
- Future AGI: Apache-2.0 core, https://github.com/future-agi/future-agi/blob/main/LICENSE ; separately licensed Enterprise code excluded, https://github.com/future-agi/future-agi/blob/main/LICENSE-EE .

- Crawl4AI v0.9.7 (optional, disabled; not bundled or installed): Apache-2.0 with upstream attribution notice; see [THIRD-PARTY-CRAWL4AI-NOTICE.txt](THIRD-PARTY-CRAWL4AI-NOTICE.txt).

- Linked-API/linkedin-skills (MIT) and stickerdaniel/linkedin-mcp-server (Apache-2.0): reviewed reference projects only. No code bundled, installed, or activated; source licenses do not authorize access to LinkedIn. https://github.com/Linked-API/linkedin-skills ; https://github.com/stickerdaniel/linkedin-mcp-server .
