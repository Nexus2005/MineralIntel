# Verified Data Sources

Every integration in this project must be verified against the live API before it is
coded. Facts below were observed directly, with the evidence recorded.

Status legend: **VERIFIED** = observed live on 2026-09-19 · **UNVERIFIED** = still to confirm.

---

## 1. OpenAlex — primary source (VERIFIED)

| Field | Value |
|---|---|
| Base URL | `https://api.openalex.org` |
| Auth | `api_key` query parameter. **Free key required** — https://openalex.org/settings/api |
| License | Open data (CC0 metadata) |
| Format | JSON, read-only GET |
| Pagination | `page`/`per_page` (max 100) **or** `cursor=*` for deep paging |
| Docs | https://developers.openalex.org · LLM index: https://openalex.mintlify.app/llms.txt |

### Authentication & quota — IMPORTANT, behaviour changed

The older documentation (and most tutorials) describe a "polite pool" where adding
`mailto=you@example.com` granted better limits. **That is obsolete.** Per the current
OpenAlex deprecations page: *"Before February 2026, OpenAlex used a 'polite pool' system…
This system has been replaced by API keys. The mailto parameter is ignored. All users need
an API key (free)."*

Live quota evidence (observed response headers, **no key**):

```
X-RateLimit-Limit            = 1000      # credits
X-RateLimit-Limit-USD        = 0.1       # $0.10/day unauthenticated
X-RateLimit-Credits-Used     = 10
X-RateLimit-Remaining        = 790
X-RateLimit-Reset            = 59747     # seconds
```

Published pricing: singleton request free · **list request $0.0001 + 10 credits** ·
`search=` $0.001 · content download $0.01. Free tier with a key is **$1/day**; without a
key only **$0.01/day** (roughly 100 filtered list calls per day). Exceeding limits returns
**HTTP 429**; an invalid filter returns **HTTP 400** (permanent error — do not retry).

**Verified with the project's API key (2026-09-19)** — the key takes effect immediately and
is a ~10x quota upgrade:

| Header | Unauthenticated | With key |
|---|---|---|
| `X-RateLimit-Limit` | 1000 credits | **10000** credits |
| `X-RateLimit-Limit-USD` | 0.1 | **1** |
| `X-RateLimit-Credits-Used` | 10 | 10 (unchanged) |
| `X-RateLimit-Remaining` | 779 | **9990** |

A filtered list call reports `"cost_usd": 0.001` in the response body, so the daily budget is
about **1000 filtered list requests** — ample for MVP-scale ingestion.

### Verified queries

| Purpose | Query | Result |
|---|---|---|
| Search works (no key) | `/works?search=lithium%20extraction` | `count=156872` |
| India affiliation + topic | `/works?filter=title_and_abstract.search:lithium%20extraction,institutions.country_code:IN` | `count=513` |
| Open access subset | `…,is_oa:true` | `count=146` |
| Has abstract subset | `…,has_abstract:true` | `count=264` |
| Date + type + sort | `…,from_publication_date:2020-01-01,type:article&sort=publication_date:desc` | `count=269` |
| Cursor paging | `&cursor=*` | `meta.next_cursor` returned |

Filter notes: `is_oa:true` and `open_access.is_oa:true` both work (dotted paths supported).
OR syntax within a filter supports up to 100 values; bulk DOI lookup up to 50.

### Provenance fields available per work

`id` (e.g. `https://openalex.org/W4321597086`), `doi`, `title`, `publication_date`,
`publication_year`, `type`, `cited_by_count`, `primary_location.source.display_name`,
`primary_location.license`, `open_access.oa_status`, `open_access.oa_url`,
`authorships[].author.display_name`, `authorships[].institutions[].country_code`,
`topics[]`, `keywords[]`, `has_fulltext`, `indexed_in`, `is_retracted`, `is_paratext`,
`updated_date`, `created_date`, plus the full JSON for `raw_metadata`.

### Abstract availability — partial, must be null-checked

`abstract_inverted_index` **is** returned by the API (verified populated: work
`W2122689218`, 68 terms, non-null) but is **null for a large share of records**, especially
closed-access Elsevier items that dominate India-affiliated lithium literature.
Observed: 0 of 20 India + "lithium extraction" records had an abstract, even though
`has_abstract:true` matched 264 of 513 for that query — the filter is more optimistic than
the returned payload. **Rule: always null-check, and never assume abstract text exists.**

Abstracts arrive as an **inverted index** (`{word: [positions]}`) and must be reconstructed
by sorting positions; the platform stores both the reconstructed text and the raw index.

### Full text is not available

For closed records the API reported `has_fulltext=false`, `has_content={"pdf":false,
"grobid_xml":false}` and no OA landing page. We therefore store **metadata, DOI link and
provenance only** — no redistributed full text. This is a legal boundary, not a bug.

### Known platform gotchas

- Deprecated: `concepts` → use `topics`; `/text` endpoint removed; `host_venue` → use
  `primary_location`; `grants` → use `funders`/`awards`; `has_ngrams` → use `has_fulltext`.
- Some works contain keywords that differ only by letter case (e.g. `Radiation` and
  `radiation`). Python's `json` handles this (last key wins); Windows PowerShell's
  `ConvertFrom-Json` **throws** `DuplicateKeysInJsonString`. Explore responses with Python,
  not PowerShell.

---

## 2. Crossref — candidate second source (PARTIALLY VERIFIED)

| Field | Value |
|---|---|
| Base URL | `https://api.crossref.org` |
| Auth | None required. Polite pool = include `mailto=` and an identifying `User-Agent` |
| Rate limits | Public 5 req / 1 concurrent · **Polite 10 req / 3 concurrent** (per response headers) |
| Blocking | `403` if blocked manually; `429` when rate limited |

**Abstracts are JATS XML and only present for a minority of records.** Live sample of 5
`type:journal-article` results for "lithium extraction": 1 of 5 had an abstract, e.g.
`10.1007/s44211-024-00569-9` →

```xml
<jats:title>Abstract</jats:title><jats:p>A metallacrown-type ionophore, ...
```

So Crossref abstracts require an XML-tag stripping step, and they are not a reliable
full-coverage substitute for OpenAlex. Also note Crossref's raw results include
supplementary-component DOIs such as `10.1021/acsami.6c02211.s001` — these must be filtered
(`type:journal-article` plus a `.s0xx` suffix guard) or they pollute the corpus.

---

## Explicit non-sources (not integrated)

- PATENTSCOPE / patent registers: the interface terms must be reviewed before automated
  retrieval. No scraping without confirming permission.
- GSI / IBM reports: no confirmed machine-readable API. Treated as manual/CSV import only.
