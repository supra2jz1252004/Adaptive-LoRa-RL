"""Faculty display of saved frozen posterior decisions and paired TEST evidence."""
import argparse
import json
from pathlib import Path
import re
from Application.Data_Pipeline.core import digest
from Application.Learning.publication import table
from .protocol import ROOT
from .persistence import load_model

def load_build(root=ROOT,identifier=None):
    root=Path(root).resolve();base=root/'Results/Phase6B';pointer=None
    if identifier is None:
        pointer=json.loads((base/'ACTIVE.json').read_text(encoding='utf-8'));identifier=pointer['build_id']
    if not isinstance(identifier,str) or not re.fullmatch('[0-9a-f]{24}',identifier): raise ValueError('Invalid Phase6B build ID')
    dest=base/identifier;raw=(dest/'manifest.json').read_bytes();manifest=json.loads(raw)
    if pointer and digest(raw)!=pointer['manifest_sha256']: raise ValueError('Active manifest changed')
    if manifest['build_id']!=identifier or digest(dict(metadata=manifest['metadata'],artifact_sha256=manifest['artifact_sha256']))[:24]!=identifier:
        raise ValueError('Build identity mismatch')
    for name,sha in manifest['artifact_sha256'].items():
        if Path(name).name!=name or '/' in name or '\\' in name or digest((dest/name).read_bytes())!=sha:
            raise ValueError('Artifact integrity mismatch')
    return dest,manifest

def render(root=ROOT,identifier=None,session='test_3000_gradual',limit=36,training_summary=False):
    dest,manifest=load_build(root,identifier)
    summary=json.loads((dest/'summary.json').read_text(encoding='utf-8'));model,doc=load_model(dest/'primary_model.json')
    lines=['PHASE 6B - CONTEXTUAL BANDIT','SIMULATED - NOT PHYSICAL MEASUREMENT',
        'SIMULATION-TRAINED / NOT PRODUCTION APPROVED',f'Build: {dest.name}',
        f'Frozen DCTS: learner {model.learner_seed}, epoch {model.epoch}, lambda {model.discount}, window {model.window_size}',
        'No retraining, posterior updates, forgetting or random exploration during this saved replay.','']
    if training_summary:
        rows=table(dest/'checkpoint_summary.csv')
        lines.append('Algorithm epoch | VALIDATION PDR / target windows | contexts / cells | effective count | selected')
        for rep in summary['representative_results']:
            if rep['window_size']!=10 or rep['discount']!=.98: continue
            for r in rows:
                if (r['algorithm'],r['window_size'],r['discount'],r['learner_seed'])!=(rep['algorithm'],10,.98,rep['learner_seed']): continue
                marker='SELECTED' if r['model_id']==rep['model_id'] else 'diagnostic only' if r['diagnostic_only'] else ''
                lines.append(f"{r['algorithm']} {r['epoch']:3d} | {r['simulated_pdr_mean']:.2%} / {r['target_window_fraction_mean']:.2%} | {r['contexts_visited']}/12 / {r['context_action_cells_updated']}/288 | {r['effective_evidence_total']:.4f} | {marker}")
        lines.append('Q checkpoints at epochs 25/75 were not saved; sample-efficiency table shows actual neighboring checkpoints, without interpolation.')
    else:
        rows=[r for r in table(dest/'demo_trace.csv') if r['session_id']==session]
        if not rows: raise ValueError('Unknown saved TEST session')
        lines += ['Saved paired TEST session: '+session,'Window 1 uses #1 to obtain the first context; it is counted but not learned.']
        reasons={'NO_LEARNED_EVIDENCE_CHEAPEST':'no learned evidence; lowest-cost permitted action',
            'CHEAPEST_RELIABILITY_FEASIBLE':'cheapest action meeting the posterior-mean and evidence gate',
            'NO_FEASIBLE_ARM_HIGHEST_POSTERIOR_MEAN':'no action met the evidence gate; highest posterior mean'}
        for row in rows[:limit]:
            lines.append(f"W{row['window_index']:02d} applied #{row['action_id']} | PDR {row['pdr']:.0%} | reward {row['reward']:.3f} | theoretical ToA {row['theoretical_airtime_ms']:.3f} ms")
            if row['terminal']: continue
            c=row['context_after'];decision=model.decision(c)
            if decision['action_id']!=row['recommended_next_action']: raise ValueError('Saved action differs from frozen posterior')
            p=row['context_after_components'];bins=['[0,.5)','[.5,.9)','[.9,1)','{1}'];bursts=['0','1-2','>=3']
            lines.append(f"  Context {c}: PDR {bins[p['pdr_bin']]}; trailing loss {bursts[p['burst_bin']]}; current #{row['action_id']} (metadata only)")
            wanted={1,27,63,66,decision['action_id']}
            for candidate in decision['candidates']:
                if candidate['action_id'] not in wanted: continue
                lines.append(f"  #{candidate['action_id']:2d}: mean {candidate['posterior_mean']:.4f}; evidence {candidate['effective_evidence']:.6f}; cost {candidate['cost']:.4f}; feasible {'YES' if candidate['feasible'] else 'NO'}")
            lines.append(f"  Select #{decision['action_id']} for NEXT window: {reasons[decision['reason']]}. No reliability guarantee.")
        baseline=[r for r in table(dest/'frozen_phase5_session_summary.csv') if r['session_id']==session and r['window_size']==10]
        q=[dict(r,controller='PRIMARY_Q') for r in table(dest/'frozen_phase6_test_session_summary.csv')
           if r['session_id']==session and r['model_id']==summary['primary_q_model_id']]
        bandit=[r for r in table(dest/'test_session_summary.csv') if r['session_id']==session and
                r['model_id'] in (summary['primary']['model_id'],summary['secondary']['model_id'])]
        lines+=['','COMPLETE SAVED SESSION - includes all windows even when display is limited',
            'Controller                      PDR    Target windows  Airtime ms  Switches  Mean reward']
        for row in baseline+q+bandit:
            lines.append(f"{row['controller']:<30} {row['simulated_pdr']:6.1%}  {row['target_window_fraction']:6.1%}       {row['mean_theoretical_airtime_ms']:9.3f}    {row['switches']:3d}     {row['mean_reward']:7.3f}")
    lines+=['','Full comparison: PHASE_6B_REPORT.md. NO FINAL ALGORITHM WINNER. STOP FOR REVIEW.']
    return '\n'.join(lines)+'\n'

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--build');parser.add_argument('--session',default='test_3000_gradual')
    parser.add_argument('--limit',type=int,default=36);parser.add_argument('--training-summary',action='store_true');args=parser.parse_args()
    if args.limit<1: parser.error('Positive display limit required')
    print(render(identifier=args.build,session=args.session,limit=args.limit,training_summary=args.training_summary))

if __name__=='__main__':
    from .guards import offline_guard
    try:
        with offline_guard(): main()
    except (OSError,ValueError) as error: raise SystemExit('Offline Phase6B demo stopped: '+str(error))
