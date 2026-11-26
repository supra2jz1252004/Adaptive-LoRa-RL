"""Faculty demonstration using explicit synthetic truth, with no hardware API."""
from . import LABEL
from .fixtures import cases
from .ledger import account
from Application.Shadow.guards import offline_guard


def render_demo():
    lines=[LABEL,'',
        'REAL CAPTURES: 15 received in each separate capture; TX attempts UNKNOWN; VERIFIED PDR: UNKNOWN.',
        'Fifteen received could mean 15/15 or 15/20. The latter is 75%, but neither denominator exists in our live evidence.',
        'The examples below validate accounting arithmetic only; they are not measurements or policy results.','']
    selected={'all_received','nine_received','zero_received','missing_rx_record','reserved_only','unknown_after_tx_reset','capture_end_gap','tx_reboot_bounded_segments'}
    for case in cases():
        if case['case_id'] not in selected:continue
        r=account(case['bundle']);pdr='UNKNOWN' if r['accounting_pdr'] is None else f"{r['matched_received']}/{r['verified_eligible_attempts']} = {r['accounting_pdr']:.0%}"
        lines += [case['case_id']+': '+pdr,'  '+case['description']]
        if r['missing_reasons']:lines.append('  Gate: '+'; '.join(r['missing_reasons']))
        lines.append('  VERIFIED PHYSICAL PDR: UNKNOWN (synthetic fixture)')
        if case['case_id']=='nine_received':
            lines += ['  TX identity (node/boot/attempt) | Eligible | RX matched | Classification']
            for row in r['classifications']:
                lines.append('  '+' / '.join(row['key'])+f" | {row['eligible_candidate']} | {row['rx_matched']} | {row['classification']}")
        lines.append('')
    lines += ['A valid 9/10 window is an observed 90% fraction, not proof of long-run 90% reliability.',
        'Next: review the proposed durable instrumentation and qualification plan. No radio action is implemented.']
    return '\n'.join(lines)+'\n'


def main():
    with offline_guard():print(render_demo())
    return 0


if __name__=='__main__':raise SystemExit(main())
