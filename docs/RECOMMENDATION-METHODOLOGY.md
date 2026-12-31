# Recommendation methodology

The serving implementation reads a fingerprint-validated canonical CSV, keeps the supplied observation/candidate identifiers, and consolidates each candidate using agreeing identity attributes. It does not infer physical outlet identity or merge names speculatively. Source repetitions remain traceable through separately held lineage.

Attribute status is independent. All recorded ratings must be finite, valid and agree; missing/invalid/conflicting ratings are excluded from production. Cuisine token sets must agree, using the accepted normalization/tokenization. Eligible cost is positive, finite and agreeing, or is returned unavailable rather than averaged. Cost never filters or orders recommendations.

Validate exact canonical locality and one individual cuisine option. An omitted/null minimum imposes no numerical threshold but still requires eligible rating. A supplied finite numeric minimum in the accepted range is inclusive. Unknown input, booleans/numeric strings and unapproved fields such as budget/sort/limit are rejected.

Filter without broadening, order observed rating descending then full candidate ID ascending, and return at most three unique IDs. Fewer/empty results remain genuine; cutoff ties are capped by ID. The analytical notebook has a separate tie-inclusive reporting policy, so its shortlist length need not equal the website limit.

The public browser preserves API order and uses safe text rendering; IDs remain internal, cards have equal visual prominence, and there are no predicted values, ranking numbers or fabricated fillers. Readiness depends on canonical inputs, not an ML artifact. Missing data is an unavailable service state, not an empty-dataset substitute. Responses disclose historical limitations; source currency/current availability/physical identity remain unverified.

Dataset-specific fingerprint and population constants in loader validation are retained as code integrity invariants. They are not replacement records or permission to redistribute the dataset. This document intentionally withholds measured dataset findings and restaurant-level outputs.
