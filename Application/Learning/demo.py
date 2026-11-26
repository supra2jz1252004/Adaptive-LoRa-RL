"""Faculty replay of frozen Q decisions and saved TEST outcomes; never trains."""
import argparse
import json
from pathlib import Path
import re
from Application.Data_Pipeline.core import digest
from .protocol import ROOT
from .q_persistence import load_model
from .publication import table

def load_build(root=ROOT,identifier=None):
    root=Path(root).resolve();base=root/'Results/Phase6';pointer=None
    if identifier is None:
        pointer=json.loads((base/'ACTIVE.json').read_text(encoding='utf-8'));identifier=pointer['build_id']
    if not isinstance(identifier,str) or not re.fullmatch('[0-9a-f]{24}',identifier):raise ValueError('Invalid Phase6 build ID')
    dest=base/identifier;raw=(dest/'manifest.json').read_bytes();manifest=json.loads(raw)
    if pointer and digest(raw)!=pointer['manifest_sha256']:raise ValueError('Active manifest changed')
    if manifest['build_id']!=identifier or digest(dict(metadata=manifest['metadata'],artifact_sha256=manifest['artifact_sha256']))[:24]!=identifier:
        raise ValueError('Build identity changed')
    for name,sha in manifest['artifact_sha256'].items():
        if Path(name).name!=name or digest((dest/name).read_bytes())!=sha:raise ValueError('Artifact integrity mismatch')
    return dest,manifest

def render(root=ROOT,identifier=None,session='test_3000_gradual',limit=36,training_summary=False):
    dest,manifest=load_build(root,identifier);summary=json.loads((dest/'summary.json').read_text(encoding='utf-8'))
    model,doc=load_model(dest/'primary_model.json')
    lines=['PHASE 6 - TABULAR Q-LEARNING','SIMULATED - NOT PHYSICAL MEASUREMENT',
        'SIMULATION-TRAINED / NOT PRODUCTION APPROVED',f'Build: {dest.name}',
        f'Frozen model: learner {model.learner_seed}, epoch {model.epoch}, gamma {model.gamma}, window {model.window_size}',
        'Evaluation epsilon = 0; no updates or retraining. No contextual bandit.','']
    if training_summary:
        curves=[r for r in table(dest/'training_curve.csv') if r['learner_seed']==model.learner_seed and r['gamma']==model.gamma and r['window_size']==10]
        checkpoints=[r for r in table(dest/'checkpoint_summary.csv') if r['learner_seed']==model.learner_seed and r['gamma']==model.gamma and r['window_size']==10]
        lines.append('Epoch | epsilon end | TRAIN reward | VALIDATION PDR / target windows | visited states / pairs')
        for row in checkpoints:
            train=next(r for r in curves if r['epoch']==row['epoch'])
            marker=' SELECTED' if row['epoch']==model.epoch else ''
            lines.append(f"{row['epoch']:3d} | {train['epsilon_last']:.4f} | {train['mean_reward']:.4f} | {row['simulated_pdr_mean']:.2%} / {row['target_window_fraction_mean']:.2%} | {row['states_visited']}/288 / {row['state_action_pairs_visited']}/6912{marker}")
    else:
        rows=[r for r in table(dest/'demo_trace.csv') if r['session_id']==session]
        if not rows:raise ValueError('Unknown saved TEST session')
        lines+=['Saved paired TEST session: '+session,'First full window uses #1 only to obtain an observation; no fake initial PDR or Q update.']
        for i,row in enumerate(rows[:limit]):
            lines.append(f"W{row['window_index']:02d} {row['regime']} | applied #{row['action_id']} | PDR {row['pdr']:.0%}, reward {row['reward']:.3f}, theoretical ToA {row['theoretical_airtime_ms']:.3f} ms")
            if not row['terminal']:
                state=row['state_after'];parts=row['state_after_components'];top=model.top(state)
                if model.choose(state)!=row['recommended_next_action']:raise ValueError('Saved decision differs from frozen model')
                bins=['[0,0.50)','[0.50,0.90)','[0.90,1.00)','{1.00}'];bursts=['0','1-2','>=3']
                lines.append(f"  Closed state {state}: PDR {bins[parts['pdr_bin']]}; trailing loss {bursts[parts['burst_bin']]}; current #{parts['current_action']}")
                lines.append('  Top Q: '+', '.join(f"#{v['action_id']}={v['q']:.4f} (visits {v['visits']})" for v in top))
                lines.append(f"  Select #{row['recommended_next_action']} for NEXT window: maximum Q, then lower cost/ID; epsilon=0.")
        baseline=[r for r in table(dest/'frozen_phase5_session_summary.csv') if r['session_id']==session and r['window_size']==10]
        q=next(r for r in table(dest/'test_session_summary.csv') if r['session_id']==session and r['model_id']==doc['model_id'])
        lines+=['','SINGLE SAVED TEST SESSION - complete session even if display limited',
            'Controller                      PDR    Target windows  Airtime ms   Switches  Mean reward']
        for row in baseline+[q]:
            lines.append(f"{row['controller']:<30} {row['simulated_pdr']:6.1%}  {row['target_window_fraction']:6.1%}          {row['mean_theoretical_airtime_ms']:8.3f}    {row['switches']:3d}      {row['mean_reward']:7.3f}")
    lines+=['','Full held-out comparison: PHASE_6_REPORT.md. NO FINAL ALGORITHM WINNER. STOP FOR REVIEW.']
    return '\n'.join(lines)+'\n'

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--build');parser.add_argument('--session',default='test_3000_gradual')
    parser.add_argument('--limit',type=int,default=36);parser.add_argument('--training-summary',action='store_true');args=parser.parse_args()
    if args.limit<1:parser.error('Positive limit required')
    print(render(identifier=args.build,session=args.session,limit=args.limit,training_summary=args.training_summary))

if __name__=='__main__':
    from .guards import offline_guard
    try:
        with offline_guard():main()
    except (OSError,ValueError) as error:raise SystemExit('Offline demo stopped: '+str(error))
