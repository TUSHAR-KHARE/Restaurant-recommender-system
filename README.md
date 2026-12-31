# Phase 5C synthetic protected preview

This branch is for a protected nonproduction Vercel preview. All eight restaurant records are invented test fixtures. It contains no canonical restaurant CSV. The catalog retains exact-byte and population checks, bound only in this isolated branch to the synthetic fixture. Main and accepted local analytical artifacts are unchanged. Do not merge or promote this preview branch.

# Indore Restaurant Recommender System

Source code for a historical restaurant discovery project. The approved interface has searchable locality and individual-cuisine selections, optional minimum rating, up to three eligible results, and a Formspree Contact form. Existing contributor acknowledgements remain in Meet the Team.

**This is a conditional publication candidate; the canonical data required for recommendations is withheld.** The proposal includes four owner-confirmed generated production images. Restaurant records, executed outputs, the complete notebook, PBIX and presentation remain withheld. The homepage retains source-derived coverage figures requiring a publication decision. Dataset and derived-artifact rights, collaborative source release authority and existing Git-history exposure remain unresolved. The owner manually approved the updated website appearance; this is separate from automated browser verification.

## Production installation and local launch

Use Python 3.12 (local qualification used Windows x64 CPython 3.12.10), from the project root:

```powershell
py -3.12 -m venv .venv-local
.\.venv-local\Scripts\python.exe -m pip install -r requirements.txt
.\.venv-local\Scripts\python.exe -B start_server.py
```

Open **http://127.0.0.1:5000**. Flask is required. **VS Code Go Live / Live Server and opening HTML directly are unsupported** because they do not provide the Flask APIs. The default requirements include only the seven pinned serving packages in `requirements-serve.txt`; no analytical library or model is loaded by serving.

Recommendations require the separately authorized `data/processed/restaurants_v1.csv` matching the integrity checks in `candidate_catalog.py`. Without it, readiness/options/recommendations truthfully return unavailable while home, Team and liveness remain accessible. The four production image assets are `Image/BG 4-generated.jpg`, `Image/About-generated.jpg`, `Image/Restaurant logo.png` and `Image/favicon-symbol.png`. The owner confirms the two source photos and logo were generated through ChatGPT; the two photos are quality-92 JPEG derivatives, and the favicon is derived from the generated logo. They are included in the functional deployment proposal and remain subject to final publication review. Original generated photo PNGs are preserved locally. Dataset IDs represent provisional candidates, not verified physical outlets.

For CSS edits, update `input.css`, then run `npm.cmd run build:css`. It copies the readable stylesheet to `output.css` using Node's standard library, without npm dependencies. No Node build is needed to serve the already prepared CSS. The approved red, white and black design is preserved. See [third-party notices](THIRD-PARTY-NOTICES.md); they do not license the dataset or collaborative project.

## Separate analytical environment

The standalone `requirements-analysis.txt` pins 106 distributions, including processing, plotting, scikit-learn and Jupyter. Use **Windows x64 Python 3.12.10**, the freshly qualified analytical platform; verify `py -3.12 --version` first. Other operating systems/versions are not covered by that installation evidence. NumPy 2.2.6 matches the accepted numerical environment; the retained private legacy snapshot is not an installation specification. Do not install analytical packages into `.venv-local` or production.

```powershell
py -3.12 -m venv .venv-analysis
.\.venv-analysis\Scripts\python.exe -m pip install -r requirements-analysis.txt
.\.venv-analysis\Scripts\python.exe -m pip check
```

Version pins do not pin interpreter binaries or enforce wheel hashes; package-index access is needed for installation. The original analytical qualification records Python 3.11.9; the new 3.12.10 qualification reproduced the accepted results without changing findings. Those measured results remain local.

### Notebook inputs and execution

The complete analysis requires authorized local copies of:

- `data/processed/restaurants_v1.csv` (accepted UTF-8 canonical data and full identifiers).
- `data/metadata/dataset_manifest.json` (source/canonical fingerprint assertions).
- `data/metadata/source_lineage.json` (source-row reconciliation).
- `data/metadata/conflicts.json` (accepted attribute conflicts).
- `zomato_indore.csv` (original CP1252 source, needed for the historical ranking/RRS-030 diagnostic).

The accepted XLSX deletion remains intentional; Excel is not required. No preparation policy or credential is needed to execute accepted inputs. Exact regeneration additionally requires the privately held policy JSON whose schema is documented by `load_policy` in `scripts/prepare_dataset.py`. Do not invent policy values, substitute a similarly named dataset or overwrite accepted inputs. Preparation/validation scripts use the standard library; canonical regeneration under 3.12 is not newly qualified.

With separately authorized access to the complete local notebook at its original root filename:

```powershell
.\.venv-analysis\Scripts\python.exe -B scripts/run_eda.py --output analysis-output/eda-executed.ipynb
.\.venv-analysis\Scripts\python.exe -m notebook analysis-output/eda-executed.ipynb
```

The runner binds the correct analytical kernel, executes a copy, exports private comparison evidence and refuses overwrites. It needs the complete notebook, which is intentionally absent from this proposed public tree. It does not overwrite the original or rely on audit directories.

Alternatively, with the same authorized data, copy the [output-free notebook candidate](publication/Restaurant-recommendation-system-indore.public.ipynb) to `analysis-output/` and edit/execute that copy in Jupyter:

```powershell
New-Item -ItemType Directory -Path analysis-output -Force
Copy-Item publication/Restaurant-recommendation-system-indore.public.ipynb analysis-output/eda-public-local.ipynb
.\.venv-analysis\Scripts\python.exe -m notebook analysis-output/eda-public-local.ipynb
```

Choose the analytical environment's Python kernel, then Restart Kernel and Run All Cells. The candidate retains all ten questions, code, methodology and limitations while withholding results, attachments and execution metadata. Generated outputs may contain restaurant records and are **not automatically cleared for publication**. Keep them under ignored `analysis-output/`; never execute and re-save the publication candidate in place.

### Offline KNN evaluation

```powershell
.\.venv-analysis\Scripts\python.exe -B scripts/evaluate_knn.py --output-dir analysis-output/knn
```

This requires the authorized canonical CSV and writes to a new private output directory. It reproduces the accepted candidate-disjoint evaluation and exact repeat, conservative name-grouped sensitivity and individual-cuisine query evaluation, with training-only preprocessing, fixed seed and one thread. It does not load the original pickle, save a new production model or change recommendation ranking. Metrics, folds and identifiers in the two generated JSON files remain local. [Offline methodology](docs/OFFLINE-KNN-METHODOLOGY.md) distinguishes historical rating prediction from unverified recommendation relevance.

## Recommendation methodology, Contact and team

Exact locality and individual-cuisine membership plus an optional inclusive minimum select eligible candidates; order recorded rating descending then accepted ID ascending; return at most three unique IDs. Cost is displayed only when eligible and never filters/ranks. Unresolved ratings are excluded; values are not fabricated or averaged away. Analytical ranking separately includes cutoff ties. See [recommendation methodology](docs/RECOMMENDATION-METHODOLOGY.md). Historical prices/currency, current availability, collection dates and physical identity remain limited.

Contact posts Name, Email, Subject and Message directly to the owner-approved separate restaurant Formspree form at **https://formspree.io/f/xzegonqv**. Its public endpoint is not a private credential. The field `email` supplies visitor Reply-To. No SDK, private key, backend email route or extra serving package is required. Owner-confirmed acceptance covers website submission, dashboard entry, inbox delivery and correct Reply-To. No additional real message was sent for publication preparation. Future production-origin/domain/spam settings remain an owner-controlled deployment check.

Existing contributor acknowledgements are preserved without contribution percentages or sole-authorship claims. No new project-wide license is imposed; third-party package notices do not grant collaborative source, dataset or image rights.

## Tests and hosting limitations

Portable data-preparation/configuration fixture tests are available through:

```powershell
.\.venv-local\Scripts\python.exe -B -m unittest discover -s scripts/tests -p test_dataset.py
```

Accepted local website, analytical and Contact evidence is reused. The full backend/reference-parity suite needs private data and analytical evidence and is intentionally withheld, not weakened. An absent private suite is not a passing public CI run. Dependency consistency and targeted source review are not security certification.

Retain the existing GitHub repository and existing **https://restaurant-recommender-system.vercel.app/** project URL. That legacy URL does not mean these local changes are deployed. Vercel is the primary host. The proposed `.python-version` selects managed Python 3.12; `vercel.json` selects Flask and limits function content; `.vercelignore` limits CLI uploads. Only the seven-package production requirements belong in deployment. The 106 analytical pins, notebooks, audits, caches, environments and private configuration stay out of the runtime bundle. Current account settings and actual Linux/Vercel build behavior still require separately approved verification.

Pushing to a Vercel-connected branch can trigger an automatic deployment, including previews. Explicit approval must cover rights, history exposure and deployment effects. The four required generated images are included in this proposal; a complete recommendation service additionally requires the cleared canonical CSV. Never upload the full local workspace. Keep the duplicate Restaurant Recommender Render service until successful Vercel verification and separate retirement approval. Handle the duplicate portfolio Vercel project separately after Netlify verification.
