# Offline KNN methodology

The original persisted model used locality and complete cuisine-string categories with unscaled listed cost. A fixed median input was used without user budget; title-case/category mismatches, repeated rows and weak independent evaluation limited interpretation. Predictions did not determine the historical retrieval order.

The bounded local experiment compared that structural recipe, individual-cuisine representations, appropriately scaled known candidate attributes and training-only simple mean baselines. Candidate-disjoint folds and conservative normalized-name grouping addressed leakage sensitivity. Vocabulary, scaling and imputation were fitted within training folds only; missing attributes were never converted into displayed restaurant facts. Fixed seeds and repeated predictions checked reproducibility.

A separate query-only task used locality plus one individual cuisine without hidden price/budget or full candidate-profile inputs. Rating prediction was evaluated separately from recommendation relevance. No independent relevance labels or interactions established a superior production recommendation method; deterministic observed-rating ordering remains the production policy.

Measured metrics and source-derived rosters remain local while redistribution is unresolved. The portable `scripts/evaluate_knn.py` reproduces the accepted methods using the separate analytical lock and authorized local data; generated results stay under ignored `analysis-output/`. This summary does not claim a new experiment run or publish replacement results. Any future production ML integration requires separate approval.
