# LinkedIn and X public buyer-post preview (offline, native)

ClientRadar can review a **specific, independently authorized public original post** that a human supplies. This is not a LinkedIn or X scraper, account automation, general post-search service, or a replacement for source authorization. Both upstream Linked-API/linkedin-skills and stickerdaniel/linkedin-mcp-server were reviewed but neither was installed or activated; a source-code license is not platform permission. Linked API connected-browser service is paid. No vendor integration or subscription is authorized. No dependency installation, browser, login/cookie capture, third-party token, HTTP request, cloud API, messages, invites, follows, comments, posting, or subscriptions are implemented. Cost introduced by this adapter: zero.

## Prepare evidence
Only a real original public post that the operator is permitted to access **and to retain its minimal exact excerpt for this specific local review** is eligible for preview. Public visibility alone does not grant permission for copying, storing, or commercial use. The excerpt must exclude personal names, contact details, account handles (other than the exact public post citation URL), private notes, links and quoted/forwarded third-party requests. Do not paste direct messages, restricted content or search snippets. Review dates and country/remote scope in the post itself; no guessing from a profile location.

The following is a **synthetic format-only fixture**, not an actual opportunity or an instruction to visit the URL.

```json
{
  "source": "x",
  "url": "https://x.com/examplebuyer/status/1234567890123456789",
  "direct_status": "public_original",
  "source_permission_attested": true,
  "nonpersonal_excerpt_attested": true,
  "first_person_original_attested": true,
  "published_date": "2026-12-26",
  "checked_date": "2026-12-27",
  "excerpt": "We need to build a website for our shop in Baghdad. Looking for a freelance project with fixed-price deliverables.",
  "publisher_role": "buyer",
  "target_country": "IQ",
  "service": "website",
  "market_scope": "country",
  "market_country": "IQ",
  "availability": "open"
}
```

Update dates for a genuine recent observation. If original access fails, use direct_status "unavailable": outcome is held, no record. A checkbox-like attestation is not platform verification: false/missing permission or a nonpersonal-excerpt attestation prevents preview. Only exact HTTPS LinkedIn post/activity or X/Twitter individual post URLs are accepted; no query/fragment, profile/search/job page, encoded redirect or credential-bearing URL. Ordinary X handles in exact post URLs are citation-only; no separate actor profile stored. LinkedIn feed/update activity and posts URLs are deduped by activity ID; X/Twitter by status ID.

Reviewed scope: country (requires market_country indicated in excerpt); remote_worldwide (requires explicit remote and worldwide wording; omit country and list); remote_countries (requires remote wording and all countries named, remote_countries list of Iraq/GCC two-letter ISO codes); unknown (held). All target/service choices use ClientRadar native Iraq/GCC and service catalogues. No inferred applicant eligibility. Publisher roles: buyer, employer, seller, procurer, unknown. Availability: open, closed, unknown. For buyer preview use original first-person operator attestation and explicit language in the excerpt showing concrete requested deliverable; if there is uncertainty, hold. Keep exact single-line minimal nonpersonal excerpt (maximum 1500 chars) without whitespace changes. Max input 32 KiB. Extra fields rejected, including separate names/email/phone. Conservative text heuristics can catch obvious privacy and conflicting/historical/indirect signals, but cannot guarantee detection of personal names, disguised contact information, all geography or indirect context. Operator attestation and human review of the original are essential; omit uncertain input entirely.

## Run
```sh
python -m clientradar social-buyer-preview < reviewed-post.json > preview.json
# Alternatively:
python -m clientradar.buyer_post_import < reviewed-post.json > preview.json
```
On Windows CMD use redirections as shown; from PowerShell run via cmd.exe with your local filenames.

The output contains status/classification/reasons, `record` and `records` (one native campaign import record only for preview_ready). No auto-import, qualification or contact authorization. Existing ClientRadar decision and evidence rules distinguish buyer requests, employment, procurement, sellers/job seekers, stale/closed and uncertain. Explicitly unavailable, uncertain, stale, closed, nonfit or unpermitted input produces no record. The record preserves authorized citation, exact excerpt, publication/review dates, stated scope, target service, and provenance attestation in evidence/attribution fields while leaving original/identity/geography verification false, applicant eligibility unset, availability and contact permission unknown. These flags cannot be granted by this CLI.

## Optional manual native campaign import
Only after the human inspects preview.json and confirms the selected original, context, rights, and correct native project campaign may they use its record. The existing Manual evidence UI accepts corresponding record fields; to retain the full citation/attestation object, use the existing **loopback-only** import API with the selected project campaign ID and records array. Shape (not an automatic command or external transfer):

```json
{"id":"<existing manual project campaign ID>","records":[ "<replace with preview.record object>" ]}
```

Do not send the entire preview wrapper as a record. No provider credentials needed. Any manual import is a distinct user step. The imported card remains new/review and contact permission unknown, no draft or outreach. Actual scope/eligibility/identity/opening must be verified independently through native review before any ranking. Tests used only synthetic fixtures and a temporary database/loopback API, no real platform request.

Future platform API connector is disabled until independently documented official platform OAuth permissions, use authorization, retention and verified spend limits are approved. Relevant primary references:
- https://www.linkedin.com/legal/user-agreement
- https://www.linkedin.com/help/linkedin/answer/a1341387
- https://learn.microsoft.com/en-us/linkedin/shared/authentication/getting-access
- https://docs.x.com/x-api/getting-started/pricing
- https://github.com/Linked-API/linkedin-skills
- https://github.com/stickerdaniel/linkedin-mcp-server
- https://linkedapi.io/pricing

