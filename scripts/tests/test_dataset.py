"""Clearly isolated synthetic edge fixtures; never used by the application or final derivative."""
import csv,io,json,sys,tempfile,unittest,copy,hashlib,random
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.dont_write_bytecode=True
sys.path.insert(0,str(ROOT/'scripts'))
import prepare_dataset as prep
import validate_dataset as validator
TMP=Path(tempfile.gettempdir())


def row(i=0,name='Fixture Restaurant',locality='Fixture Locality',cuisines='Cafe, Chinese',cost='500',rating='4.3'):
    return dict(zip(prep.SOURCE_COLUMNS,[str(i),name,locality,cuisines,cost,rating]))


class PreparationTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(dir=TMP,prefix='unit-')
        self.root=Path(self.temp.name).resolve()
        assert self.root.is_relative_to(TMP.resolve())
        self.addCleanup(self.temp.cleanup)
        self.source=self.root/'source.csv';self.output=self.root/'out';self.config=self.root/'policy.json'
        self.corrected='Synthetic Orbit Café';self.original=self.corrected.encode('utf8').decode('cp1252')
        self.policy=dict(schema_version=1,policy_version=prep.POLICY,source_sha256='',corrections={self.original:self.corrected},provenance='Synthetic test provenance only',dates=dict(source_collection=None,notebook_execution=None,original_repository_period=None,derived_generation='Separate log'))

    def write(self,rows,columns=None):
        s=io.StringIO(newline='');w=csv.DictWriter(s,fieldnames=columns or prep.SOURCE_COLUMNS,lineterminator='\n');w.writeheader();w.writerows(rows)
        self.source.write_bytes(s.getvalue().encode('cp1252'))
        self.policy['source_sha256']=hashlib.sha256(self.source.read_bytes()).hexdigest()
        self.config.write_text(json.dumps(self.policy),encoding='utf8')

    def bundle(self,rows):
        self.write(rows);return prep.make_bundle(self.source,config=self.config)

    def publish(self,rows):
        b,m=self.bundle(rows);prep.publish(b,self.source,self.output);return b,m

    def read_data(self,b):return list(csv.DictReader(io.StringIO(b['processed/restaurants_v1.csv'].decode('utf8'))))

    def test_strict_cp1252_and_valid_accent(self):
        b,m=self.bundle([row(name='Valid Café')]);self.assertIn('Valid Café',b['processed/restaurants_v1.csv'].decode('utf8'));self.assertEqual(m['source']['encoding'],'cp1252')
    def test_unassigned_cp1252_fails(self):
        self.write([row()]);self.source.write_bytes(self.source.read_bytes()+b'\x81');self.assertRaises(prep.PreparationError,prep.read_source,self.source)
    def test_utf8_output_no_export_index(self):
        b,_=self.bundle([row()]);self.assertEqual(next(csv.reader(io.StringIO(b['processed/restaurants_v1.csv'].decode('utf8')))),prep.FIELDS);self.assertNotIn('Unnamed: 0',b['processed/restaurants_v1.csv'].decode('utf8'))
    def test_missing_schema(self):
        r=row();r.pop('Name');self.write([r],[c for c in prep.SOURCE_COLUMNS if c!='Name']);self.assertRaises(prep.PreparationError,prep.read_source,self.source)
    def test_verified_blank_export_header_alias(self):
        self.write([row()]);self.source.write_bytes(self.source.read_bytes().replace(b'Unnamed: 0,',b',',1));self.policy['source_sha256']=hashlib.sha256(self.source.read_bytes()).hexdigest();self.config.write_text(json.dumps(self.policy),encoding='utf8');b,m=prep.make_bundle(self.source,config=self.config);self.assertEqual(m['source']['physical_header'][0],'');prep.publish(b,self.source,self.output);self.assertEqual(validator.validate(self.source,self.output,self.config)['status'],'passed')
    def test_unexpected_schema(self):
        r=row();r['extra']='unexpected';self.write([r],prep.SOURCE_COLUMNS+['extra']);self.assertRaises(prep.PreparationError,prep.read_source,self.source)
    def test_invalid_numeric_and_nulls(self):
        for col,value in [('avg_cost_for_two','oops'),('avg_cost_for_two','0'),('avg_cost_for_two','-1'),('avg_cost_for_two','Infinity'),('aggregate_rating','NaN'),('aggregate_rating','5.1'),('aggregate_rating','-0.1'),('Name',''),('Name','null'),('Locality',' '),('Cuisines','')]:
            with self.subTest(column=col,value=value):
                r=row();r[col]=value;self.write([r]);
                with self.assertRaises(prep.PreparationError) as cm:prep.read_source(self.source)
                self.assertTrue(any(x.get('original')==value for x in cm.exception.issues))
    def test_no_invalid_record_silently_dropped(self):
        self.write([row(),row(1,cost='bad')]);self.assertRaises(prep.PreparationError,prep.make_bundle,self.source,config=self.config);self.assertFalse(self.output.exists())
    def test_export_index_not_identity(self):
        b,m=self.bundle([row(7),row(99)]);self.assertEqual(len(self.read_data(b)),1);self.assertEqual(self.read_data(b)[0]['source_record_count'],'2');self.assertEqual(m['counts']['stage_a_extra'],1)
    def test_branches_and_distinct_names_remain(self):
        b,_=self.bundle([row(),row(1,locality='Another Locality'),row(2,name='Another Name')]);self.assertEqual(len({r['candidate_entity_id'] for r in self.read_data(b)}),3)
    def test_conflicting_ratings_costs_cuisines_preserved(self):
        b,_=self.bundle([row(),row(1,rating='4.1'),row(2,cost='600'),row(3,cuisines='Cafe')]);rs=self.read_data(b);self.assertEqual(len(rs),4);self.assertTrue(all(r['conflict_flag']=='true' for r in rs));self.assertEqual(len(json.loads(b['metadata/conflicts.json'])),1)
    def test_only_verified_encoding_mapping(self):
        for original,corrected in self.policy['corrections'].items():
            self.assertEqual(prep.name_value(original,self.policy['corrections']),(corrected,'verified_cp1252_utf8_roundtrip'))
    def test_ambiguous_mojibake_preserved(self):
        self.assertEqual(prep.name_value('Unknown Ã Name',self.policy['corrections']),('Unknown Ã Name','owner_review_required'))
    def test_valid_unicode_not_title_cased(self):
        self.assertEqual(prep.name_value('  TESTcase Café  ',self.policy['corrections'])[0],'TESTcase Café');self.assertEqual(prep.text('Cafe\u0301'),'Café')
    def test_locality_punctuation_and_acronyms(self):
        for loc in ['Synthetic Hotel, Test Zone','Test Lane (West)','ABC-XYZ','TEST Road']:
            self.assertEqual(prep.text(' '+loc+' '),loc)
    def test_tokens_trim_dedup_preserve_order(self):
        self.assertEqual(prep.cuisine_value(' Chinese , Cafe, chinese '),'Chinese, Cafe');self.assertRaises(prep.PreparationError,prep.cuisine_value,'Cafe,,Chinese')
    def test_cuisine_order_not_silently_merged(self):
        b,_=self.bundle([row(cuisines='Cafe, Chinese'),row(1,cuisines='Chinese, Cafe')]);self.assertEqual(len(self.read_data(b)),2);self.assertTrue(json.loads(b['metadata/conflicts.json'])[0]['cuisine_order_variation'])
    def test_normalization_equivalence_separate_stage(self):
        b,m=self.bundle([row(name=self.original),row(1,name=self.corrected)]);self.assertEqual(m['counts']['stage_a_extra'],0);self.assertEqual(m['counts']['stage_b_extra'],1);self.assertEqual(len(self.read_data(b)),1)
    def test_valid_numeric_outliers_retained(self):
        b,_=self.bundle([row(cost='2600',rating='2.1'),row(1,cost='50',rating='4.9')]);self.assertEqual({(r['avg_cost_for_two'],r['aggregate_rating']) for r in self.read_data(b)},{('2600','2.1'),('50','4.9')})
    def test_complete_lineage_with_original_indices(self):
        b,_=self.bundle([row(3),row(88)]);ln=json.loads(b['metadata/source_lineage.json']);self.assertEqual(ln['observations'][0]['source_rows'],[{'source_record':1,'exported_index':'3'},{'source_record':2,'exported_index':'88'}])
    def test_identical_runs_and_order_stable_ids(self):
        rows=[row(),row(1),row(2,name='Other')];b,_=self.bundle(rows);again,_=prep.make_bundle(self.source,config=self.config);self.assertEqual(b,again);self.write(rows[::-1]);reordered,_=prep.make_bundle(self.source,config=self.config);self.assertEqual(b['processed/restaurants_v1.csv'],reordered['processed/restaurants_v1.csv'])
    def test_source_overwrite_protection(self):
        target=self.root/'processed/restaurants_v1.csv';target.parent.mkdir();target.write_bytes(b'protected');self.assertRaises(prep.PreparationError,prep.publish,{'processed/restaurants_v1.csv':b'replaced'},target,self.root);self.assertEqual(target.read_bytes(),b'protected')
    def test_original_sources_cannot_be_output(self):
        self.assertRaises(prep.PreparationError,prep.publish,{'../zomato_indore.csv':b'bad'},ROOT/'zomato_indore.csv',self.output)
    def test_immutable_bundle_and_identical_noop(self):
        b,_=self.publish([row()]);prep.publish(b,self.source,self.output);changed=dict(b);changed['processed/restaurants_v1.csv']+=b'bad';self.assertRaises(prep.PreparationError,prep.publish,changed,self.source,self.output)
    def test_independent_validator_accepts_valid_fixture(self):
        self.publish([row(),row(1),row(2,cost='600')]);self.assertEqual(validator.validate(self.source,self.output,self.config)['status'],'passed')


    def invalid_policy(self, change=None, raw=None):
        self.write([row()])
        if raw is None:
            policy=copy.deepcopy(self.policy);change(policy)
            raw=json.dumps(policy)
        self.config.write_text(raw,encoding='utf8')
        with self.assertRaisesRegex(ValueError,'Missing or invalid private configuration'):
            prep.make_bundle(self.source,config=self.config)
        result=validator.validate(self.source,self.output,self.config)
        self.assertEqual(result['status'],'failed')
        self.assertNotIn('PRIVATE_SENTINEL',json.dumps(result))

    def test_config_missing(self):
        self.write([row()]);missing=self.root/'missing.json'
        self.assertRaises(ValueError,prep.make_bundle,self.source,config=missing)
        self.assertEqual(validator.validate(self.source,self.output,missing)['status'],'failed')
    def test_config_malformed(self):self.invalid_policy(raw='{PRIVATE_SENTINEL')
    def test_config_duplicate_keys(self):self.invalid_policy(raw='{"schema_version":1,"schema_version":1}')
    def test_config_unknown_key(self):self.invalid_policy(lambda p:p.update(PRIVATE_SENTINEL=True))
    def test_config_wrong_version(self):self.invalid_policy(lambda p:p.update(schema_version=True))
    def test_config_wrong_policy(self):self.invalid_policy(lambda p:p.update(policy_version='PRIVATE_SENTINEL'))
    def test_config_wrong_source_fingerprint(self):self.invalid_policy(lambda p:p.update(source_sha256='0'*64))
    def test_config_invalid_mapping(self):self.invalid_policy(lambda p:p.update(corrections={'PRIVATE_SENTINEL':'Guessed'}))
    def test_config_invalid_dates(self):self.invalid_policy(lambda p:p.update(dates=[]))
    def test_config_invalid_provenance(self):self.invalid_policy(lambda p:p.update(provenance=None))
    def test_config_required_argument(self):
        self.write([row()]);self.assertRaises(TypeError,prep.make_bundle,self.source)
    def test_config_fingerprint_validation(self):
        self.publish([row()]);self.policy['provenance']='PRIVATE_SENTINEL';self.config.write_text(json.dumps(self.policy),encoding='utf8')
        result=validator.validate(self.source,self.output,self.config)
        self.assertEqual(result['status'],'failed');self.assertNotIn('PRIVATE_SENTINEL',json.dumps(result))

    def mutate(self,kind):
        self.publish([row(),row(1,rating='4.1'),row(2,locality='Another Locality')])
        dataset=self.output/'processed/restaurants_v1.csv';rs=list(csv.DictReader(io.StringIO(dataset.read_text(encoding='utf8'))))
        if kind=='duplicate_ids':rs[1]['observation_id']=rs[0]['observation_id']
        elif kind=='rating':rs[0]['aggregate_rating']='8'
        elif kind=='cost':rs[0]['avg_cost_for_two']='0'
        elif kind=='missing_field':del rs[0]['restaurant_name']
        elif kind=='count':rs[0]['source_record_count']='400'
        elif kind=='removal':rs.pop()
        elif kind=='conflict':rs[0]['conflict_flag']='false' if rs[0]['conflict_flag']=='true' else 'true'
        elif kind=='encoding':dataset.write_bytes(dataset.read_bytes()+b'\xff')
        elif kind=='lineage':
            p=self.output/'metadata/source_lineage.json';j=json.loads(p.read_text(encoding='utf8'));j['observations'][0]['source_rows']=[];p.write_text(json.dumps(j),encoding='utf8')
        elif kind=='manifest':
            p=self.output/'metadata/dataset_manifest.json';j=json.loads(p.read_text(encoding='utf8'));j['derived']['sha256']='0'*64;p.write_text(json.dumps(j),encoding='utf8')
        if kind not in ['encoding','lineage','manifest']:
            s=io.StringIO(newline='');w=csv.DictWriter(s,fieldnames=prep.FIELDS,lineterminator='\n');w.writeheader();w.writerows(rs);dataset.write_bytes(s.getvalue().encode('utf8'))
        if kind not in ['encoding','manifest']:
            # Refresh ordinary file hashes so semantic negatives must be detected independently.
            p=self.output/'metadata/dataset_manifest.json';j=json.loads(p.read_text(encoding='utf8'))
            for name,entry in j['files'].items():
                data=(self.output/name).read_bytes();entry.update(sha256=hashlib.sha256(data).hexdigest(),bytes=len(data))
            j['derived']['sha256']=hashlib.sha256(dataset.read_bytes()).hexdigest();j['derived']['rows']=len(rs)
            p.write_text(json.dumps(j),encoding='utf8')
        self.assertEqual(validator.validate(self.source,self.output,self.config)['status'],'failed')


for kind in ['duplicate_ids','rating','cost','missing_field','lineage','count','removal','conflict','encoding','manifest']:
    setattr(PreparationTests,'test_negative_'+kind,lambda self,kind=kind:self.mutate(kind))


if __name__=='__main__':
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(PreparationTests)
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    # unittest output contains synthetic fixtures only; no historical reports are overwritten.
    out=Path(tempfile.mkdtemp(prefix='dataset-test-report-'))/'unit-results.json'
    out.write_text(json.dumps(dict(executed=result.testsRun,passed=result.testsRun-len(result.failures)-len(result.errors)-len(result.skipped),failed=len(result.failures),errors=len(result.errors),skipped=len(result.skipped),failures=[(str(t),s) for t,s in result.failures+result.errors],note='Independent synthetic fixtures only; temporary data never enters production. Subcases are not counted as additional methods.'),indent=2),encoding='utf8')
    raise SystemExit(not result.wasSuccessful())
