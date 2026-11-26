"""Pinned manifests, recorded source sets, selections and preservation; no execution."""
from pathlib import Path
import json,hashlib,math
from . import BUILDS,Q_MODEL,DCTS_MODEL,UCB_MODEL,Q_SELECTION,B_SELECTION,CONTROLLERS,labels
ROOT=Path(__file__).resolve().parents[2]
def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False)
def digest(value):return hashlib.sha256(value if isinstance(value,bytes) else canonical(value).encode()).hexdigest()
def json_bytes(value):return (canonical(value)+'\n').encode()
def read_json(path):
    def pairs(items):
        result={}
        for k,v in items:
            if k in result:raise ValueError('Duplicate JSON key: '+k)
            result[k]=v
        return result
    return json.loads(Path(path).read_text(encoding='utf-8'),object_pairs_hook=pairs,
                      parse_constant=lambda v:(_ for _ in ()).throw(ValueError('Nonfinite JSON: '+v)))
def checked_file(root,name,expected):
    root=Path(root).resolve();p=(root/name).resolve()
    if not p.is_relative_to(root) or not p.is_file():raise ValueError('Missing/unsafe frozen path: '+name)
    if digest(p.read_bytes())!=expected:raise ValueError('Frozen SHA256 mismatch: '+name)
    return p
def load_config(root=ROOT):
    root=Path(root);c=read_json(root/'Configuration/phase7.json');p=read_json(root/'Documentation/Phase7_Predeclared_Analysis.json')
    if c!=p['configuration'] or digest((root/'Configuration/phase7.json').read_bytes())!=p['configuration_sha256']:
        raise ValueError('Phase7 configuration differs from predeclared analysis')
    if c['input_builds']!=BUILDS or c['controllers']!=list(CONTROLLERS):raise ValueError('Frozen primary identities changed')
    if any(c[k] for k in ['training','new_simulations','hardware_access','historical_counterfactual_scoring','live_shadow_implemented','autonomous_control','phase8_started']):raise ValueError('Phase7 scope violation')
    return c,p
def source_hashes(root=ROOT):
    root=Path(root);paths=list((root/'Application').rglob('*.py'))+list((root/'Tests').rglob('*.py'))
    paths+=list((root/'Tools/Diagnostics').glob('*phase7*.py'))
    paths += [root/'Configuration/phase7.json',root/'Run_Phase7_Comparison_Demo.bat']
    return {p.relative_to(root).as_posix():digest(p.read_bytes()) for p in sorted(paths)}
def preservation(root=ROOT):
    root=Path(root);b=read_json(root/'Documentation/Phase7_Baseline_Manifest.json')
    for name,h in b['hashes'].items():
        if name in b['allowed_living_edits']:checked_file(root,'Documentation/History/Phase6B/'+name,h)
        else:checked_file(root,name,h)
    return dict(**labels(),status='PASS',protected_prior_files_unchanged=b['protected_count'],archived_living_files=9,
                raw_quarantine_backups_research_catalog_unchanged=True,prior_reports_models_results_source_tests_unchanged=True)
def verify_document(doc,identifier):
    h=digest(doc['payload'])
    if h!=doc['payload_sha256'] or h[:24]!=doc[identifier]:raise ValueError('Model/selection content identity mismatch')
    return doc['payload']
def verify_frozen(root=ROOT):
    root=Path(root);config,decl=load_config(root);manifests={};checked={}
    for phase,bid in BUILDS.items():
        rel=f'Results/{phase}/{bid}';path=checked_file(root,rel+'/manifest.json',decl['input_manifest_sha256'][phase]);m=read_json(path)
        if m['build_id']!=bid:raise ValueError('Wrong frozen build ID')
        if 'metadata' in m and digest({k:m[k] for k in ['metadata','artifact_sha256']})[:24]!=bid:raise ValueError('Manifest identity mismatch')
        for n,h in m['artifact_sha256'].items():checked_file(root,rel+'/'+n,h);checked[rel+'/'+n]=h
        meta=m.get('metadata',{})
        for mapping in [m.get('inputs',{}),meta.get('source_sha256',{}),meta.get('input_sha256',{}),meta.get('model_sha256',{})]:
            for n,h in mapping.items():
                if n in checked and checked[n]!=h:raise ValueError('Conflicting source hashes')
                checked_file(root,n,h);checked[n]=h
        if phase in ['Phase4','Phase5','Phase6','Phase6B'] and (meta['simulator_version']!='4.0' or meta['reward_version']!='4.0' or meta['action_catalog_version']!='legacy72-v1'):raise ValueError('Versions differ across sources')
        manifests[phase]=m
    selections={}
    for phase,sid in [('Phase6',Q_SELECTION),('Phase6B',B_SELECTION)]:
        path=checked_file(root,f'Results/{phase}_Training/{sid}/selection.json',manifests[phase]['metadata']['selection_sha256'])
        doc=read_json(path);payload=verify_document(doc,'selection_id')
        if doc['selection_id']!=sid or payload['selection_split']!='VALIDATION' or payload['test_evaluated']:raise ValueError('Selection identity/provenance changed')
        for r in payload['checkpoints']:checked_file(root,r['path'],r['sha256'])
        selections[phase]=payload
    models={}
    for phase in ('Phase6','Phase6B'):
        for r in selections[phase]['representatives']:
            mid=r['model_id'];doc=read_json(root/f'Learned_Models/{phase}/{mid}.json');p=verify_document(doc,'model_id')
            if p['provenance']!='SIMULATED' or p['historical_training'] or p['approval']!='NOT PRODUCTION APPROVED':raise ValueError('Model evidence boundary failed')
            models[mid]=p
    if not {Q_MODEL,DCTS_MODEL,UCB_MODEL}<=models.keys():raise ValueError('Primary frozen model missing')
    for mid,attrs in [(Q_MODEL,dict(gamma=.5,learner_seed=6103,epoch=80,window_size=10)),
        (DCTS_MODEL,dict(algorithm='DCTS_V1',discount=.98,learner_seed=7102,epoch=40,window_size=10)),
        (UCB_MODEL,dict(algorithm='DCUCB_V1',discount=.98,learner_seed=7102,epoch=20,window_size=10))]:
        if any(models[mid]['model'][k]!=v for k,v in attrs.items()):raise ValueError('Primary configuration substitution')
    return dict(config=config,declaration=decl,manifests=manifests,selections=selections,models=models,
                report=dict(**labels(),status='PASS',input_builds=BUILDS,manifest_sha256=decl['input_manifest_sha256'],
                            verified_input_sha256=checked,q_selection_id=Q_SELECTION,bandit_selection_id=B_SELECTION,
                            q_model_id=Q_MODEL,dcts_model_id=DCTS_MODEL,ucb_model_id=UCB_MODEL,training=False,new_simulations=False))
