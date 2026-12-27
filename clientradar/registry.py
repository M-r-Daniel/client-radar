"""Connector inventory. Listing a connector does not activate it."""
from __future__ import annotations

_CONNECTORS = (
 ('overture', 'implemented_local', 'Overture Maps: licensed local GeoJSON/CSV/Parquet input; per-row source attribution.', 'https://docs.overturemaps.org/guides/places/', 'https://docs.overturemaps.org/attribution/'),
 ('osm_geofabrik', 'implemented_local', 'OpenStreetMap/Geofabrik: attributed normalized CSV or Parquet; no live Overpass bulk calls.', 'https://download.geofabrik.de/asia/iraq.html', 'https://www.openstreetmap.org/copyright'),
 ('duckdb', 'implemented_optional', 'Pinned local Parquet reader; built-in CSV/GeoJSON does not need it.', 'https://github.com/duckdb/duckdb', 'https://duckdb.org/docs/stable/operations_manual/securing_duckdb/overview'),
 ('overture_cli', 'manual_preparation', 'Official Overture regional extract from public buckets; select release and bounding box.', 'https://github.com/OvertureMaps/overturemaps-py', 'https://docs.overturemaps.org/getting-data/overturemaps-py/'),
 ('google_places', 'off_billing_and_terms', 'Official Places API only; billing, quota and storage/attribution review required. No API calls.', 'https://developers.google.com/maps/documentation/places/web-service/client-libraries', 'https://developers.google.com/maps/documentation/places/web-service/policies'),
 ('google_maps_scraper', 'reference_only', 'MIT covers code, not Google Maps content. Not installed, run, or integrated as a scraper.', 'https://github.com/gosom/google-maps-scraper', 'https://cloud.google.com/maps-platform/terms'),
 ('overpy', 'reference_only', 'Public Overpass not a mass downloader; prefer regional Geofabrik extracts.', 'https://github.com/DinoTools/python-overpy', 'https://operations.osmfoundation.org/policies/'),
 ('agent_reach', 'available_via_local_campaigns', 'Bounded transient public index pointers only; use the local ClientRadar web connector.', 'https://github.com/Panniantong/Agent-Reach', 'https://exa.ai/terms'),
 ('exa', 'via_agent_reach_only', 'Existing anonymous adapter only; index results not durable proof, no bulk mining or direct integration.', 'https://docs.exa.ai/', 'https://exa.ai/terms'),
 ('xdk', 'off_billing_and_terms', 'Official X SDK/API usage metered. No login, API or direct scraping.', 'https://github.com/xdevplatform/xdk-python', 'https://docs.x.com/x-api/getting-started/pricing'),
 ('tweepy', 'off_billing_and_terms', 'Open-source wrapper; X service permissions and pricing still apply.', 'https://github.com/tweepy/tweepy', 'https://docs.x.com/x-api/getting-started/pricing'),
 ('praw', 'off_pending_permission', 'Reddit commercial Data API permission required; no API or direct scraping.', 'https://github.com/praw-dev/praw', 'https://redditinc.com/policies/data-api-terms'),
 ('asyncpraw', 'off_pending_permission', 'Same Reddit Data API requirement as PRAW.', 'https://github.com/praw-dev/asyncpraw', 'https://redditinc.com/policies/data-api-terms'),
 ('social_buyer_posts', 'implemented_offline_preview', 'Operator-authorized exact LinkedIn/X public post review; no account access, API, automatic import or outreach.', 'https://www.linkedin.com/legal/user-agreement', 'https://docs.x.com/x-api/getting-started/pricing'),
 ('linkedin', 'index_manual_only', 'Public indexed pointers; verify original authorized view. No account automation.', 'https://www.linkedin.com/legal/user-agreement', ''),
 ('kaasb', 'index_manual_only', 'Buyer jobs only; marketplace prohibits scraping. Verify accepting proposals and payout separately.', 'https://kaasb.com/en/jobs', 'https://kaasb.com/terms'),
 ('upwork', 'index_manual_only', 'Only authorized API access if subsequently approved. No assumptions about Iraq eligibility or payout.', 'https://www.upwork.com/developer/', 'https://www.upwork.com/legal'),
 ('freelancer', 'index_manual_only', 'Official SDK requires authorized access; payout/eligibility must be checked.', 'https://github.com/freelancer/freelancer-sdk-python', 'https://www.freelancer.com/about/terms'),
 ('ungm', 'index_manual_only', 'Read individual public tender notices only. Procurement is separate from freelance buyer requests.', 'https://www.ungm.org/Public/Notice', 'https://www.ungm.org/Public/Pages/TermsAndConditions'),
 ('himalayas', 'index_manual_api_not_enabled', 'Employment only; official free API available under terms: direct attribution/link, expiry and caching, no onward redistribution.', 'https://himalayas.app/api', 'https://himalayas.app/terms'),
 ('remotive', 'index_manual_api_not_enabled', 'Employment only. Official feed’s attribution/redistribution/delay terms must be followed before enabling.', 'https://github.com/remotive-com/remote-jobs-api', 'https://remotive.com/terms'),
 ('tavily', 'off_optional_free_key', 'No key sent or configured. Explicit free plan/cap required before enabling.', 'https://docs.tavily.com/documentation/api-credits', ''),
 ('brave', 'off_billing_and_terms', 'Requires independently verified zero-spend arrangement before enablement.', 'https://brave.com/search/api/', ''),
 ('searxng', 'reference_only', 'Self-host only with authorized upstream engines and site terms; no public instance API misuse.', 'https://github.com/searxng/searxng', ''),
 ('rsshub', 'reference_only', 'Only explicitly permitted feeds/routes. No proxying protected sites.', 'https://github.com/DIYgod/RSSHub', ''),
 ('feedparser', 'reference_only', 'For authorized public RSS feeds, not arbitrary platform extraction.', 'https://github.com/kurtmckee/feedparser', ''),
 ('lighthouse', 'reference_only', 'Optional local performance checks for already verified, permitted public sites.', 'https://github.com/GoogleChrome/lighthouse', ''),
 ('rapidfuzz', 'reference_only', 'Optional local potential-duplicate suggestions, not automatic identity merges.', 'https://github.com/rapidfuzz/RapidFuzz', ''),
 ('phonenumbers', 'reference_only', 'Optional local phone formatting, does not prove contact ownership or consent.', 'https://github.com/daviddrysdale/python-phonenumbers', ''),
 ('trafilatura', 'reference_only', 'Optional parser for already safely obtained permitted public text.', 'https://github.com/adbar/trafilatura', ''),
 ('crawl4ai', 'off_optional_offline_candidate', 'Optional offline HTML review candidate; no installed parser or validated sandbox. Live network and browser disabled.', 'https://github.com/unclecode/crawl4ai', ''),
 ('scrapling', 'reference_only', 'Optional offline parser only; no stealth or access bypass.', 'https://github.com/D4Vinci/Scrapling', ''),
 ('scrapegraphai', 'reference_only', 'Optional local model and authorized sanitized evidence only; hosted API off.', 'https://github.com/ScrapeGraphAI/Scrapegraph-ai', ''),
 ('ollama', 'existing_agencyradar', 'Existing local summarizer can be reused after integration; never a qualification decision.', 'https://github.com/ollama/ollama', ''),
 ('opencli', 'off_browser_automation', 'No logged-in bridge/session or credential access in this portable package.', 'https://github.com/jackwener/OpenCLI', ''),
 ('obscura', 'implemented_offline_import', 'Optional authorized HTML/text snapshot review and isolated Linux static renderer. Live website navigation is disabled.', 'https://github.com/h4ckf0r0day/obscura', 'https://github.com/h4ckf0r0day/obscura/blob/main/LICENSE'),
 ('future_agi', 'implemented_offline_aggregate', 'Optional local aggregate evaluation JSONL export. No telemetry or automatic transmission.', 'https://github.com/future-agi/future-agi', 'https://github.com/future-agi/future-agi/blob/main/LICENSE'),
)


def catalog():
    return [{'id': i, 'status': s, 'scope': d, 'official_url': u, 'terms': t}
            for i, s, d, u, t in _CONNECTORS]
