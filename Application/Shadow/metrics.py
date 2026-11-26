"""Received-only signal summaries; historical estimates never become verified PDR."""
from Application.Environment.state import summarize
from . import MOCK,LABELS

def summarize_window(rows,closure,mode,burst):
    stats=summarize(rows);n=len(rows);received=stats['received_count']
    if closure is not None:
        if closure['attempts']!=n or closure['received']!=received: raise ValueError('Accepted closure count mismatch')
        if 'attempt_ids' in closure and closure['attempt_ids']!=[r['record_id'] for r in rows]:
            raise ValueError('Accepted closure chronology mismatch')
    complete=bool(closure and closure['complete'] and n==10)
    return dict(source_mode=mode,evidence_label=LABELS[mode],window_id=closure['window_id'] if closure else 'partial_'+rows[0]['record_id'],
        source_session_id=rows[0]['source_session_id'],source_run_id=rows[0]['source_run_id'],segment_id=rows[0]['segment_id'],
        observed_configuration=rows[0]['observed_configuration'],attempt_ids=[r['record_id'] for r in rows],
        attempts=n,received=received,explicit_synthetic_losses=n-received if mode==MOCK else None,
        legacy_inferred_losses=n-received if mode!=MOCK else None,
        verified_pdr=stats['recent_pdr'] if mode==MOCK else None,
        legacy_recorded_attempt_estimate=stats['recent_pdr'] if mode!=MOCK else None,
        pdr_evidence='EXPLICIT_SYNTHETIC_ATTEMPTS' if mode==MOCK else 'UNVERIFIED_CENSORED_LEGACY_ESTIMATE',
        complete=complete,censored=mode!=MOCK,unknown_attempt_count=0 if mode==MOCK else None,
        current_loss_burst=burst if mode==MOCK else None,legacy_recorded_loss_burst=burst if mode!=MOCK else None,
        rssi=stats['rssi'],snr=stats['snr'],reliability_target=.9,
        target_met=(stats['recent_pdr']>=.9) if mode==MOCK and complete else None,
        reliability_confidence='NOT ESTABLISHED BY A SHORT WINDOW',radio_command_sent=False)
