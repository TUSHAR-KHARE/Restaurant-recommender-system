"""Immutable candidate views using the accepted Phase 3B attribute rules."""
import csv
import hashlib
import io
import math
import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType

CANONICAL_PATH = Path(__file__).resolve().parent / 'data/processed/restaurants_v1.csv'
CANONICAL_SHA256 = '0aa90fe1c63242f6bfd7578858fe1bbb7abb9a0665cb3ca2bb1039e998252a54'
FIELDS = ('observation_id', 'candidate_entity_id', 'restaurant_name', 'locality',
          'cuisines', 'avg_cost_for_two', 'aggregate_rating', 'conflict_flag', 'source_record_count')


class CatalogUnavailable(Exception):
    """Canonical input cannot be safely used."""


def cuisine_key(value):
    if not isinstance(value, str) or not value.strip():
        return None
    tokens = [unicodedata.normalize('NFC', t).strip().casefold() for t in value.split(',')]
    return tuple(sorted(set(tokens))) if all(tokens) else None


def scalar_status(values, price=False):
    try:
        numbers = [float(v) for v in values]
    except (ValueError, TypeError):
        return None, 'invalid_or_missing'
    if not all(math.isfinite(v) and (v > 0 if price else 0 <= v <= 5) for v in numbers):
        return None, 'invalid_or_missing'
    unique = set(numbers)
    return (numbers[0], 'eligible') if len(unique) == 1 else (None, 'conflicting')


@dataclass(frozen=True)
class Candidate:
    candidate_entity_id: str
    name: str
    locality: str
    cuisine_tokens: tuple
    cuisines: tuple
    rating: float | None
    rating_status: str
    cost: float | None
    cost_status: str
    cuisine_status: str


@dataclass(frozen=True)
class Catalog:
    candidates: tuple
    localities: tuple
    tokens: tuple
    cuisine_labels: object
    observation_count: int

    @classmethod
    def from_rows(cls, rows):
        """Pure consolidation; also usable with isolated test fixtures."""
        groups, observations, labels = defaultdict(list), set(), defaultdict(set)
        for row in rows:
            if set(row) != set(FIELDS) or any(row[k] is None for k in FIELDS):
                raise CatalogUnavailable('Invalid schema')
            oid, cid = row['observation_id'], row['candidate_entity_id']
            if (not re.fullmatch(r'obs_[0-9a-f]{64}', oid)
                    or not re.fullmatch(r'ent_[0-9a-f]{64}', cid) or oid in observations):
                raise CatalogUnavailable('Invalid or repeated identifier')
            if not row['restaurant_name'].strip() or not row['locality'].strip():
                raise CatalogUnavailable('Missing identity')
            if row['conflict_flag'] not in {'true', 'false'} or not row['source_record_count'].isdigit() or int(row['source_record_count']) < 1:
                raise CatalogUnavailable('Invalid lineage')
            observations.add(oid)
            groups[cid].append(row)
            if cuisine_key(row['cuisines']) is not None:
                for label in row['cuisines'].split(','):
                    label = unicodedata.normalize('NFC', label).strip()
                    labels[label.casefold()].add(label)
        display = {key: sorted(values)[0] for key, values in labels.items()}
        candidates = []
        for cid, group in sorted(groups.items()):
            names = {r['restaurant_name'] for r in group}
            localities = {r['locality'] for r in group}
            if len(names) != 1 or len(localities) != 1:
                raise CatalogUnavailable('Ambiguous candidate identity')
            rating, rs = scalar_status([r['aggregate_rating'] for r in group])
            cost, ps = scalar_status([r['avg_cost_for_two'] for r in group], price=True)
            keys = [cuisine_key(r['cuisines']) for r in group]
            cs = 'invalid_or_missing' if None in keys else 'eligible' if len(set(keys)) == 1 else 'conflicting'
            tokens = keys[0] if cs == 'eligible' else ()
            candidates.append(Candidate(cid, next(iter(names)), next(iter(localities)), tokens,
                                        tuple(display[t] for t in tokens), rating, rs, cost, ps, cs))
        eligible = [c for c in candidates if c.rating_status == c.cuisine_status == 'eligible']
        return cls(tuple(candidates), tuple(sorted({c.locality for c in eligible})),
                   tuple(sorted({t for c in eligible for t in c.cuisine_tokens})),
                   MappingProxyType(display), len(observations))


def load_catalog(path=CANONICAL_PATH):
    """Verify the same bytes that are parsed; never load raw CSV, Excel or pickle."""
    try:
        data = Path(path).read_bytes()
        if hashlib.sha256(data).hexdigest() != CANONICAL_SHA256:
            raise CatalogUnavailable('Canonical fingerprint mismatch')
        reader = csv.DictReader(io.StringIO(data.decode('utf-8')))
        if tuple(reader.fieldnames or ()) != FIELDS:
            raise CatalogUnavailable('Invalid schema')
        catalog = Catalog.from_rows(reader)
        if catalog.observation_count != 929 or len(catalog.candidates) != 916:
            raise CatalogUnavailable('Invalid canonical population')
        return catalog
    except (OSError, UnicodeError, ValueError, csv.Error) as exc:
        raise CatalogUnavailable('Canonical data unavailable') from exc
