"""Explicit research roles and physical prerequisites; never deployment approval."""
from . import labels,CONTROLLERS
BLOCKERS=[('durable_tx_attempt_denominator','Exact scheduled/transmitted IDs and durable power-loss tails are not qualified.'),
 ('boot_session_identity','Production packets lack sufficient durable boot/session identity.'),
 ('unambiguous_loss_accounting','Receiver silence cannot distinguish every RF loss, reset, control pause or USB gap.'),
 ('autonomous_wrong_phy_recovery','Production recovery remains DATA-dependent and lacks qualified rollback.'),
 ('safe_rendezvous_control','Recurring rendezvous, leases, post-switch probes and watchdog behavior need qualification.'),
 ('production_ldro_correction','Limited Phase3 diagnostic correction is not a production-library/firmware deployment.'),
 ('firmware_phy_verification','All proposed production configurations and post-boot behavior require verification.'),
 ('electrical_current_measurement','10/14 dBm current is unknown; 17 dBm remains a datasheet TX estimate.'),
 ('calibrated_switching_overhead','Control, radio-switching and host delays/energy are unmeasured.'),
 ('matched_physical_configuration_experiments','Matched, repeated real configuration comparisons are absent.'),
 ('long_range_reliability_validation','Limited diagnostic TX/RX does not establish field reliability.'),
 ('independent_route_day_test','Independent future routes/days with valid denominators are needed.')]
def recommendation(primary):
    by={r['controller']:r for r in primary};fixed=by['FIXED_ID_27']
    economical=all(fixed['mean_airtime_ms']<by[c]['mean_airtime_ms'] and fixed['pdr']>=by[c]['pdr'] and fixed['target_fraction']>=by[c]['target_fraction'] for c in ['PRIMARY_Q','PRIMARY_DCTS'])
    highest=max(primary,key=lambda r:(r['target_fraction'],r['pdr']))['controller']
    roles=[dict(role='ECONOMICAL_FIXED_REFERENCE',controller='FIXED_ID_27' if economical else None,evidence_supported=economical),
        dict(role='HIGHEST_OBSERVED_RELIABILITY_HIGH_AIRTIME_REFERENCE',controller=highest,evidence_supported=True),
        dict(role='ADDITIONAL_ROBUST_FIXED_REFERENCE',controller='FIXED_ID_63',evidence_supported=True),
        dict(role='EXPLAINABLE_ADAPTIVE_REFERENCE',controller='RULE_HYSTERESIS_V1',evidence_supported=True),
        dict(role='Q_LEARNING_RESEARCH_COMPARATOR',controller='PRIMARY_Q',evidence_supported=True),
        dict(role='BANDIT_RESEARCH_COMPARATOR_WITH_SUPPORT_WARNING',controller='PRIMARY_DCTS',evidence_supported=True),
        dict(role='CHEAP_LOW_RELIABILITY_DIAGNOSTIC_COMPARATOR',controller='DCUCB',evidence_supported=True),
        dict(role='LEGACY_FIXED_REFERENCE',controller='FIXED_ID_1',evidence_supported=True)]
    return dict(**labels(),title='PHASE 7 PROVISIONAL RESEARCH RECOMMENDATION',roles=roles,
        conclusion='NO RELIABILITY-QUALIFIED WINNER',universal_algorithm_winner=None,physical_winner=None,
        selection_status='EXPLORATORY_RETROSPECTIVE_SHORTLIST_REQUIRES_INDEPENDENT_FUTURE_CONFIRMATION',
        future_shadow_candidates=['FIXED_ID_27','RULE_HYSTERESIS_V1','PRIMARY_Q','PRIMARY_DCTS'],
        future_shadow_sequence=['Show fixed#27 reference and recent observed metrics.','Show rule recommendation and explanation.',
          'Display frozen Q and DCTS alongside, with state/posterior support warnings.','Log proposed IDs only; no configuration commands or model updates.'],
        next_phase='Separately authorize a recommendation-only SHADOW adapter and mock-data demo; real receiver access requires a separate explicit hardware authorization.',
        tuning_performed=False)
def readiness():
    return dict(**labels(),controllers=[dict(controller=c,ready_for_offline_demo=True,
        ready_for_real_receiver_data=False,real_receiver_status='ADAPTER_NOT_IMPLEMENTED_OR_QUALIFIED',
        autonomous_switching_approved=False,reliability_qualified=False) for c in CONTROLLERS],
        physical_blockers=[dict(key=k,status='OPEN',reason=v) for k,v in BLOCKERS],
        phase3_evidence='LIMITED_REGISTER_AND_DIAGNOSTIC_TX_RX_ONLY',live_shadow_implemented=False,
        hardware_access=False,board_disconnect_state='USER_INSTRUCTED_KEEP_DISCONNECTED_NOT_PROBED',phase8_started=False)
