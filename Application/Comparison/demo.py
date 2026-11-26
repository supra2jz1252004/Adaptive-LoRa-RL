"""A short faculty presentation of saved, verified Phase7 artifacts; no computation of policies."""
import argparse,re
from pathlib import Path
from . import NOTICE,CONTROLLERS,labels
from .integrity import ROOT,read_json,digest,checked_file
def load_build(root=ROOT,build=None):
    root=Path(root)
    pointer=read_json(root/'Results/Phase7/ACTIVE.json')
    bid=build or pointer['build_id']
    if not isinstance(bid,str) or re.fullmatch('[0-9a-f]{24}',bid) is None:raise ValueError('Invalid build ID')
    p=root/'Results/Phase7'/bid;m=read_json(p/'manifest.json')
    if m['build_id']!=bid or digest({k:m[k] for k in ['metadata','artifact_sha256']})[:24]!=bid:raise ValueError('Comparison manifest identity mismatch')
    if build is None and digest((p/'manifest.json').read_bytes())!=pointer['manifest_sha256']:raise ValueError('Comparison pointer changed')
    for name,h in m['artifact_sha256'].items():checked_file(p,name,h)
    for phase,h in m['metadata']['input_manifest_sha256'].items():checked_file(root,f'Results/{phase}/{m["metadata"]["input_builds"][phase]}/manifest.json',h)
    return p,m
def render_summary(summary,build_id):
    rows=summary['primary']
    if [r['controller'] for r in rows]!=list(CONTROLLERS):raise ValueError('Incomplete primary comparison')
    out=['PHASE 7 - OFFLINE ALGORITHM COMPARISON',NOTICE,'NO PHYSICAL RELIABILITY GUARANTEE. NO AUTONOMOUS DEPLOYMENT APPROVAL.',
         'Build: '+build_id,'Retrospective synthesis: TEST was examined in earlier phases. No training or new simulation.','',
         'Controller                         PDR     Target    ZeroRX   ToA ms  Switches/session  Reward']
    for r in rows:out.append(f"{r['controller']:<32} {100*r['pdr']:6.3f}% {100*r['target_fraction']:6.3f}% {r['zero_rx_windows']:7d} {r['mean_airtime_ms']:9.3f} {r['switches_per_session']:9.2f}      {r['mean_reward']:7.4f}")
    out+=['','Each row: 4320 attempts, 432 windows, 12 paired TEST sessions. Forced OUTAGE is retained.',
        'Fixed #27 matches/exceeds primary Q/DCTS aggregate delivery at lower airtime and zero switches.',
        'Q changes on 382/420 decisions. Its current-action state, no dwell and uncharged switches matter.',
        'DCTS has 0 feasible cells: 417 highest-mean fallbacks and 3 negligible-evidence cheapest choices.',
        'Global lambda .98 retains only 50 effective observations across the entire 288-cell model.',
        'UCB is cheapest here, but poor delivery and narrow coverage prevent an overall-superiority claim.',
        'Fixed #63/#66 deliver more at substantially greater airtime; #66 leads the observed reliability metrics.',
        'Rule is the explainable adaptive reference, with five switches/session and mixed fixed-baseline trade-offs.',
        'Observed 90% success within a short window is not a confidence-supported reliability guarantee.',
        'Physical denominators, recovery, production LDRO, switching/energy and independent routes/days remain open.',
        '', 'PRELIMINARY RESEARCH CONCLUSION',
        'References: economical fixed #27; high-reliability/high-airtime #66 and #63; explainable rule.',
        'Keep Q and DCTS as research comparators. Do not promote a sensitivity or tune from reused TEST.',
        'Future SHADOW may display fixed/rule/Q/bandit recommendations side by side, with no commands or updates.',
        'Offline demo ready; real receiver adapter not implemented/qualified; autonomous switching not approved.',
        'NO RELIABILITY-QUALIFIED WINNER', 'NO PHYSICALLY VALIDATED ALGORITHM WINNER', 'STOP FOR REVIEW. PHASE 8 NOT STARTED.']
    return '\n'.join(out)+'\n'
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--build');a=p.parse_args();out,_=load_build(ROOT,a.build)
    print(render_summary(read_json(out/'summary.json'),out.name),end='')
if __name__=='__main__':
    from .guards import offline_guard
    try:
        with offline_guard():main()
    except (OSError,ValueError,KeyError) as error:raise SystemExit('Saved Phase7 comparison unavailable: '+str(error))
