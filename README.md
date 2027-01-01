# Indore Restaurant Recommender System

A Data Analyst portfolio project connecting data cleaning, exploratory analysis and interactive reporting with an explainable restaurant discovery application.

[Live application](https://restaurant-recommender-system.vercel.app/) · [Analytical notebook](publication/Restaurant-recommendation-system-indore.public.ipynb) · [Recommendation methodology](docs/RECOMMENDATION-METHODOLOGY.md) · [Reproduction guide](docs/REPRODUCTION.md)

**Release:** the application uses the accepted historical canonical restaurant dataset, with no synthetic preview records. The owner has confirmed rights-holder permission for this educational, non-commercial portfolio, including public hosting, API display and GitHub redistribution.

## Project overview

The work covers repeated listings, missing and conflicting attributes, provisional restaurant identities and overlapping cuisines. Python preparation preserves source lineage and validates the accepted data. EDA examines locality/cuisine coverage, recorded ratings, listed prices, their association and transparent shortlists. Independent Power BI and PowerPoint deliverables carry the methodology into reporting.

The website supports searchable locality and cuisine choices, an optional minimum rating and up to three recommendations. Results use observed ratings rather than an unverified prediction score.

## Technology stack

| Area | Tools |
| --- | --- |
| Preparation and EDA | Python, pandas, NumPy, Matplotlib, seaborn, Jupyter |
| Offline model evaluation | scikit-learn; separate from serving |
| Reporting | Power BI, Power Query, DAX, editable PowerPoint |
| Application | Flask, HTML, CSS, JavaScript, Formspree |
| Delivery | Git, GitHub, existing Vercel project |

## Analytical deliverables

| Deliverable | Portfolio availability |
| --- | --- |
| Ten-question Python EDA | [Editable notebook](publication/Restaurant-recommendation-system-indore.public.ipynb) with code, questions and limitations; uncleared results withheld |
| Data preparation and validation | [Preparation](scripts/prepare_dataset.py), [validation](scripts/validate_dataset.py) and [portable checks](scripts/tests/test_dataset.py) |
| Analytical reproduction | [Pinned environment](requirements-analysis.txt), [notebook runner](scripts/run_eda.py) and [instructions](docs/REPRODUCTION.md) |
| Recommendation and offline ML | [Serving methodology](docs/RECOMMENDATION-METHODOLOGY.md), [offline methodology](docs/OFFLINE-KNN-METHODOLOGY.md) and [evaluation script](scripts/evaluate_knn.py) |
| Full notebook, Power BI and PowerPoint | Complete local deliverables preserved; record-bearing outputs and editable native files withheld from this publication proposal |

Historical listings do not establish current availability, verified physical identity, demand or causal relationships. Aggregated results and screenshots are not assumed to have automatic redistribution permission.

## Recommendation methodology

1. Match the selected locality and individual cuisine exactly.
2. Exclude candidates with unresolved ratings or cuisines; apply an inclusive minimum recorded rating when requested.
3. Sort by recorded rating descending, then accepted candidate ID ascending.
4. Display at most three unique candidates and distinguish displayed results from total eligible matches.

Price is displayed when usable and never filters or ranks. Offline rating-prediction evaluation is separate and does not establish recommendation relevance. Analytical ranking retains cutoff ties independently of the website's three-result limit.

## Application screenshot

![Restaurant discovery interface with generated artwork and an empty selection form](docs/screenshots/home.png)

Existing genuine local desktop capture showing the approved interface and owner-confirmed generated artwork. No restaurant results or analytical metrics are shown. It predates the final image optimization and is not evidence that the live site uses canonical data. Data-bearing results/dashboard screenshots remain withheld.

## Run locally

Use Python 3.12 and authorized local inputs:

```powershell
py -3.12 -m venv .venv-local
.\.venv-local\Scripts\python.exe -m pip install -r requirements.txt
.\.venv-local\Scripts\python.exe -B start_server.py
```

Open **http://127.0.0.1:5000**. Flask is required; **VS Code Go Live / Live Server is unsupported**. Root requirements contain only the seven serving pins. The separate analytical environment has its own lock and is not installed in production.

Recommendations use `data/processed/restaurants_v1.csv`, included unchanged and checked against the loader's accepted integrity fingerprint. The application exposes results through its APIs and does not provide a public CSV download route. See [required inputs and analytical execution](docs/REPRODUCTION.md); no temporary audit directory is needed.

## Repository and publication notes

Application code, four generated production image assets, the accepted canonical runtime CSV, the output-free notebook, methodology and reproducibility sources are included. Original source inputs, lineage/conflict metadata, complete output-bearing analysis, native dashboards/decks, audits, backups, recovery files, environments, caches and private configuration remain outside the proposed publication. The project-specific permission below covers the modified runtime dataset and its public application display. Full analytical outputs and native deliverables remain withheld under the separate publication boundary. No unrestricted downstream dataset license is asserted.

Main pushes automatically trigger production deployment through the existing Vercel project. The canonical data upload/function-bundle configuration is retained so recommendations remain functional. The existing project/domain and Git history are retained. No project-wide dataset or source license is invented; vendor notices remain in [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).

## Dataset acknowledgment and permission

The original project notebook identifies its input as the Kaggle `restaurant-recommendation-system-indore` dataset (dataset ID **6930492**, source/version ID **11115312**), containing historical Zomato restaurant listings for Indore. The original collector/uploader has not been independently verified. We acknowledge that original dataset source and the project contributors who prepared this analysis.

The project owner confirms obtaining rights-holder permission to host the modified dataset publicly, display it through an API and redistribute it on GitHub for this **educational, non-commercial portfolio**. The owner confirms that no additional attribution requirements or restrictions were imposed. This records the owner-reported project permission and does not assert a blanket reuse license for third parties.

## Contributors

Original team credits: **Anup Moyal, Govind Kumar, Sourabh Kumar, Tushar Khare and Nishit Kumar**. Existing acknowledgements and links remain in [Meet the Team](meetourteam.html). The owner confirmed permission to publish the reviewed collaborative source; this does not grant rights to third-party data or derivatives.
