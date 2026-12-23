"""Offline preparation. Requires --config PRIVATE_POLICY.json; no real-data policy is bundled.

Example: python scripts/prepare_dataset.py --input SOURCE.csv --config PRIVATE_POLICY.json --output-root NEW_LOCAL_OUTPUT
See load_policy for the configuration schema. Outputs may contain private source data.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import re
import sys
import tempfile
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE_COLUMNS = ['Unnamed: 0', 'Name', 'Locality', 'Cuisines', 'avg_cost_for_two', 'aggregate_rating']
FIELDS = ['observation_id', 'candidate_entity_id', 'restaurant_name', 'locality', 'cuisines',
          'avg_cost_for_two', 'aggregate_rating', 'conflict_flag', 'source_record_count']
POLICY = 'rrs-data-policy-v1'
RIGHTS = 'Unverified — public release blocked pending owner verification.'


class PreparationError(ValueError):
    def __init__(self, message, issues=None):
        super().__init__(message)
        self.issues = issues or []


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + '\n').encode('utf8')


def digest(value):
    return hashlib.sha256(value).hexdigest()


def identifier(prefix, values):
    return prefix + digest(json.dumps(values, ensure_ascii=False, separators=(',', ':')).encode('utf8'))


def text(value):
    return unicodedata.normalize('NFC', value).strip()


def numeric(value):
    number = Decimal(value)
    if not number.is_finite():
        raise InvalidOperation()
    return format(number.normalize(), 'f')


def name_value(value, corrections):
    clean = text(value)
    if clean in corrections:
        target = corrections[clean]
        if clean.encode('cp1252').decode('utf8') != target or target.encode('utf8').decode('cp1252') != clean:
            raise PreparationError('Verified correction round-trip failed')
        return target, 'verified_cp1252_utf8_roundtrip'
    return clean, 'owner_review_required' if any(c in clean for c in ['Ã', 'Â', '�']) else 'unchanged_or_nfc_trim'


def cuisine_value(value):
    tokens = []
    seen = set()
    for part in value.split(','):
        token = text(part)
        if not token:
            raise PreparationError('Cuisine contains an empty comma-separated token')
        if token.casefold() not in seen:
            tokens.append(token)
            seen.add(token.casefold())
    return ', '.join(tokens)


def read_source(path):
    raw = path.read_bytes()
    try:
        content = raw.decode('cp1252', errors='strict')
    except UnicodeError as exc:
        raise PreparationError('CP1252 decoding failed', [{'byte_offset': exc.start, 'error': 'encoding',
                                                          'bytes_hex': raw[max(0, exc.start-4):exc.start+5].hex()}]) from None
    try:
        reader = csv.DictReader(io.StringIO(content, newline=''), strict=True)
        physical_header=reader.fieldnames
        # The preserved CSV has a blank exported-index header. Pandas names this
        # exact column "Unnamed: 0"; accept only this verified alias in position 0.
        if physical_header == ['', *SOURCE_COLUMNS[1:]]:
            reader.fieldnames=SOURCE_COLUMNS.copy()
        if reader.fieldnames != SOURCE_COLUMNS:
            raise PreparationError('Unexpected source schema', [{'expected': SOURCE_COLUMNS, 'actual': reader.fieldnames}])
        rows = list(reader)
    except csv.Error as exc:
        raise PreparationError('Malformed source CSV', [{'error': str(exc)}]) from None
    if not rows:
        raise PreparationError('Source dataset is empty')
    issues = []
    exported = set()
    for ordinal, row in enumerate(rows, 1):
        for col in SOURCE_COLUMNS:
            value = row.get(col)
            if value is None or not value.strip() or value.strip().casefold() in {'nan', 'null', 'none', 'na', 'n/a'}:
                issues.append({'source_row': ordinal, 'column': col, 'original': value, 'error': 'missing/empty/null'})
        if None in row:
            issues.append({'source_row': ordinal, 'original': row, 'error': 'unexpected field count'})
        try:
            idx = row['Unnamed: 0']
            if not re.fullmatch(r'\d+', idx) or idx in exported:
                raise ValueError()
            exported.add(idx)
        except (TypeError, ValueError):
            issues.append({'source_row': ordinal, 'column': 'Unnamed: 0', 'original': row.get('Unnamed: 0'), 'error': 'expected unique nonnegative exported integer'})
        for col in ['avg_cost_for_two', 'aggregate_rating']:
            try:
                value = Decimal(row[col])
                if not value.is_finite() or (col == 'avg_cost_for_two' and value <= 0) or (col == 'aggregate_rating' and not 0 <= value <= 5):
                    raise InvalidOperation()
            except (InvalidOperation, TypeError, ValueError):
                issues.append({'source_row': ordinal, 'column': col, 'original': row.get(col), 'error': 'invalid numeric value/range'})
        if row.get('Cuisines') is not None:
            try:
                cuisine_value(row['Cuisines'])
            except PreparationError:
                issues.append({'source_row': ordinal, 'column': 'Cuisines', 'original': row['Cuisines'], 'error': 'empty cuisine token'})
    if issues:
        raise PreparationError('Source validation failed; no rows were dropped or outputs published', issues)
    return raw, rows


def quantile(values, fraction):
    s = sorted(values)
    p = Decimal(len(s) - 1) * Decimal(str(fraction))
    low = int(p)
    high = min(low + 1, len(s) - 1)
    return s[low] + (s[high] - s[low]) * (p - low)


def number_profile(values):
    values = [Decimal(x) for x in values]
    q1, q3 = quantile(values, '.25'), quantile(values, '.75')
    iqr = q3 - q1
    lo, hi = q1 - Decimal('1.5') * iqr, q3 + Decimal('1.5') * iqr
    return {k: str(v) for k, v in dict(min=min(values), max=max(values), median=quantile(values, '.5'),
                                     q1=q1, q3=q3, iqr=iqr, lower_threshold=lo, upper_threshold=hi).items()} | {
        'low_outliers': sum(x < lo for x in values), 'high_outliers': sum(x > hi for x in values)}


def profile(records, original=False):
    keys = ['Name', 'Locality', 'Cuisines'] if original else ['restaurant_name', 'locality', 'cuisines']
    n, l, c = keys
    fields = [n, l, c, 'avg_cost_for_two', 'aggregate_rating']
    groups = defaultdict(list)
    for row in records:
        groups[(row[n].casefold(), row[l].casefold())].append(row)
    return dict(rows=len(records), columns=len(SOURCE_COLUMNS if original else FIELDS),
                missing=sum(v is None for row in records for v in row.values()),
                empty=sum(isinstance(v, str) and not v.strip() for row in records for v in row.values()),
                restaurant_names=len({x[n] for x in records}), locality_labels=len({x[l] for x in records}),
                cuisine_strings=len({x[c] for x in records}), cuisine_tokens=len({text(t).casefold() for x in records for t in x[c].split(',')}),
                distinct_business_observations=len({tuple(x[f] for f in fields) for x in records}),
                extra_business_duplicates=len(records)-len({tuple(x[f] for f in fields) for x in records}),
                candidate_entities=len(groups), rating_conflict_groups=sum(len({x['aggregate_rating'] for x in g})>1 for g in groups.values()),
                conflicting_entity_groups=sum(any(len({x[f] for x in g})>1 for f in [c, 'avg_cost_for_two', 'aggregate_rating']) for g in groups.values()),
                mojibake_observations=sum(any(t in x[n] for t in ['Ã', 'Â', '�']) for x in records),
                locality_whitespace_observations=sum(x[l]!=x[l].strip() for x in records),
                price=number_profile([x['avg_cost_for_two'] for x in records]),
                rating=number_profile([x['aggregate_rating'] for x in records]))


def build(rows, policy):
    raw_groups = defaultdict(list)
    buckets = defaultdict(list)
    corrections = []
    names = {}
    localities = {}
    cuisines = {}
    normalized_source = []
    for ordinal, row in enumerate(rows, 1):
        raw_key = tuple(row[k] for k in SOURCE_COLUMNS[1:])
        raw_id = identifier('raw_', raw_key)
        reference = dict(source_record=ordinal, exported_index=row['Unnamed: 0'])
        raw_groups[raw_id].append(reference)
        name, method = name_value(row['Name'], policy['corrections'])
        locality, cuisine = text(row['Locality']), cuisine_value(row['Cuisines'])
        observation = (name, locality, cuisine, numeric(row['avg_cost_for_two']), numeric(row['aggregate_rating']))
        obs_id = identifier('obs_', observation)
        ent_key = (name.casefold(), locality.casefold())
        ent_id = identifier('ent_', ent_key)
        buckets[obs_id].append(dict(reference=reference, raw_id=raw_id, values=observation, entity=ent_id))
        names[row['Name']] = dict(original=row['Name'], normalized=name, method=method)
        localities[row['Locality']] = dict(original=row['Locality'], normalized=locality)
        cuisines[row['Cuisines']] = dict(original=row['Cuisines'], normalized=cuisine,
                                        tokens=[text(x) for x in cuisine.split(',')], comparison_keys=[text(x).casefold() for x in cuisine.split(',')])
        if name != row['Name'] or method == 'owner_review_required':
            corrections.append(dict(**reference, original=row['Name'], corrected=name, method=method,
                                    evidence='Exact two-way CP1252/UTF-8 round-trip for locally verified name variant' if method.startswith('verified') else 'NFC/outer trim or unresolved marker',
                                    review_status='verified_high_confidence' if method.startswith('verified') else 'owner_review_required' if method=='owner_review_required' else 'deterministic_text_normalization'))
        normalized_source.append(dict(zip(['restaurant_name','locality','cuisines','avg_cost_for_two','aggregate_rating'], observation)))
    records = []
    lineage = []
    collision_check = {}
    for obs_id, members in sorted(buckets.items()):
        values = members[0]['values']
        if any(m['values'] != values for m in members):
            raise PreparationError('Observation identifier collision')
        ent_id = members[0]['entity']
        entity_key = (values[0].casefold(), values[1].casefold())
        if ent_id in collision_check and collision_check[ent_id] != entity_key:
            raise PreparationError('Candidate identifier collision')
        collision_check[ent_id] = entity_key
        records.append(dict(zip(FIELDS, (obs_id, ent_id, *values, 'false', str(len(members))))))
        original_ids = sorted({m['raw_id'] for m in members})
        lineage.append(dict(observation_id=obs_id, candidate_entity_id=ent_id, original_group_ids=original_ids,
                            normalization_contributed=len(original_ids)>1,
                            source_rows=sorted([m['reference'] for m in members], key=lambda x:x['source_record'])))
    entities = defaultdict(list)
    for rec in records:
        entities[rec['candidate_entity_id']].append(rec)
    by_id = {x['observation_id']:x for x in lineage}
    conflicts = []
    for ent_id, observations in sorted(entities.items()):
        varying = {col:sorted({o[col] for o in observations}) for col in ['restaurant_name','locality','cuisines','avg_cost_for_two','aggregate_rating'] if len({o[col] for o in observations})>1}
        if varying:
            order_variation = len({tuple(sorted(t.strip().casefold() for t in o['cuisines'].split(','))) for o in observations}) < len({o['cuisines'] for o in observations})
            conflicts.append(dict(candidate_entity_id=ent_id, restaurant_names=sorted({o['restaurant_name'] for o in observations}),
                                  localities=sorted({o['locality'] for o in observations}), conflict_types=list(varying), distinct_values=varying,
                                  observation_ids=[o['observation_id'] for o in observations],
                                  source_rows=sorted([ref for o in observations for ref in by_id[o['observation_id']]['source_rows']], key=lambda x:x['source_record']),
                                  original_observations=sum(int(o['source_record_count']) for o in observations),
                                  retained_observations=len(observations), cuisine_order_variation=order_variation,
                                  review_status='owner_review_required', limitation='No timestamps or stable outlet IDs; conflicts do not establish an erroneous value.'))
            for rec in observations:
                rec['conflict_flag'] = 'true'
    duplicate_register = [dict(original_group_id=k, group_size=len(v), source_rows=v) for k,v in sorted(raw_groups.items())]
    return records, dict(observations=lineage, reference_convention='source_record is 1-based CSV data-record ordinal, header excluded; exported_index is original string'), conflicts, corrections, dict(
        names=[names[k] for k in sorted(names)], localities=[localities[k] for k in sorted(localities)], cuisines=[cuisines[k] for k in sorted(cuisines)],
        cuisine_order_policy='Preserve first-occurrence token order. Order-only variants are retained, not merged.'), duplicate_register, normalized_source


def csv_bytes(records):
    s = io.StringIO(newline='')
    writer = csv.DictWriter(s, fieldnames=FIELDS, lineterminator='\n')
    writer.writeheader()
    writer.writerows(records)
    return s.getvalue().encode('utf8')


def dictionary():
    return '''# Data dictionary — v1 (local, redistribution unverified)

All fields are required and non-null. No physical outlet identity, current price, verified address, prediction, customer demand or collection timestamp is inferred.

| Original field | Type/unit/range | Meaning, source and transformation | Example / limitation |
|---|---|---|---|
| Unnamed: 0 | unique nonnegative integer string | Exported row index; lineage only, excluded from business identity/features | 0; not restaurant ID |
| Name | Unicode text | Recorded display name; verified mappings then NFC and outer trim in derivative | Example display name; no fuzzy merges/title case |
| Locality | Unicode text | Recorded area/hotel label; NFC and outer trim | Example Area (North); not full street address |
| Cuisines | comma-separated Unicode text | Recorded cuisine combinations; NFC/trim individual tokens; preserve order | North Indian, Chinese; not dietary certification |
| avg_cost_for_two | finite positive decimal | Recorded historical cost, unchanged numerically | 500; currency is not documented in the source |
| aggregate_rating | finite decimal, 0–5 | Recorded aggregate rating, unchanged numerically | 4.3; not model-predicted, no vote count/date |

| Derived field | Type/constraint | Source/transformation | Example / limitation |
|---|---|---|---|
| observation_id | unique obs_ + 64 hex chars | SHA-256 of compact UTF-8 JSON array [NFC corrected name, NFC locality, ordered cuisine display, canonical cost, canonical rating] | Technical distinct-observation ID; never original exported index |
| candidate_entity_id | ent_ + 64 hex chars | SHA-256 of compact UTF-8 JSON array [casefolded normalized name, casefolded normalized locality] | Provisional candidate; not verified physical outlet; different localities remain separate |
| restaurant_name | nonempty Unicode text | Original Name with only verified reversible corrections, NFC and outer trim | Example Café; valid accents/capitalization retained |
| locality | nonempty Unicode text | Original Locality NFC + outer trim; punctuation/hyphens/acronyms retained | EX-A, Example Road; no inferred boundaries |
| cuisines | nonempty canonical comma-space field | NFC trimmed tokens, dedup casefold-identical tokens keeping first spelling/order | Cafe, Fast Food; original full string preserved in mapping/source lineage |
| avg_cost_for_two | finite positive decimal, recorded units | Original observed value; canonical exact decimal serialization | 500; not live/current price, no scaling/imputation |
| aggregate_rating | finite decimal 0–5 | Original observed value; canonical exact decimal serialization | 4.3; no average/replacement of conflicts |
| conflict_flag | true/false text | True if candidate has distinct name/locality display, cost, rating or cuisine values | Technical review flag; not proof source is incorrect |
| source_record_count | positive integer | Number of source rows mapped to this observation | Includes exact duplicates and verified normalization equivalence |

CSV uses UTF-8 without BOM, LF, quoted fields as needed, header exactly as above, index=False semantics (no DataFrame index). Rows sorted by observation_id. Numeric lexical formatting may change (4.0 → 4) without changing Decimal value; original lexical values remain accessible through immutable source row references.

Lineage maps every CSV record ordinal and exported index to one observation, its raw duplicate group and entity. Raw groups hold every source reference and original group size; original CSV + its fingerprint is needed to retrieve original five-field values. Corrections preserve changed values/method/evidence/status. Normalization mappings retain every distinct original cuisine/locality/name string. Conflicts preserve all distinct observations and values, with no arbitrary authority/aggregation. Profiles use linear inclusive quartiles, IQR bounds Q1−1.5 IQR and Q3+1.5 IQR; outliers are retained.
'''



def load_policy(path, source_bytes):
    """Required private JSON schema (no defaults or downloads).

    Exact keys: schema_version (integer 1), policy_version (supported policy),
    source_sha256 (64 lowercase hex, binds exact input bytes), corrections
    (object of explicitly approved NFC name pairs with two-way encoding proof),
    provenance (nonempty Markdown string), dates (object with source_collection,
    notebook_execution, original_repository_period, derived_generation; each a
    nonempty string or null). Unknown/duplicate keys are rejected.
    Real-data reproduction requires the private policy and original CSV.
    Synthetic tests construct their own independent policies.
    """
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError()
            result[key] = value
        return result
    try:
        raw = Path(path).read_bytes()
        policy = json.loads(raw.decode('utf8'), object_pairs_hook=unique)
        if not isinstance(policy, dict) or set(policy) != {'schema_version','policy_version','source_sha256','corrections','provenance','dates'}:
            raise ValueError()
        if type(policy['schema_version']) is not int or policy['schema_version'] != 1 or policy['policy_version'] != 'rrs-data-policy-v1':
            raise ValueError()
        fingerprint = policy['source_sha256']
        if not isinstance(fingerprint, str) or len(fingerprint) != 64 or any(c not in '0123456789abcdef' for c in fingerprint) or fingerprint != hashlib.sha256(source_bytes).hexdigest():
            raise ValueError()
        pairs = policy['corrections']
        if not isinstance(pairs, dict):
            raise ValueError()
        for original, corrected in pairs.items():
            if not isinstance(original, str) or not isinstance(corrected, str) or not original or not corrected or original == corrected:
                raise ValueError()
            if any(unicodedata.normalize('NFC', s).strip() != s or any(ord(c) < 32 for c in s) for s in (original, corrected)):
                raise ValueError()
            if original.encode('cp1252').decode('utf8') != corrected or corrected.encode('utf8').decode('cp1252') != original:
                raise ValueError()
            if corrected in pairs:
                raise ValueError()
        if not isinstance(policy['provenance'], str) or not policy['provenance'].strip():
            raise ValueError()
        dates = policy['dates']
        if not isinstance(dates, dict) or set(dates) != {'source_collection','notebook_execution','original_repository_period','derived_generation'}:
            raise ValueError()
        if not all(v is None or isinstance(v, str) and v.strip() for v in dates.values()):
            raise ValueError()
        return policy, hashlib.sha256(raw).hexdigest()
    except (OSError, ValueError, TypeError, UnicodeError):
        raise ValueError('Missing or invalid private configuration; check the documented schema and input fingerprint') from None

def make_bundle(source, version='v1', *, config):
    policy, config_sha256 = load_policy(config, source.read_bytes())
    if not re.fullmatch(r'v[1-9]\d*', version):
        raise PreparationError('Version must be v followed by a positive integer')
    raw, rows = read_source(source)
    records, lineage, conflicts, corrections, mappings, duplicates, normalized = build(rows, policy)
    original_profile, derived_profile = profile(rows, True), profile(records)
    lineage['source_sha256'] = digest(raw)
    counts = dict(source_rows=len(rows), stage_a_distinct=len(duplicates), stage_a_extra=len(rows)-len(duplicates),
                  stage_b_extra=len(duplicates)-len(records), retained_observations=len(records), candidate_entities=derived_profile['candidate_entities'],
                  normalization_equivalence_groups=sum(x['normalization_contributed'] for x in lineage['observations']),
                  reconciled_source_rows=sum(int(x['source_record_count']) for x in records))
    bundle = {f'processed/restaurants_{version}.csv': csv_bytes(records),
              'metadata/data_dictionary.md': dictionary().encode('utf8'), 'metadata/provenance.md': policy['provenance'].encode('utf8')}
    for filename, value in [('source_lineage',lineage),('conflicts',conflicts),('corrections',corrections),
                            ('normalization',mappings),('duplicate_groups',duplicates),('original_profile',original_profile),('derived_profile',derived_profile)]:
        bundle['metadata/'+filename+'.json'] = json_bytes(value)
    manifest = dict(dataset_version=version, policy_version=POLICY,
                    configuration_sha256=config_sha256,
                    source=dict(filename=source.name,sha256=digest(raw),encoding='cp1252',rows=len(rows),columns=SOURCE_COLUMNS,
                                physical_header=next(csv.reader(io.StringIO(raw.decode('cp1252'))))),
                    derived=dict(filename=f'processed/restaurants_{version}.csv',sha256=digest(bundle[f'processed/restaurants_{version}.csv']),rows=len(records),columns=FIELDS,encoding='utf-8'),
                    preparation_sha256=digest(Path(__file__).read_bytes()), validator_sha256=digest((Path(__file__).parent/'validate_dataset.py').read_bytes()),
                    identity_rule='NFC+outer-trim display; casefold name and locality for candidate identity; full five normalized business values for observation identity',
                    duplicate_rule='Stage A original exact five fields excluding export index; Stage B equality of complete normalized five values; never collapse solely by entity',
                    cuisine_rule='NFC/trim tokens; remove casefold-identical repeated tokens, keep first spelling and order; retain order-only variants',
                    conflict_rule='Retain all distinct observations and flag varying values; never aggregate/choose an authoritative value',
                    outlier_rule='Retain all valid numeric values; no scaling/capping/imputation',counts=counts,
                    dependencies=dict(python='.'.join(map(str,sys.version_info[:3])),unicode_database=unicodedata.unidata_version,third_party=[]),
                    dates=policy['dates'],
                    redistribution_status=RIGHTS,limitations=['Candidate entities are not verified physical outlets','Unknown collection date/rights','Cuisine order retained because semantics unknown','Active runtime unchanged'],
                    files={k:dict(sha256=digest(v),bytes=len(v)) for k,v in sorted(bundle.items())})
    bundle['metadata/dataset_manifest.json'] = json_bytes(manifest)
    return bundle, manifest


def publish(bundle, source, output_root):
    output_root = output_root.resolve()
    source = source.resolve()
    protected = {source, *(ROOT/x for x in ['zomato_indore.csv','zomato_indore.xlsx','restaurant_recommender.pkl'])}
    destinations = {name: (output_root/name).resolve() for name in bundle}
    if output_root.is_symlink() or any(not p.is_relative_to(output_root) or p in protected for p in destinations.values()):
        raise PreparationError('Unsafe output path: original/source overwrite or path escape')
    for p in destinations.values():
        if any(parent.is_symlink() for parent in [p,*p.parents] if parent != parent.parent):
            raise PreparationError('Symlink output paths are not accepted')
    for name, dest in destinations.items():
        if dest.exists() and dest.read_bytes() != bundle[name]:
            raise PreparationError('Existing versioned output differs: use a new empty output root/version', [{'path':str(dest)}])
    output_root.mkdir(parents=True,exist_ok=True)
    # Each file uses atomic replace; the manifest is published LAST as completion marker.
    # Staging cleanup is restricted to a fresh directory within the explicit output root.
    with tempfile.TemporaryDirectory(prefix='.prepare-',dir=output_root) as staging:
        staging = Path(staging).resolve()
        if not staging.is_relative_to(output_root):
            raise PreparationError('Unsafe staging directory')
        for name, data in bundle.items():
            temp = staging/name
            temp.parent.mkdir(parents=True,exist_ok=True)
            with temp.open('wb') as f:
                f.write(data); f.flush(); os.fsync(f.fileno())
        order = sorted(bundle, key=lambda n:n=='metadata/dataset_manifest.json')
        for name in order:
            dest = destinations[name]
            dest.parent.mkdir(parents=True,exist_ok=True)
            if dest.exists():
                if dest.read_bytes()!=bundle[name]:
                    raise PreparationError('Concurrent output change detected')
                continue
            try:
                os.link(staging/name,dest)  # atomic, exclusive install; never clobber a racing writer
            except FileExistsError:
                if dest.read_bytes()!=bundle[name]:
                    raise PreparationError('Concurrent output change detected') from None


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config',type=Path,required=True,help='Explicit private policy JSON; see load_policy schema')
    parser.add_argument('--input',type=Path,default=ROOT/'zomato_indore.csv')
    parser.add_argument('--output-root',type=Path,default=ROOT/'data')
    parser.add_argument('--version',default='v1')
    parser.add_argument('--run-report',type=Path)
    args=parser.parse_args(argv)
    if args.run_report:
        report=args.run_report.resolve()
        if report in {args.config.resolve(),args.input.resolve(),*(ROOT/x for x in ['zomato_indore.csv','zomato_indore.xlsx','restaurant_recommender.pkl'])} or report.is_relative_to(args.output_root.resolve()):
            parser.error('Run report must be separate from source/protected files and canonical output bundle')
        if report.exists():
            parser.error('Run report exists: choose a new execution-log path')
    result=dict(status='failed',started_utc=datetime.now(timezone.utc).isoformat())
    try:
        bundle,manifest=make_bundle(args.input,args.version,config=args.config)
        if any((args.output_root / name).resolve() == args.config.resolve() for name in bundle):
            raise PreparationError('Configuration cannot be an output destination')
        publish(bundle,args.input,args.output_root)
        result.update(status='passed',counts=manifest['counts'],source_sha256=manifest['source']['sha256'],derived_sha256=manifest['derived']['sha256'])
    except (ValueError,OSError,UnicodeError) as exc:
        result.update(error='Preparation failed; check source, configuration and output destination locally')
    result['finished_utc']=datetime.now(timezone.utc).isoformat()
    if args.run_report:
        report=args.run_report.resolve()
        report.parent.mkdir(parents=True,exist_ok=True);report.write_bytes(json_bytes(result))
    print(json.dumps(result,ensure_ascii=True,indent=2))
    return 0 if result['status']=='passed' else 1


if __name__=='__main__':
    raise SystemExit(main())
