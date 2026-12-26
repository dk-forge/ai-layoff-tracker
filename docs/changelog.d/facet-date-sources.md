---
version: 2.20.508
type: fix
area: seo
date: 2026-12-26
---
Follow-up to 2.20.507 (Codex P2s on PR 965). includes/facet-content-date.php now computes signatures over the page's own population (sourced=1: canonical event row with a reachable source, supersets folded) and adds the retained source reports (count and CRC of source_url) so a corroborating source added or dropped moves the date. alt_company_content_signatures() returns array() when any of its three reads fails, so a partial signature can neither be cached by the company sitemap scan nor written to alt_company_content_state. Refs dk-forge/todo#4216. The facet state option is now alt_facet_content_state_v2 so the new signature format does not re-date every page to the deploy day (Codex P2 on PR 966); a first sighting uses the honest content date.
