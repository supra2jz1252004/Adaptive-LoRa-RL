"""Stream frozen CSV/JSON evidence. Never instantiate a learner or simulator."""
import csv,json,math
from pathlib import Path
from collections import defaultdict
from . import BUILDS,Q_MODEL,DCTS_MODEL,UCB_MODEL,CONTROLLERS,labels
from .integrity import ROOT,verify_frozen,read_json,digest
def decode_row(row):
    out={}
    for k,v in row.items():
        if k=='received_mask' or k.endswith('_version'):out[k]=v;continue # Preserve masks and textual versions.
        if v=='':out[k]=None;continue
        try:out[k]=json.loads(v)
        except (ValueError,TypeError):out[k]=v
    return out
def table(path,predicate=None):
    with Path(path).open(encoding='utf-8',newline='') as f:
        return [decode_row(r) for r in csv.DictReader(f) if predicate is None or predicate(r)]
def evidence(row):
    if row.get('provenance')!='SIMULATED' or row.get('split')!='TEST':raise ValueError('Only frozen simulated TEST rows accepted')
    if row.get('simulator_version')!='4.0' or row.get('reward_version')!='4.0' or row.get('action_catalog_version')!='legacy72-v1':raise ValueError('Row version mismatch')
    if 'complete' in row and (not row['complete'] or row['censored']):raise ValueError('Incomplete/censored row not admitted')
def descriptor(phase,mid,payload):
    m=payload['model'];size=m['window_size']
    if phase=='Phase6':controller='PRIMARY_Q';variant=f'Q_GAMMA_{m["gamma"]}_WINDOW_{size}'
    else:controller='PRIMARY_DCTS' if m['algorithm']=='DCTS_V1' else 'DCUCB';variant=f'{m["algorithm"]}_LAMBDA_{m["discount"]}_WINDOW_{size}'
    return dict(controller=controller,variant=variant,source_phase=phase,source_model_id=mid,window_size=size,
                primary=mid in (Q_MODEL,DCTS_MODEL,UCB_MODEL),learner_seed=m['learner_seed'],epoch=m['epoch'],
                gamma=m.get('gamma'),discount=m.get('discount'))
def load(root=ROOT):
    root=Path(root);frozen=verify_frozen(root);p5=root/'Results/Phase5'/BUILDS['Phase5']
    best=read_json(p5/'frozen_best_fixed.json')
    if best['action_id']!=66 or best['selection_split']!='TRAIN' or best['training_seeds']!=list(range(1000,1012)):raise ValueError('Fixed selection changed')
    split=read_json(p5/'split_manifest.json');sessions={r['session_id']:r for r in split['sessions'] if r['split']=='TEST'}
    if sorted(r['seed'] for r in sessions.values())!=list(range(3000,3012)):raise ValueError('TEST sessions changed')
    tapes={}
    with (p5/'common_random_tapes.jsonl').open(encoding='utf-8') as file:
        for line in file:
            t=json.loads(line)
            if t['split']!='TEST':continue
            if t['session_id'] in tapes or len(t['variates'])!=360 or digest(t['variates'])!=t['channel_sha256']:raise ValueError('Invalid saved channel tape')
            tapes[t['session_id']]=t
    if set(tapes)!=set(sessions):raise ValueError('Missing or extra TEST channel')
    bundles={}
    def add(rows,kind,phase):
        for row in rows:
            evidence(row);sid=row['session_id']
            if sid not in sessions or row['seed']!=sessions[sid]['seed'] or row['scenario']!=sessions[sid]['scenario']:raise ValueError('Unpaired session identity')
            if kind!='recovery' and row['channel_sha256']!=tapes[sid]['channel_sha256']:raise ValueError('Unpaired channel hash')
            size=row['window_size']
            if phase=='Phase5':
                c=row['controller'];c='BEST_FIXED_TRAIN_SELECTED_66' if c=='BEST_FIXED_TRAIN_SELECTED' else c
                if c not in CONTROLLERS[:5]:raise ValueError('Unknown baseline')
                desc=dict(controller=c,variant=f'{c}_WINDOW_{size}',source_phase=phase,source_model_id=None,window_size=size,primary=size==10,
                          learner_seed=None,epoch=None,gamma=None,discount=None)
            else:desc=descriptor(phase,row['model_id'],frozen['models'][row['model_id']])
            key=desc['variant'];entry=bundles.setdefault(key,dict(**desc,sessions=[],windows=[],recovery=[]))
            entry[kind].append(row)
    for phase in ['Phase5','Phase6','Phase6B']:
        p=root/'Results'/phase/BUILDS[phase];prefix='' if phase=='Phase5' else 'test_'
        mids={mid for mid in frozen['models'] if (root/f'Learned_Models/{phase}/{mid}.json').exists()} if phase!='Phase5' else set()
        def keep(r):return r['split']=='TEST' and (phase=='Phase5' or r.get('model_id') in mids)
        for name,kind in [(prefix+'session_summary.csv','sessions'),(prefix+'window_results.csv','windows'),('recovery_events.csv','recovery')]:add(table(p/name,keep),kind,phase)
    for bundle in bundles.values():
        records=bundle['sessions'];size=bundle['window_size']
        if len(records)!=12 or {r['session_id'] for r in records}!=set(sessions):raise ValueError('Incomplete/duplicate controller-session group')
        grouped=defaultdict(list)
        for r in bundle['windows']:grouped[r['session_id']].append(r)
        if set(grouped)!=set(sessions):raise ValueError('Window-session mismatch')
        for sid,rows in grouped.items():
            rows.sort(key=lambda r:r['window_index'])
            if [r['window_index'] for r in rows]!=list(range(1,360//size+1)):raise ValueError('Missing/duplicate/nonchronological windows')
            for i,r in enumerate(rows):
                if r['first_attempt']!=i*size+1 or r['last_attempt']!=(i+1)*size or r['attempts']!=size:raise ValueError('Attempt boundaries differ')
                if len(r['received_mask'])!=size or set(r['received_mask'])-{'0','1'}:raise ValueError('Invalid received mask')
                if r['regime']!=sessions[sid]['regimes'][i*size//60]:raise ValueError('Regime schedule differs')
            if sum(r['attempts'] for r in rows if r['regime']=='OUTAGE')!=60 or any(r['received'] for r in rows if r['regime']=='OUTAGE'):raise ValueError('Forced outage was altered')
    if len(bundles)!=26:raise ValueError('Expected 15 baseline + 5 Q + 6 bandit representative groups')
    primary=[next(b for b in bundles.values() if b['controller']==c and b['primary']) for c in CONTROLLERS]
    frozen.update(bundles=bundles,primary=primary,sessions=sessions,tape_identities={s:t['channel_sha256'] for s,t in tapes.items()},root=root)
    return frozen
