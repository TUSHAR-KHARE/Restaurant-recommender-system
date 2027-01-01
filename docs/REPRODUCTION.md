# Reproduction and authorized inputs

## Website

Use Python 3.12; local qualification used Windows x64 CPython 3.12.10. Install root `requirements.txt` in `.venv-local`, then run `start_server.py` with that environment. It explicitly pins the same seven packages as `requirements-serve.txt`; no analytical imports or saved model are used by serving. Flask provides the APIs, so Go Live and direct-file HTML launch are unsupported.

The accepted canonical CSV is included unchanged at `data/processed/restaurants_v1.csv` in this release. Its SHA-256 must match the integrity constant in `candidate_catalog.py`. Do not substitute the synthetic preview fixture, disable integrity checks or overwrite accepted data. The owner confirms rights-holder permission for public hosting, API display and GitHub redistribution for this educational, non-commercial portfolio, with no additional attribution requirements or restrictions. The README acknowledges the recorded original dataset source; this is project-specific owner-reported permission, not an unrestricted third-party reuse license. The retained deployment allowlist includes exactly this runtime CSV.

The four current `Image/` files are the only application image assets. Their source photos/logo are owner-confirmed ChatGPT generations; the favicon derives from that logo. Images in the private local audit/recovery folders are not application dependencies.

## Analytical environment

Keep analysis separate from serving. The freshly qualified platform is Windows x64 CPython 3.12.10. Other platforms/interpreters have not been newly qualified.

```powershell
py -3.12 -m venv .venv-analysis
.\.venv-analysis\Scripts\python.exe -m pip install -r requirements-analysis.txt
.\.venv-analysis\Scripts\python.exe -m pip check
```

The lock has 106 pins, including NumPy 2.2.6, data processing, visualization, scikit-learn and Jupyter. The original legacy dependency snapshot remains local and is not the installation specification. Package-index access is required to install dependencies; pins are not interpreter or wheel hashes.

### Inputs

Obtain applicable rights and authorized local access to:

- `data/processed/restaurants_v1.csv` — accepted canonical input.
- `data/metadata/dataset_manifest.json` — source/canonical integrity assertions.
- `data/metadata/source_lineage.json` and `conflicts.json` — source reconciliation and accepted conflicts.
- `zomato_indore.csv` — original CP1252 input used for historical diagnostics.

Only the accepted canonical runtime CSV is distributed with this release. The original input and lineage/conflict/manifest metadata remain separately authorized local inputs outside the proposed publication. The XLSX deletion remains intentional; Excel is not required. Preparation-policy values are separately private and required only for exact regeneration using `scripts/prepare_dataset.py`, whose `load_policy` describes the schema. Do not invent missing policy/data values. The original full notebook is retained locally, outside this publication proposal.

### Editable output-free notebook

```powershell
New-Item -ItemType Directory -Path analysis-output -Force
Copy-Item publication/Restaurant-recommendation-system-indore.public.ipynb analysis-output/eda-local.ipynb
.\.venv-analysis\Scripts\python.exe -m notebook analysis-output/eda-local.ipynb
```

Choose the analytical environment's kernel and restart/run the copy with authorized inputs. Keep generated records, findings, tables and images private in ignored `analysis-output/`. Do not execute and re-save the output-free publication notebook in place.

If you have authorized access to the complete original root notebook at its original filename, the retained runner executes a protected copy and refuses overwriting existing outputs:

```powershell
.\.venv-analysis\Scripts\python.exe -B scripts/run_eda.py --output analysis-output/eda-executed.ipynb
```

The runner needs the complete notebook, which is intentionally absent from this release; that dependency is not replaced by fabricated results. Full Power BI/PowerPoint artifacts remain local and retain the accepted analytical references and metric definitions.

### Offline evaluation and portable checks

```powershell
.\.venv-analysis\Scripts\python.exe -B scripts/evaluate_knn.py --output-dir analysis-output/knn
.\.venv-local\Scripts\python.exe -B -m unittest discover -s scripts/tests -p test_dataset.py
```

Evaluation requires the authorized canonical CSV, uses fixed-seed folds and training-only preprocessing, and writes private outputs. It does not train a production recommendation service or modify the accepted findings. The local full backend/reference-parity suite is retained privately because it depends on authorized data and references; its absence here is not a passing public CI claim.

## Deployment boundary

The existing production URL is https://restaurant-recommender-system.vercel.app/. Source selects Flask and Python 3.12, with only serving requirements installed. Vercel preview and main pushes may trigger builds. The owner approved this 35-file runtime/portfolio release and confirmed the stated dataset permissions. Keep subsequent changes within that scope and retain the educational, non-commercial purpose and source acknowledgment.

The retained `.vercelignore` allows the exact canonical CSV plus the reviewed runtime sources and four image assets; docs/screenshots and analytical sources remain outside the upload allowlist. Function packaging explicitly includes the runtime CSV and omits metadata, documentation and private/generated groups. No application environment variable, email key or mailbox password is required. Formspree's existing public endpoint remains unchanged. Provider authentication/bypass material must stay private.
