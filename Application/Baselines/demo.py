"""Faculty console replay of a verified, paired SIMULATED benchmark session."""
import argparse
import csv
import io
import json
from pathlib import Path
import re
from Application.Data_Pipeline.core import digest
from .protocol import ROOT


def load_build(root,identifier=None):
    base=Path(root).resolve()/'Results/Phase5'
    pointer=None
    if identifier is None:
        pointer=json.loads((base/'ACTIVE.json').read_text(encoding='utf-8'));identifier=pointer['build_id']
    if not isinstance(identifier,str) or not re.fullmatch('[0-9a-f]{24}',identifier):
        raise ValueError('A valid Phase 5 build ID is required')
    dest=base/identifier
    raw=(dest/'manifest.json').read_bytes()
    if pointer and digest(raw)!=pointer['manifest_sha256']:raise ValueError('Active manifest hash mismatch')
    manifest=json.loads(raw)
    identity=dict(metadata=manifest['metadata'],artifact_sha256=manifest['artifact_sha256'])
    if digest(identity)[:24]!=identifier or manifest['build_id']!=identifier:raise ValueError('Build identity mismatch')
    for name,sha in manifest['artifact_sha256'].items():
        if Path(name).name!=name or digest((dest/name).read_bytes())!=sha:
            raise ValueError('Immutable benchmark artifact mismatch')
    return dest,manifest


def render(root=ROOT,identifier=None,size=10,session_id=None,limit=36):
    dest,manifest=load_build(root,identifier)
    rows=list(csv.DictReader(io.StringIO((dest/'window_results.csv').read_text(encoding='utf-8'))))
    available=[r for r in rows if r['split']=='TEST' and int(r['window_size'])==size]
    session_id=session_id or available[0]['session_id']
    selected=[r for r in available if r['session_id']==session_id]
    if not selected:raise ValueError('No matching held-out simulated session')
    rule=[r for r in selected if r['controller']=='RULE_HYSTERESIS_V1']
    cheap=[r for r in selected if r['controller']=='FIXED_ID_1']
    lines=['PHASE 5 - SIMULATED BASELINE COMPARISON','NOT PHYSICAL MEASUREMENT',
           f'Build: {dest.name} | Saved paired TEST session: {session_id} | Window: {size} attempts',
           'Decisions use the just-closed window and affect the next window. No learner. No physical reliability claim.','']
    for fixed,adaptive in list(zip(cheap,rule))[:limit]:
        terminal=' [terminal recommendation; NOT APPLIED]' if adaptive['terminal_recommendation_unapplied']=='true' else ''
        lines.append(f"W{int(adaptive['window_index']):02d} {adaptive['regime']:<11} | Fixed #1 PDR {float(fixed['pdr']):5.0%} cost {float(fixed['normalized_cost']):.3f} reward {float(fixed['reward']):6.3f} | Rule #{adaptive['action_id']:>2} PDR {float(adaptive['pdr']):5.0%} -> {adaptive['decision_reason']} #{adaptive['recommended_next_action']} (bad={adaptive['decision_bad_streak']}, good={adaptive['decision_good_streak']}, dwell={adaptive['decision_dwell']}){terminal}")
    summaries=list(csv.DictReader(io.StringIO((dest/'session_summary.csv').read_text(encoding='utf-8'))))
    selected=[r for r in summaries if r['session_id']==session_id and int(r['window_size'])==size]
    lines+=['','SINGLE SIMULATED SESSION SUMMARY - full session even if display is limited',
            'Controller                     PDR    Target windows   Airtime/packet   Switches   Mean reward']
    for r in selected:
        lines.append(f"{r['controller']:<29} {float(r['simulated_pdr']):6.1%}     {float(r['target_window_fraction']):6.1%}       {float(r['mean_theoretical_airtime_ms']):8.3f} ms    {int(r['switches']):3d}      {float(r['mean_reward']):7.3f}")
    lines+=['','Full multi-session held-out results: PHASE_5_REPORT.md. No final algorithm winner. STOP FOR REVIEW.']
    return '\n'.join(lines)+'\n'


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build');parser.add_argument('--session');parser.add_argument('--window',type=int,choices=[5,10,20],default=10)
    parser.add_argument('--limit',type=int,default=36);args=parser.parse_args()
    if args.limit<1:parser.error('--limit must be positive')
    print(render(identifier=args.build,size=args.window,session_id=args.session,limit=args.limit))


if __name__=='__main__':
    try:main()
    except (OSError,ValueError) as error:raise SystemExit('Offline demo stopped: '+str(error))
