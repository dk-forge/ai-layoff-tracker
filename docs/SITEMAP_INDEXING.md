# Sitemap and indexing inventory

Use the offline inventory with a directory containing a site-root
`robots.txt`, `sitemap_index.xml`, and every XML child listed in that index.
Save each child under its URL filename, including numbered files. Use a
fixture or a snapshot you already have.

```sh
python3 railway/sitemap_inventory.py /path/to/snapshot > /tmp/alt-sitemap-inventory.json
```

The report groups URL records by page type. Each group has a count, and each
record has the URL, its sitemap and its last modification date when supplied.
The command exits nonzero for a missing robots directive, a missing required
sitemap, invalid sitemap XML or dates, and duplicate references or URLs.
Supply an independent list of canonical indexable URLs, one per line, with
`--expected-urls /path/to/indexable-urls.txt` to check for omissions. For a
fixture, derive that list from the loaded records and page eligibility rules
before rendering the XML.

| Page type | Sitemap under `/blog/` | Last modification evidence |
| --- | --- | --- |
| Tracker home | SEO plugin's page sitemap | Newer of the WordPress page edit and the tracker data-write date |
| Published WordPress pages, posts and enabled native archives | SEO plugin's native sitemaps, including numbered files | WordPress modification metadata as provided by the SEO plugin |
| Published, indexable `/layoff/{slug}/` entry pages | SEO plugin's native `layoffs-sitemap*.xml` | WordPress post modification date |
| Employer browse hub and approved employer pages meeting the source-linked event floor | `company-layoffs-sitemap.xml` | Latest matching canonical row or directory update. Hub uses the newest date in the employer map. |
| Countries, US states and industries meeting the facet floor | `layoff-facets-sitemap.xml` | Latest matching canonical row by dimension. The index includes this sitemap when there is an eligible facet. |
| Report archive and eligible month, quarter and year reports | `layoff-reports-sitemap.xml` | Latest dated canonical row for the period. Archive uses the newest dated row across periods. |
| Editions hub and indexable archived editions | `layoff-editions-sitemap.xml` | Hub uses the newest published edition across both tiers. An edition uses publication and any subsequent correction. |
| Public digest hub and dated public copies | `layoff-digest-sitemap.xml` | Hub uses the latest save among its visible copies. Dated copies include the save date and applicable layoff corrections. |
| Corrections and update logs | `layoff-logs-sitemap.xml` | Newest dated record in each log |

Employer letter pages, below-floor employers and facets, empty and weekly
reports, the default noindex daily tier of the editions archive, and filtered
public digest views are outside the discovery inventory. The bare monthly
report URL canonicalizes to a dated report. Health and newsletter confirmation
pages have their existing noindex and native sitemap exclusions. Dates can be
absent when a page has no dated content yet.

## Robots and the analytics handoff

The crawler-facing directive belongs in the site-root `/robots.txt` served by
the apex app or its hosting configuration. Keep it alongside the site's existing
crawler rules.

```text
Sitemap: https://asktherecruiter.com/blog/sitemap_index.xml
```

WordPress also advertises the same index in its virtual robots output when the
SEO sitemap module is active. A physical robots file takes precedence over
WordPress output. On a staging WordPress installation, enable the SEO plugin's
Layoffs sitemap for indexable native entry pages and include a published entry
in the expected URL fixture.

The JSON counts describe URLs available for discovery through the sitemap.
Google Search Console submission and indexing counts come from the nightly
analytics job in `dk-forge/todo`. Use the same sitemap index URL in that
reporting. Creating the inventory uses only local files and requires no
credentials.
