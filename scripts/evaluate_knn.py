"""Reproduce the accepted offline KNN experiments; never used by the website."""
import argparse
import hashlib
import json
import math
import platform
import sys
from pathlib import Path

import numpy as np
import sklearn
from sklearn.model_selection import KFold, GroupKFold
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.neighbors import KNeighborsRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error
from threadpoolctl import threadpool_limits

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from candidate_catalog import load_catalog

methods=['global_mean','locality_mean','locality_cuisine_mean','legacy_configuration','improved_inputs_only','improved_scaled_candidate_cost']

def features(train,test,method):
    tr=[rows[i] for i in train];te=[rows[i] for i in test]
    encoder=OneHotEncoder(handle_unknown='ignore',sparse_output=False)
    if method=='legacy_configuration':
        # Refit existing structural configuration on disjoint candidates, not the all-data artifact.
        raw=lambda cc:[[c.locality,', '.join(c.cuisines)] for c in cc]
        a=encoder.fit_transform(raw(tr));b=encoder.transform(raw(te))
        costs=np.array([c.cost if c.cost is not None else np.nan for c in tr]);median=float(np.nanmedian(costs))
        a=np.column_stack([a,np.nan_to_num(costs,nan=median)])
        # Historical inference uses a training median, not a supplied budget. Explicit diagnostic only.
        b=np.column_stack([b,np.full(len(te),median)])
        return a,b,dict(training_ids=ids[train].tolist(),category_sizes=[len(v) for v in encoder.categories_],cost_median=median,diagnostic_hidden_median=True)
    a=encoder.fit_transform([[c.locality] for c in tr]);b=encoder.transform([[c.locality] for c in te])
    vocab=sorted({t for c in tr for t in c.cuisine_tokens})
    multi=lambda cc:np.array([[int(t in c.cuisine_tokens) for t in vocab] for c in cc])
    a=np.column_stack([a,multi(tr)]);b=np.column_stack([b,multi(te)])
    detail=dict(training_ids=ids[train].tolist(),category_sizes=[len(v) for v in encoder.categories_],cuisine_vocabulary=vocab,unknown_test_cuisines=sorted({t for c in te for t in c.cuisine_tokens}-set(vocab)),unknown_test_localities=len({c.locality for c in te}-set(encoder.categories_[0])))
    if method=='improved_scaled_candidate_cost':
        # Known candidate attribute, not a query budget; candidate-rating task only.
        costs=np.array([c.cost if c.cost is not None else np.nan for c in tr]);median=float(np.nanmedian(costs))
        def costcols(cc):
            v=np.array([c.cost if c.cost is not None else np.nan for c in cc]);return np.column_stack([np.nan_to_num(v,nan=median),np.isnan(v).astype(float)])
        scaler=StandardScaler();ca=scaler.fit_transform(costcols(tr));cb=scaler.transform(costcols(te));a=np.column_stack([a,ca]);b=np.column_stack([b,cb]);detail.update(cost_median=median,scaler_mean=scaler.mean_.tolist(),scaler_scale=scaler.scale_.tolist())
    assert a.shape[1]==b.shape[1] and np.isfinite(a).all() and np.isfinite(b).all()
    return a,b,detail

def evaluate(splitter,grouped=False):
    predictions={m:np.full(len(rows),np.nan) for m in methods};folds=[]
    splits=splitter.split(ids,y,names) if grouped else splitter.split(ids)
    for fold,(train,test) in enumerate(splits):
        assert not set(ids[train])&set(ids[test])
        if grouped:assert not set(names[train])&set(names[test])
        mean=float(y[train].mean());predictions['global_mean'][test]=mean
        locality={l:float(np.mean([y[i] for i in train if rows[i].locality==l])) for l in {rows[i].locality for i in train}}
        predictions['locality_mean'][test]=[locality.get(rows[i].locality,mean) for i in test]
        groupmean={}
        for i in train:
            for token in rows[i].cuisine_tokens:groupmean.setdefault((rows[i].locality,token),[]).append(y[i])
        groupmean={key:float(np.mean(v)) for key,v in groupmean.items()}
        predictions['locality_cuisine_mean'][test]=[float(np.mean([groupmean[(rows[i].locality,t)] for t in rows[i].cuisine_tokens if (rows[i].locality,t) in groupmean])) if any((rows[i].locality,t) in groupmean for t in rows[i].cuisine_tokens) else locality.get(rows[i].locality,mean) for i in test]
        details={}
        for method in methods[3:]:
            a,b,detail=features(train,test,method)
            model=KNeighborsRegressor(n_neighbors=5,weights='uniform',algorithm='brute',p=2).fit(a,y[train])
            prediction=model.predict(b);assert np.array_equal(prediction,model.predict(b))
            predictions[method][test]=prediction;detail['dimensions']=a.shape[1];details[method]=detail
        folds.append(dict(fold=fold,train_ids=ids[train].tolist(),test_ids=ids[test].tolist(),name_overlap=len(set(names[train])&set(names[test])),details=details))
    metrics={}
    for m,p in predictions.items():
        assert np.isfinite(p).all();mae=float(np.mean(abs(p-y)));rmse=float(np.sqrt(np.mean((p-y)**2)))
        assert math.isclose(mae,mean_absolute_error(y,p)) and math.isclose(rmse,math.sqrt(mean_squared_error(y,p)))
        fold_mae=[float(np.mean(abs(p[[np.where(ids==i)[0][0] for i in f['test_ids']]]-y[[np.where(ids==i)[0][0] for i in f['test_ids']]]))) for f in folds]
        metrics[m]=dict(mae=mae,rmse=rmse,fold_mae=fold_mae)
    return dict(metrics=metrics,folds=folds,prediction_digest=hashlib.sha256(json.dumps({m:p.tolist() for m,p in predictions.items()},sort_keys=True).encode()).hexdigest())


def evaluate_query(rows):
    errors={k:[] for k in ['global_mean','locality_mean','exact_pair_mean','query_knn']};folds=[]
    with threadpool_limits(limits=1):
        for fold,(train,test) in enumerate(KFold(5,shuffle=True,random_state=20261228).split(rows)):
            assert not set(train)&set(test)
            train_rows=[(i,rows[i].locality,t,rows[i].rating) for i in train for t in rows[i].cuisine_tokens]
            test_rows=[(i,rows[i].locality,t,rows[i].rating) for i in test for t in rows[i].cuisine_tokens]
            encoder=OneHotEncoder(handle_unknown='ignore',sparse_output=False)
            a=encoder.fit_transform([[l,t] for _,l,t,_ in train_rows]);b=encoder.transform([[l,t] for _,l,t,_ in test_rows])
            model=KNeighborsRegressor(n_neighbors=5,weights='uniform',algorithm='brute').fit(a,[y for *_,y in train_rows]);pred=model.predict(b)
            assert np.array_equal(pred,model.predict(b))
            global_mean=float(np.mean([rows[i].rating for i in train]))
            locmean={l:float(np.mean([rows[i].rating for i in train if rows[i].locality==l])) for l in {rows[i].locality for i in train}}
            pairmean={(l,t):float(np.mean([y for _,ll,tt,y in train_rows if ll==l and tt==t])) for _,l,t,_ in train_rows}
            by_id={i:{m:[] for m in errors} for i in test}
            for k,(i,l,t,y) in enumerate(test_rows):
                values=dict(global_mean=global_mean,locality_mean=locmean.get(l,global_mean),exact_pair_mean=pairmean.get((l,t),locmean.get(l,global_mean)),query_knn=float(pred[k]))
                for m,v in values.items():by_id[i][m].append(v-y)
            for i,methods in by_id.items():
                for m,e in methods.items():errors[m].append(dict(candidate_id=rows[i].candidate_entity_id,mae=float(np.mean(np.abs(e))),mse=float(np.mean(np.square(e)))))
            folds.append(dict(fold=fold,train_candidates=len(train),test_candidates=len(test),train_memberships=len(train_rows),test_memberships=len(test_rows),candidate_overlap=0,features=a.shape[1]))
    metrics={m:dict(mae=float(np.mean([x['mae'] for x in e])),rmse=math.sqrt(float(np.mean([x['mse'] for x in e])))) for m,e in errors.items()}
    out=dict(completed=True,seed=20261228,folds=folds,metrics=metrics,weighting='Mean error per candidate across its individual-cuisine queries, then mean across 904 candidates. Training memberships expand actual candidates; multiple memberships can affect neighbor weights.',task='Historical rating prediction from locality and exactly one cuisine. All labels are real held-out ratings, not relevance labels.',production_integration=False)
    return out

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir',type=Path,default=Path('analysis-output/knn'))
    args=parser.parse_args();output=args.output_dir.resolve()
    if not output.is_relative_to(ROOT/'analysis-output'):
        parser.error('Place private experimental results under analysis-output/.')
    if any((output/n).exists() for n in ['knn-results.json','query-knn-results.json']):
        parser.error('Choose a new output directory; accepted or previous results are never overwritten.')
    output.mkdir(parents=True,exist_ok=True)
    global rows,y,ids,names
    rows=[c for c in load_catalog().candidates if c.rating_status==c.cuisine_status=='eligible']
    y=np.array([c.rating for c in rows]);ids=np.array([c.candidate_entity_id for c in rows]);names=np.array([' '.join(c.name.casefold().split()) for c in rows])
    print('Evaluating accepted candidate-disjoint and name-grouped methods...',flush=True)
    with threadpool_limits(limits=1):
        primary=evaluate(KFold(n_splits=5,shuffle=True,random_state=20261228))
        repeat=evaluate(KFold(n_splits=5,shuffle=True,random_state=20261228))
        assert primary['prediction_digest']==repeat['prediction_digest'] and primary['metrics']==repeat['metrics']
        sensitivity=evaluate(GroupKFold(n_splits=5),True)
    result=dict(completed=True,seed=20261228,candidates=len(rows),python=platform.python_version(),numpy=np.__version__,sklearn=sklearn.__version__,primary=primary,name_grouped_sensitivity=sensitivity,reproducibility_repeat=True,original_artifact_used_for_independent_testing=False,production_ml=False,relevance_evaluation='Unavailable: no independent relevance labels; observed ratings cannot supply circular ranking ground truth.',limitations=['Candidate full cuisine profile is known for candidate-rating task; only one cuisine is selected by users.','Legacy train-median cost is an explicit historical diagnostic, not an approved inference feature.','Candidate cost is known metadata only in the optional candidate-rating ablation, never a user budget.','Name grouping is conservative sensitivity, not verified physical identity.'])
    query=evaluate_query(rows)
    (output/'knn-results.json').write_text(json.dumps(result,indent=2),encoding='utf8')
    (output/'query-knn-results.json').write_text(json.dumps(query,indent=2),encoding='utf8')
    print(json.dumps(dict(completed=True,candidates=len(rows),primary_repeat_identical=True,models_saved=False,production_ml=False)))


if __name__ == '__main__':
    main()
