"""Console faculty demos with no transport imports, writes or hardware access."""
import argparse
import json
from pathlib import Path
from .reward import RewardConfig, RewardModel
from Application.Replay.archive import Phase2Archive
from Application.Replay.environment import ObservedReplay
from Application.Simulation.environment import SimulatedEnvironment

ROOT = Path(__file__).resolve().parents[2]


def display(result):
    w, a, s = result['outcome'], result['action'], result['state_after']
    return '\n'.join([
        'PHASE 4 OFFLINE REPLAY' if result['provenance']=='OBSERVED_REPLAY' else 'SIMULATED - NOT PHYSICAL MEASUREMENT',
        f"Mode: {result['provenance']} | Session: {result.get('session_id', 'SYNTHETIC')} | Run: {result.get('run_id', 'SYNTHETIC')}",
        f"Window: {w['window_id']} | target {w['target_attempts']} attempts | complete={w['complete']} censored={w['censored']}",
        f"Configuration #{a['catalog_id']}: SF{a['sf']} / BW{a['bandwidth_khz']} / CR{a['coding_rate']} / {a['tx_power_dbm']} dBm",
        f"Received: {w['received']}/{w['attempts']} | recorded PDR: {w['pdr_observed']:.1%} (no long-term confidence claim)",
        f"Mean RSSI: {w['mean_rssi']} | Mean SNR: {w['mean_snr']} | trailing loss burst: {s['current_loss_burst']}",
        f"Cost: {result['cost']['normalized_cost']:.6f} | theoretical airtime: {result['cost']['airtime']['airtime_ms']:.3f} ms at assumed {result['cost']['payload_bytes']} bytes" if result['cost']['normalized_cost'] is not None else 'Cost: UNKNOWN',
        f"Reward: {result['reward']['value']} | status: {result['reward']['status']}",
        'Provenance: OBSERVED HISTORICAL / EXPLORATORY' if result['provenance']=='OBSERVED_REPLAY' else 'Provenance: SIMULATED / UNCALIBRATED SCENARIO',
        '',
    ])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode', choices=['observed', 'simulated'], default='observed')
    parser.add_argument('--window', type=int, choices=[5, 10, 20], default=10)
    parser.add_argument('--run', help='Historical run ID; default first non-pilot run')
    parser.add_argument('--limit', type=int, default=6)
    parser.add_argument('--seed', type=int, default=42)
    args = parser.parse_args(argv)
    if args.limit < 1:
        parser.error('--limit must be positive')
    settings = json.loads((ROOT/'Configuration/phase4.json').read_text(encoding='utf-8'))
    reward = RewardModel(RewardConfig(**settings['reward']))
    if args.mode == 'observed':
        archive = Phase2Archive(ROOT)
        run_id = args.run or archive.windows(args.window)[0]['source_run_id']
        env = ObservedReplay(archive, run_id, size=args.window, reward=reward)
        if env.done:
            print(json.dumps(env.get_provenance(), indent=2))
            print('No admissible windows; pilot/unknown evidence retained in iter_evidence().')
        shown = 0
        while shown < args.limit and not env.done:
            result = env.step_observed()
            if result['status']=='BOUNDARY':
                print('SAFE SEGMENT BOUNDARY: clearing state history')
                env.advance_boundary()
                continue
            print(display(result))
            shown += 1
    else:
        env = SimulatedEnvironment(seed=args.seed, size=args.window, reward=reward)
        tape = settings['simulation_demo_action_tape']
        print('Prescribed API exercise tape, no action-selection algorithm or benchmark.')
        for i in range(min(args.limit, len(env.schedule))):
            print(display(env.step(tape[i % len(tape)])))
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, ValueError) as error:
        raise SystemExit('Offline demo stopped: ' + str(error))
