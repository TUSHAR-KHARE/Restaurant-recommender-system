"""Independent offline validation: reconstruct from original CSV, never trust success flags."""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import sys
import unicodedata
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
SOURCE=['Unnamed: 0','Name','Locality','Cuisines','avg_cost_for_two','aggregate_rating']
DERIVED=['observation_id','candidate_entity_id','restaurant_name','locality','cuisines','avg_cost_for_two','aggregate_rating','conflict_flag','source_record_count']


def sha(b):return hashlib.sha256(b).hexdigest()


def stable_id(prefix,values):
    return prefix+sha(json.dumps(values,ensure_ascii=False,separators=(',',':')).encode('utf8'))


def clean(s):return unicodedata.normalize('NFC',s).strip()


def canonical_number(s):
    d=Decimal(s)
    if not d.is_finite():raise ValueError('Non-finite numeric value')
    return format(d.normalize(),'f')


def normalize_source(row, corrections):
    name=clean(row['Name'])
    if name in corrections:
        target=corrections[name]
        if name.encode('cp1252').decode('utf8')!=target or target.encode('utf8').decode('cp1252')!=name:raise ValueError('Invalid correction mapping')
        name=target
    tokens=[];seen=set()
    for raw in row['Cuisines'].split(','):
        token=clean(raw)
        if not token:raise ValueError('Empty cuisine token')
        if token.casefold() not in seen:tokens.append(token);seen.add(token.casefold())
    return (name,clean(row['Locality']),', '.join(tokens),canonical_number(row['avg_cost_for_two']),canonical_number(row['aggregate_rating']))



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


def validate(source,output_root,config):
    source=Path(source);root=Path(output_root).resolve()
    checks=[];issues=[]
    def check(name,passed,detail=''):
        checks.append(dict(name=name,status='passed' if passed else 'failed',detail=detail))
        if not passed:issues.append(dict(check=name,detail=detail))
    try:
        raw=source.read_bytes();policy,config_sha256=load_policy(config,raw);corrections_policy=policy['corrections'];reader=csv.DictReader(io.StringIO(raw.decode('cp1252',errors='strict'),newline=''),strict=True)
        physical_header=reader.fieldnames
        if physical_header==['',*SOURCE[1:]]:reader.fieldnames=SOURCE.copy()
        check('source_schema',reader.fieldnames==SOURCE)
        source_rows=list(reader)
        if reader.fieldnames!=SOURCE or not source_rows:raise ValueError('Invalid source schema or empty source')
        check('source_required_values',all(set(x)==set(SOURCE) and all(isinstance(x[k],str) and x[k].strip() and x[k].strip().casefold() not in {'null','none','na','n/a','nan'} for k in SOURCE) for x in source_rows))
        if issues:raise ValueError('Source required values are invalid')
        check('source_exported_indices',all(x['Unnamed: 0'].isdigit() for x in source_rows) and len({x['Unnamed: 0'] for x in source_rows})==len(source_rows))
        check('source_numeric_ranges',all(Decimal(x['avg_cost_for_two']).is_finite() and Decimal(x['avg_cost_for_two'])>0 and Decimal(x['aggregate_rating']).is_finite() and 0<=Decimal(x['aggregate_rating'])<=5 for x in source_rows))
        manifest=json.loads((root/'metadata/dataset_manifest.json').read_text(encoding='utf8',errors='strict'))
        check('configuration_fingerprint',manifest.get('configuration_sha256')==config_sha256 and manifest.get('dates')==policy['dates'] and (root/'metadata/provenance.md').read_text(encoding='utf8')==policy['provenance'])
        check('source_fingerprint',manifest['source']['sha256']==sha(raw) and manifest['source']['encoding']=='cp1252' and manifest['source']['rows']==len(source_rows) and manifest['source']['columns']==SOURCE and manifest['source']['physical_header']==physical_header)
        version=manifest['dataset_version']
        expected_dataset=f'processed/restaurants_{version}.csv'
        check('derived_manifest_schema',manifest['derived']['filename']==expected_dataset and manifest['derived']['columns']==DERIVED and manifest['derived']['encoding']=='utf-8')
        required={expected_dataset,*('metadata/'+n for n in ['data_dictionary.md','provenance.md','source_lineage.json','conflicts.json','corrections.json','normalization.json','duplicate_groups.json','original_profile.json','derived_profile.json'])}
        check('complete_bundle_inventory',set(manifest['files'])==required)
        for filename in required:
            p=(root/filename).resolve()
            if not p.is_relative_to(root):raise ValueError('Manifest path escapes output directory')
            blob=p.read_bytes();blob.decode('utf8',errors='strict')
            entry=manifest['files'].get(filename,{})
            check('file_fingerprint:'+filename,entry.get('sha256')==sha(blob) and entry.get('bytes')==len(blob))
        check('policy_version',manifest['policy_version']=='rrs-data-policy-v1')
        check('script_fingerprints',manifest['preparation_sha256']==sha((Path(__file__).parent/'prepare_dataset.py').read_bytes()) and manifest['validator_sha256']==sha(Path(__file__).read_bytes()))
        blob=(root/expected_dataset).read_bytes()
        dr=csv.DictReader(io.StringIO(blob.decode('utf8',errors='strict'),newline=''),strict=True)
        check('derived_csv_schema',dr.fieldnames==DERIVED)
        records=list(dr)
        check('derived_manifest_fingerprint',manifest['derived']['sha256']==sha(blob) and manifest['derived']['rows']==len(records))
        check('required_values',all(set(r)==set(DERIVED) and all(isinstance(v,str) and v.strip() for v in r.values()) for r in records))
        check('numeric_types_ranges',all(Decimal(r['avg_cost_for_two']).is_finite() and Decimal(r['avg_cost_for_two'])>0 and Decimal(r['aggregate_rating']).is_finite() and 0<=Decimal(r['aggregate_rating'])<=5 and r['source_record_count'].isdigit() and int(r['source_record_count'])>0 and r['conflict_flag'] in ['true','false'] for r in records))
        ids=[r['observation_id'] for r in records]
        check('unique_observation_ids',len(ids)==len(set(ids)))
        check('canonical_row_order',ids==sorted(ids))
        expected=defaultdict(list);raw_groups=defaultdict(list);source_to_expected={};entities=defaultdict(set)
        correction_expected=[]
        for i,s in enumerate(source_rows,1):
            key=normalize_source(s, corrections_policy);obs=stable_id('obs_',key);entity=stable_id('ent_', [key[0].casefold(),key[1].casefold()])
            reference={'source_record':i,'exported_index':s['Unnamed: 0']}
            raw_id=stable_id('raw_', [s[k] for k in SOURCE[1:]])
            expected[key].append(reference);raw_groups[raw_id].append(reference)
            source_to_expected[i]=(obs,entity,raw_id,reference)
            entities[entity].add(key)
            if s['Name']!=key[0] or any(x in key[0] for x in ['Ã','Â','�']):correction_expected.append((i,s['Name'],key[0]))
        by_business={}
        check('all_observations_retained',len(records)==len(expected))
        for r in records:
            key=tuple(r[k] for k in ['restaurant_name','locality','cuisines','avg_cost_for_two','aggregate_rating'])
            by_business.setdefault(key,[]).append(r)
            entity=stable_id('ent_', [key[0].casefold(),key[1].casefold()])
            check('observation:'+r['observation_id'],key in expected and r['observation_id']==stable_id('obs_',key) and r['candidate_entity_id']==entity and int(r['source_record_count'])==len(expected.get(key,[])) and r['conflict_flag']==('true' if len(entities[entity])>1 else 'false'))
        check('complete_business_identity_set',set(by_business)==set(expected))
        check('no_remaining_business_duplicates',all(len(v)==1 for v in by_business.values()))
        # These record-level assertions are validation diagnostics, not independent unit test passes.
        lineage=json.loads((root/'metadata/source_lineage.json').read_text(encoding='utf8'))
        check('lineage_source_fingerprint',lineage['source_sha256']==sha(raw))
        refs=[];seen_obs=[]
        for entry in lineage['observations']:
            obs=entry['observation_id'];seen_obs.append(obs)
            raw_ids=set()
            for ref in entry['source_rows']:
                index=ref['source_record'];refs.append(index)
                exp=source_to_expected.get(index)
                check('lineage_record:'+str(index),bool(exp) and exp[0]==obs and exp[1]==entry['candidate_entity_id'] and exp[3]==ref)
                if exp:raw_ids.add(exp[2])
            check('lineage_group:'+obs,sorted(raw_ids)==entry['original_group_ids'] and entry['normalization_contributed']==(len(raw_ids)>1))
        check('complete_source_row_reconciliation',sorted(refs)==list(range(1,len(source_rows)+1)))
        check('lineage_observation_set',set(seen_obs)==set(ids) and len(seen_obs)==len(ids))
        check('source_record_counts_total',sum(int(r['source_record_count']) for r in records)==len(source_rows))
        original_groups=json.loads((root/'metadata/duplicate_groups.json').read_text(encoding='utf8'))
        actual_raw={g['original_group_id']:g for g in original_groups}
        check('original_duplicate_group_lineage',len(actual_raw)==len(original_groups) and set(actual_raw)==set(raw_groups) and all(actual_raw[k]['group_size']==len(v) and actual_raw[k]['source_rows']==v for k,v in raw_groups.items()))
        expected_conflicts={eid:vals for eid,vals in entities.items() if len(vals)>1}
        conflicts=json.loads((root/'metadata/conflicts.json').read_text(encoding='utf8'))
        by_entity={x['candidate_entity_id']:x for x in conflicts}
        check('conflict_entity_set',len(by_entity)==len(conflicts) and set(by_entity)==set(expected_conflicts))
        business_fields=['restaurant_name','locality','cuisines','avg_cost_for_two','aggregate_rating']
        for eid,keys in expected_conflicts.items():
            entry=by_entity.get(eid,{})
            values={c:sorted({k[j] for k in keys}) for j,c in enumerate(business_fields) if len({k[j] for k in keys})>1}
            source_refs=sorted([ref for k in keys for ref in expected[k]],key=lambda r:r['source_record'])
            check('conflict:'+eid,entry.get('distinct_values')==values and set(entry.get('observation_ids',[]))=={stable_id('obs_',k) for k in keys} and entry.get('source_rows')==source_refs and entry.get('retained_observations')==len(keys) and entry.get('original_observations')==len(source_refs) and entry.get('review_status')=='owner_review_required')
        corrections=json.loads((root/'metadata/corrections.json').read_text(encoding='utf8'))
        check('correction_register_complete',[(c['source_record'],c['original'],c['corrected']) for c in corrections]==correction_expected)
        check('correction_evidence',all(c['method']=='verified_cp1252_utf8_roundtrip' and c['corrected'].encode('utf8').decode('cp1252')==c['original'] and c['review_status']=='verified_high_confidence' if clean(c['original']) in corrections_policy else c['review_status'] in ['owner_review_required','deterministic_text_normalization'] for c in corrections))
        mappings=json.loads((root/'metadata/normalization.json').read_text(encoding='utf8'))
        for column,key,position in [('Name','names',0),('Locality','localities',1),('Cuisines','cuisines',2)]:
            actual={m['original']:m['normalized'] for m in mappings[key]}
            wanted={s[column]:normalize_source(s, corrections_policy)[position] for s in source_rows}
            check('normalization_map:'+column,actual==wanted and len(actual)==len(mappings[key]))
        counts=manifest['counts']
        actual_counts=dict(source_rows=len(source_rows),stage_a_distinct=len(raw_groups),stage_a_extra=len(source_rows)-len(raw_groups),stage_b_extra=len(raw_groups)-len(expected),retained_observations=len(expected),candidate_entities=len(entities),normalization_equivalence_groups=sum(len({source_to_expected[r['source_record']][2] for r in refs})>1 for refs in expected.values()),reconciled_source_rows=len(source_rows))
        check('manifest_counts',counts==actual_counts)
        check('positive_preserved_branch_identity',all(len({stable_id('ent_', [k[0].casefold(),k[1].casefold()]) for k in expected if k[0].casefold()==name})==len({k[1].casefold() for k in expected if k[0].casefold()==name}) for name in {k[0].casefold() for k in expected}))
        # No inference from manifest flags: complete source->business equality above proves
        # numeric preservation, no invented rows, no dropped conflicts and outlier retention.
        summary=dict(source_rows=len(source_rows),derived_rows=len(records),candidate_entities=len(entities),reconciled_source_rows=len(refs),conflicting_entities=len(expected_conflicts),stage_a_removed=len(source_rows)-len(raw_groups),stage_b_removed=len(raw_groups)-len(expected))
    except (OSError,UnicodeError,ValueError,KeyError,TypeError,InvalidOperation,csv.Error) as exc:
        check('read_or_schema_error',False,'Source, configuration or bundle validation failed; inspect private inputs locally')
        summary={}
    result=dict(status='passed' if not issues else 'failed',summary=summary,issues=issues,
                diagnostic_assertions=len(checks),failed_assertions=sum(x['status']=='failed' for x in checks),
                note='Row-level invariant diagnostics are not counted as independent unit-test passes.')
    return result


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config',type=Path,required=True,help='Explicit private policy JSON; see load_policy schema')
    parser.add_argument('--source',type=Path,default=ROOT/'zomato_indore.csv')
    parser.add_argument('--output-root',type=Path,default=ROOT/'data')
    parser.add_argument('--report',type=Path)
    args=parser.parse_args(argv)
    if args.report:
        path=args.report.resolve()
        if path==args.config.resolve() or path.with_suffix('.md')==args.config.resolve() or path==args.source.resolve() or path.is_relative_to(args.output_root.resolve()) or path.exists() or path.with_suffix('.md').exists():
            parser.error('Report must be a new path outside source and canonical bundle')
    result=validate(args.source,args.output_root,args.config)
    if args.report:
        args.report.parent.mkdir(parents=True,exist_ok=True)
        args.report.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
        args.report.with_suffix('.md').write_text('# Independent dataset validation\n\nStatus: **'+result['status']+'**\n\n'+json.dumps(result['summary'],indent=2)+'\n\n'+('\n'.join(str(x) for x in result['issues']) or 'No failed invariants. Row-level assertions are diagnostic observations, not unit test counts.')+'\n',encoding='utf8')
    print(json.dumps(result,ensure_ascii=True,indent=2))
    return 0 if result['status']=='passed' else 1


if __name__=='__main__':raise SystemExit(main())
