# Indore Restaurant Recommender System

A Data Analyst portfolio project connecting data cleaning, exploratory analysis and interactive reporting with an explainable restaurant discovery application.

[Live application](https://restaurant-recommender-system.vercel.app/) · [Python notebook](publication/Restaurant-recommendation-system-indore.public.ipynb) · [File guide and workflow](docs/RECOMMENDATION-METHODOLOGY.md) · [Reproduction instructions](docs/REPRODUCTION.md)

The website uses the cleaned, validated historical restaurant dataset, with no synthetic preview records. Choose a locality, one cuisine and an optional minimum rating to see up to three matching restaurants.

## Project overview

The analytical work addresses repeated listings, missing and conflicting attributes, provisional restaurant identities and overlapping cuisines. Preparation preserves source lineage; EDA examines locality/cuisine coverage, recorded ratings, listed prices, their association and transparent shortlists. Separate Power BI and PowerPoint deliverables carry the methodology into reporting.

Historical listings do not establish current availability, verified physical identity, demand or causal relationships.

## Recommendation rules

1. Match the selected locality and one individual cuisine exactly.
2. Exclude candidates with unresolved ratings or cuisines; apply an inclusive minimum rating when selected.
3. Sort recorded rating descending, then full candidate ID ascending.
4. Return at most three unique candidates and distinguish the displayed count from all eligible matches.

Cost is display-only. All canonical costs are Indian Rupees (INR), as confirmed by the owner, and display as ₹1,500 or ₹1,100. Amounts are not converted or divided. When no eligible recommendations exist, a separate reference section shows up to three exact locality/cuisine matches, with recorded rating, INR cost and the reason each is ineligible. Missing or unusable values display as "Not available". These cards do not count as recommendations; the service does not broaden filters or invent filler records. All displayed ratings are historical recorded values. See the [complete workflow and file guide](docs/RECOMMENDATION-METHODOLOGY.md).

## Technology stack

| Area | Tools |
| --- | --- |
| Preparation and EDA | Python, pandas, NumPy, Matplotlib, seaborn, Jupyter |
| Reporting | Power BI, Power Query, DAX, editable PowerPoint |
| Application | Flask, HTML, CSS, JavaScript, Formspree |
| Delivery | Git, GitHub, existing Vercel project |

## Analytical deliverables

| Deliverable | Available in the public repository |
| --- | --- |
| Ten-question Python EDA | [Editable output-free notebook](publication/Restaurant-recommendation-system-indore.public.ipynb): code, questions, methodology and limitations |
| Preparation and validation | [Preparation](scripts/prepare_dataset.py), [independent validation](scripts/validate_dataset.py) and [fixture tests](scripts/tests/test_dataset.py) |
| Reproduction | [Pinned analytical environment](requirements-analysis.txt), [notebook runner](scripts/run_eda.py) and [input requirements](docs/REPRODUCTION.md) |
| Recommendation rules | [Live workflow and file guide](docs/RECOMMENDATION-METHODOLOGY.md) |
| Full findings, Power BI and PowerPoint | Preserved locally; complete outputs and editable native files are outside the public publication scope |

The analytical top-ten report includes genuine cutoff ties. That reporting policy is separate from the website's three-result limit. Published records do not automatically clear all original inputs, analytical outputs or native deliverables for redistribution.

## Application screenshot

![Restaurant discovery interface with generated artwork and an empty selection form](docs/screenshots/home.png)

A genuine local desktop capture of the approved interface and owner-confirmed generated artwork, before final image optimization. It contains no restaurant results or analytical metrics and is not a new production-verification screenshot. Data-bearing screenshots remain local.

## Run locally

Use Python 3.12. Preserve the dataset's exact line endings when cloning:

```powershell
git clone --config core.autocrlf=false https://github.com/TUSHAR-KHARE/Restaurant-recommender-system.git
cd Restaurant-recommender-system
py -3.12 -m venv .venv-local
.\.venv-local\Scripts\python.exe -m pip install -r requirements.txt
.\.venv-local\Scripts\python.exe -B start_server.py
```

Open **http://127.0.0.1:5000**. Flask is required; **VS Code Go Live / Live Server is unsupported** because it does not run the APIs. Serving installs seven pinned packages. Analysis has a separate environment and is not installed in production. Node/npm is optional for copying the CSS source to its served file.

The application reads `data/processed/restaurants_v1.csv` and checks its accepted integrity fingerprint. Do not edit or reformat that file to make a failed check pass. Records are displayed through the API; the application does not expose a direct CSV download route. See [analytical setup and required private inputs](docs/REPRODUCTION.md).

## Repository and publication boundary

The repository contains application code, four generated image assets, the canonical runtime CSV, the output-free notebook, methodology and reproduction sources. Original inputs, private lineage/conflict metadata, complete output-bearing analysis, native dashboards/decks, audits, backups, environments, caches and private configuration remain local. Ignoring these files does not erase older Git history.

Main pushes automatically trigger production deployment through the existing Vercel project. The existing source/data access controls, permanent domain and contributor history are retained. Review changes before pushing. Vendor notices remain in [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).

## Dataset acknowledgment and permission

The original notebook records the Kaggle input `restaurant-recommendation-system-indore` (dataset ID **6930492**, source/version ID **11115312**), described in the project as historical Zomato restaurant listings for Indore. We acknowledge that recorded source and the contributors who prepared the project. The original collector/uploader has not been independently verified; this reference does not establish an independently verified source license.

**Permission basis: owner confirmation.** The owner reports obtaining rights-holder permission for public hosting, API display and GitHub redistribution of the modified dataset for this **educational, non-commercial portfolio**, with no additional attribution requirements or restrictions. The rights-holder correspondence/license has not been independently reviewed. This is project-specific owner-reported permission, not an independently verified license or an unrestricted reuse grant for third parties.

## Contributors

Original team credits: **Anup Moyal, Govind Kumar, Sourabh Kumar, Tushar Khare and Nishit Kumar**. Existing acknowledgments and links remain in [Meet the Team](meetourteam.html). The owner confirmed permission to publish the reviewed collaborative source; that confirmation is separate from dataset permissions.
