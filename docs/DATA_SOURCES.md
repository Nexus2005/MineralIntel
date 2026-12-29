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

## 7. Lens.org Patents — patent evidence source (VERIFIED)

| Field | Value |
|---|---|
| Base URL | `https://api.lens.org/patent/search` (POST) |
| Auth | `Authorization: Bearer <token>` header (POST) — **trial token approved Sep 21 → Oct 6, 2026** |
| Format | JSON, Elasticsearch-style query DSL |
| Docs | https://docs.api.lens.org/request-patent.html |

**Verified live (2026-09-22) with the project's trial token** ("Patent API - Trial",
approved trials: Patent Search + Patent Aggregation APIs):

| Check | Observed |
|---|---|
| `POST /patent/search` + Bearer header | **200 OK** |
| Rate-limit headers | `x-rate-limit-remaining-request-per-minute = 9` (i.e. **10 req/min**), `…per-month = 999` (**1,000/month**), `…record-per-month = 99997` (**100,000 records/month**) |
| Response envelope | `{"total": 106, "max_score": …, "data": [...], "results": …}` — records under **`data`** |
| India lithium query | `total: 106` (title/abstract match + `jurisdiction: IN` filter) |
| Offset pagination | `"from": 2` returned the next slice correctly |
| Landing page | `https://www.lens.org/lens/patent/063-229-537-064-153` → **200** (hyphenated `lens_id`) |

### Request structure used by the connector

```json
{
  "query": {"bool": {"must": [{"bool": {"should": [
      {"match": {"title": "lithium ion battery recycling"}},
      {"match": {"abstract": "lithium ion battery recycling"}}
  ]}}],
  "filter": [{"term": {"jurisdiction": "IN"}}]}},
  "size": 50, "from": 0,
  "sort": [{"date_published": "desc"}],
  "include": ["lens_id", "biblio.publication_reference", "biblio.invention_title",
              "biblio.parties", "abstract", "date_published", "jurisdiction",
              "doc_number", "kind", "publication_type"]
}
```

Field paths verified on the wire: `lens_id` (`063-229-537-064-153`),
`jurisdiction`, `doc_number`, `kind`, `date_published`, `publication_type`,
`biblio.invention_title[].text`, `biblio.parties.applicants[].extracted_name.value`,
`abstract[].text`.

### Behaviour rules (connector: `backend/app/services/ingestion/lens.py`)

* **Quota discipline:** trial plan is 10 req/min and 1,000 req/month, so the
  connector floors the request interval at **6.5 s** (config cannot lower it) and
  treats 429 as retryable, honouring `x-rate-limit-retry-after-seconds`.
* **HTTP 404 means "no results"** (documented on the Getting Started page) — an
  empty page, never an error. 400/401/403/415 are permanent; 5xx transient.
* **Abstracts are frequently missing** for Indian applications (live probe: 0 of 2
  recent records had one) — recorded as a note; never invented.
* `patent_number` stored as `<jurisdiction>-<doc_number>` (e.g. `IN-202431039149`);
  `source_url` is the public landing page (a website hit, costing no API quota).
* Offset pagination caps at **10,000** (`from + size`); the connector stops there
  instead of erroring. Deeper paging would need scroll, which a run never reaches.
* Lens **requires visible attribution** wherever its data is displayed — stored in
  the `attribution` column of every ingested record.

---

## 8. EPO Open Patent Services (OPS) — second patent source (VERIFIED)

| Field | Value |
|---|---|
| Auth | `POST https://ops.epo.org/3.2/auth/accesstoken` (OAuth2 client-credentials) |
| Search | `GET https://ops.epo.org/3.2/rest-services/published-data/search?q=<CQL>&Range=<b>-<e>` |
| Enrichment | `GET /3.2/rest-services/published-data/publication/docdb/{CC}.{NUM}.{KIND}/biblio,abstract` |
| Account | "European Patent Office as a Non-paying user" (EPO Fair use charter applies) |
| Docs | https://developers.epo.org/ · connector: `backend/app/services/ingestion/epo_ops.py` |

**Verified live (2026-09-22)** with the project's consumer key/secret:

| Check | Observed |
|---|---|
| Token request (Basic key:secret, `grant_type=client_credentials`) | **200**, `token_type: Bearer`, `expires_in: 1199`, `api_product_list: ["ops-prod"]` |
| CQL search `ti="lithium ion battery"`, `Range=1-3` | **200**, `total-result-count=59025`, `publications-count=3` |
| Enrichment `biblio,abstract` for `EP.4807797.A1` | **200**, 21,009 bytes |
| Throttling header | `x-throttling-control: overloaded (images=green:50, inpadoc=green:30, other=green:1000, retrieval=green:50, search=green:5)` |
| Invalid CQL | **400** with `<fault><code>CLIENT.CQLSyntax</code><message>…</message></fault>` |

### The two-call shape is the important discovery

**An OPS search response contains no title and no abstract.** It returns only
publication references:

```xml
<ops:biblio-search total-result-count="59025" publications-count="3">
  <ops:search-result>
    <ops:publication-reference system="ops.epo.org" family-id="98981463">
      <document-id document-id-type="docdb">
        <country>EP</country><doc-number>4807797</doc-number><kind>A1</kind>
      </document-id>
    </ops:publication-reference>
  </ops:search-result>
</ops:biblio-search>
```

Everything a document row needs (title, abstract, applicants, inventors,
classifications, date) comes from the second call, verified on the wire:

| Value | Exact XML path |
|---|---|
| Identity | `exchange-document[@country][@doc-number][@kind][@family-id]` |
| Title | `invention-title` (with `lang`; real records carried **de, fr and en**) |
| Abstract | `abstract[@lang]` → paragraph children |
| Applicants | `applicant-name/name` |
| Inventors | `inventor-name/name` |
| Publication date | `publication-reference/document-id[@document-id-type='docdb']/date` → **`20260916`** |
| Classifications | `classifications-ipcr/classification-ipcr/text` |

So **a run of N records costs `1 + N` API calls.** That is stated in the
connector docstring, in the source's registry `note`, and it is why the default
`EPO_OPS_PAGE_SIZE` is 25 rather than 100.

### Behaviour rules

* **The token is cached** for its ~20-minute lifetime (minus a 60 s safety
  margin), so one run makes one token request — not one per record.
* **English is preferred, never assumed.** Real records return the title in
  several languages; the mapper picks `lang="en"` and, when only a non-English
  title exists, keeps the source's own wording and records a note saying so.
* **A record with no title is refused**, not stored titleless and not given a
  fabricated title — `map_record` raises a permanent error naming the docdb id.
* **Parse from bytes, not `Response.text`.** OPS declares UTF-8 in the XML prolog
  while the HTTP charset header is unreliable; decoding via `.text` turned
  `MATÉRIAU` into `MAT?RIAU` during verification.
* **404 is overloaded**: on search it is OPS's documented "empty result set for
  the supplied query" (an empty page, not an error); on a publication it means
  the document is not in OPS, which is recorded as `unavailable` and refused at
  map time.
* **XML faults are parsed**, so a rejected query reports `CLIENT.CQLSyntax`
  instead of a generic 400.
* **Fair use:** the account is a non-paying user, so the connector floors its
  request interval at 1.0 s and treats 429 as retryable. OPS data may be used in
  a product but may not be redistributed *as such* — the platform stores
  metadata plus a link, never bulk raw downloads. Attribution is stored on every
  record.

### Query form (CQL)

```text
(ti="lithium ion battery" or ab="lithium ion battery") and pn=EP
```

The `ti=`/`ab=` title-or-abstract form and the `pn=` publication-number prefix
are the documented CQL constructs. Live-verified on 2026-09-22: the plain
`ti="…"` form, the search/enrichment endpoints, the fault shape and the
throttling header. **The combined `or`/`and pn=` expression could not be
re-verified live** because DNS resolution for `ops.epo.org` failed after the
first probes (an unresolved network fault: `getaddrinfo` failed for every host,
including Cloudflare, at that moment). If the expression is rejected, the run
fails with a clear permanent `CLIENT.CQLSyntax` error rather than returning
silently wrong data.

---

## Explicit non-sources (not integrated)

- PATENTSCOPE / patent registers: the interface terms must be reviewed before automated
  retrieval. No scraping without confirming permission.
- GSI / IBM reports: no confirmed machine-readable API. Treated as manual/CSV import only.
