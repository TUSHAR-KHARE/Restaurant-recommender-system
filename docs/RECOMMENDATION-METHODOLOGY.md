# Application workflow and recommendation methodology

The live website is a small filtering and sorting application over historical data.

## Application workflow

1. **Prepare the data separately.** Offline scripts create the accepted cleaned dataset and lineage. They do not run when someone opens the website.
2. **Load it when Flask starts.** `load_catalog()` checks exact CSV bytes, columns, identifiers and expected population. If those checks fail, APIs report unavailable rather than silently using raw data or sample records.
3. **Build the catalog.** `Catalog.from_rows()` groups observations using their existing candidate IDs. It keeps agreeing identity attributes and marks rating, cuisine and cost independently as usable, missing/invalid or conflicting. A candidate ID is not proof of one physical outlet.
4. **Populate the form.** `GET /recommendation-options` supplies supported localities and individual cuisines. Selecting a locality refreshes its cuisine options. The browser cancels obsolete requests so an older response cannot replace a newer selection.
5. **Submit a choice.** The visitor chooses locality, one cuisine and optionally a minimum rating. `script.js` posts these values as JSON to `/recommend`; it does not send a budget or a requested result count.
6. **Validate and filter.** Flask checks the request and calls `recommend()`. Candidates must match the exact locality and cuisine, have eligible rating/cuisine attributes, and meet the inclusive rating threshold if present. Missing/conflicting cost affects display only.
7. **Order and return.** Sort recorded rating descending, break ties by full candidate ID ascending, count all matches and return at most three unique candidates. The eligible list remains empty when none qualify. In that case, return up to three separate locality/cuisine reference matches with their rating/cost and exclusion reason; order these by candidate ID, not by recommendation rank.
8. **Display safely.** The browser checks the response, preserves its order, creates cards using `textContent`, and says how many candidates are displayed out of all matches. Ratings are recorded historical values. Contact submission is a separate browser-to-Formspree path.

```mermaid
flowchart LR
    CSV["Validated CSV"] --> Catalog["Load and check catalog"]
    Browser["Website form"] -->|"Selections"| Flask["Flask API"]
    Flask --> Rules["Filter and sort"]
    Catalog --> Rules
    Rules -->|"Up to 3 plus total matches"| Flask
    Flask -->|"JSON response"| Browser
```

## Functions worth explaining in an interview

| Function or component | Plain-language role |
| --- | --- |
| `load_catalog()` | Checks and reads the accepted data; never retrains anything. |
| `Catalog.from_rows()` | Combines observations under supplied candidate IDs and evaluates attribute agreement. |
| `scalar_status()` / `cuisine_key()` | Check numeric agreement and normalize individual cuisine membership. |
| `validate_request()` | Reject missing, invalid or unexpected form/API fields. |
| `options()` | Supplies allowed selector choices, optionally for one locality. |
| `recommend()` | Applies the stated filters and returns the first three in a deterministic order. |
| `SearchSelect` / `loadOptions()` in JavaScript | Make the accessible searchable selectors and fetch their current choices. |
| `validResponse()` / `render()` | Check returned data and display actual restaurant cards safely. |

`candidate_entity_id` identifies a provisional dataset candidate; `observation_id` identifies a cleaned observation. `total_matches` counts all eligible candidates; `restaurants` contains only the displayed subset. `matching_restaurants` is a separate reference-only list returned only when there are no eligible recommendations. It never changes `restaurants`, `total_matches`, eligibility or ranking. Reference cards require the same exact locality and usable cuisine membership; missing/conflicting ratings or a rating below the chosen minimum explain ineligibility. A missing/conflicting cost alone never excludes a recommendation. There is no broader-locality or different-cuisine substitution.

## Metric and eligibility rules

The owner confirms all canonical cost amounts are **Indian Rupees (INR)**. The API returns numeric costs unchanged with `cost_units: "INR"`; the browser applies Indian currency grouping, for example ₹1,500. There is no conversion, division, price filter or price ordering. The sole general website price notice is: "Based on historical restaurant data. Current details and prices may vary."

- Recorded ratings must be finite, within the accepted range and agree across a candidate's observations. Missing/invalid/conflicting ratings are excluded, including with Any rating.
- Cuisine token sets must agree after the accepted normalization. Matching one cuisine checks membership in that set, not a substring of the whole comma-separated string.
- A usable cost is positive, finite and agreeing. Otherwise display it as "Not available"; do not average conflicting costs, filter by price or rank on price.
- No minimum rating means no numerical cutoff. A supplied minimum is inclusive. Unknown selections, boolean/numeric-string ratings and unapproved fields such as budget/sort/limit are rejected.
- Website ties are capped at three using candidate ID. The analytical top-ten report has a separate cutoff-tie-inclusive policy.
- There is no fallback to broader localities, invented restaurants, a duplicate filler card.

## Security and service boundaries

Only explicit page, script, stylesheet and four-image routes publish files. CSVs, Python source, configuration and private analytical files are not direct application downloads. Intended public GitHub source/data distribution is a separate permission boundary. JSON errors avoid leaking tracebacks. Requests are size-limited, and data strings use safe text rendering.

Catalog readiness is separate from process liveness. `/live` means Flask is alive; `/health` also checks that the accepted catalog is available. The separate Power BI/PowerPoint deliverables open independently of this website. The serving process has no writeable database or background data-processing job.

## File guide

The table covers every file in the current 33-file public tree. Local audit folders, environments, original inputs, full notebook, native analytical files are deliberately outside it.

| File | Purpose |
| --- | --- |
| `app.py` | Flask entry point: page/API routes, input/error handling, health checks and the explicit public-file allowlist. |
| `candidate_catalog.py` | Reads and checks the canonical CSV, groups observations by candidate ID, and records rating/cuisine/cost eligibility. |
| `recommendation_service.py` | Pure validation, option generation, exact filtering, rating/ID ordering and the three-result limit. |
| `start_server.py` | Starts the local Flask server without installing packages or training a model. |
| `data/processed/restaurants_v1.csv` | The accepted historical runtime dataset. Keep its bytes and identifiers unchanged. |
| `index.html` | Home, recommendation form, About and Contact page structure. |
| `meetourteam.html` | Team page with existing contributor credits. |
| `script.js` | Navigation, searchable selectors, API calls, stale-request protection, safe card rendering and Formspree submission. |
| `input.css` | Editable CSS source, including retained generated utility rules and custom styles. |
| `output.css` | CSS served by Flask; currently identical to input.css. |
| `Image/BG 4-generated.jpg` | Generated homepage background. |
| `Image/About-generated.jpg` | Generated About-section photograph. |
| `Image/Restaurant logo.png` | Generated navbar logo on both pages. |
| `Image/favicon-symbol.png` | Symbol-only favicon derived from the generated logo. |
| `requirements.txt` | Flat seven-package production install list; kept identical to the serving lock for deployment discovery. |
| `requirements-serve.txt` | The same seven serving pins, explicitly naming the serving environment. |
| `requirements-analysis.txt` | Separate 102-package processing/visualization/Jupyter environment. |
| `.python-version` | Selects Python 3.12 for supported deployment tooling. |
| `vercel.json` | Declares Flask and the runtime bundle includes/exclusions. Not a public file-serving route. |
| `.vercelignore` | Limits uploads to reviewed runtime sources, one canonical CSV and four image assets. |
| `.gitignore` | Keeps new private/generated files out of ordinary Git additions; does not remove already tracked files/history. |
| `package.json` | Optional build:css command copies input.css to output.css; no frontend framework or npm dependency is required. |
| `package-lock.json` | Lock metadata for that optional npm command; no installed frontend packages are needed. |
| `scripts/prepare_dataset.py` | Offline source cleaning and lineage output; requires the original input and explicit private policy. |
| `scripts/validate_dataset.py` | Independently reconstructs and checks preparation from original input/private policy. |
| `scripts/tests/test_dataset.py` | Temporary synthetic edge fixtures for preparation/validation; never production restaurant records. |
| `scripts/run_eda.py` | Runs a temporary copy of the complete local notebook; preserves the original and exports private references. |
| `publication/Restaurant-recommendation-system-indore.public.ipynb` | Editable ten-question analytical code with uncleared outputs withheld; run a separate private copy. |
| `docs/RECOMMENDATION-METHODOLOGY.md` | This application workflow, function map, ranking rules and file guide. |
| `docs/REPRODUCTION.md` | Serving, notebook, analytical environment and offline-evaluation setup with required inputs. |
| `docs/screenshots/home.png` | Reviewed data-free portfolio screenshot used in README. |
| `README.md` | Portfolio overview, live URL, run instructions, dataset provenance/permission basis and credits. |
| `THIRD-PARTY-NOTICES.md` | Retained Tailwind MIT notice; does not license the dataset or all project material. |

## What to maintain

Keep business rules in `recommendation_service.py`, loading/integrity checks in `candidate_catalog.py`, and HTTP/file access in `app.py`. Their current separation is small enough to explain without adding layers. Preserve the shared API field names and error behavior.

The browser's abort controllers, request-version checks, duplicate-submission guard and response validation prevent genuine stale-result/error problems. They are not redundant API requests or decorative complexity. The two error-response helpers retain their existing route contracts. Generated CSS is not hand-purged in this review.

A 64-character dataset fingerprint is an integrity check, not a license, encryption key or replacement dataset. Preparation deliberately starts new generated artifacts with conservative rights metadata; current release permission in README does not automatically license a future input or all historical artifacts.
