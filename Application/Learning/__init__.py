"""Phase 6 offline tabular Q-learning; no radio transport or bandit."""
VERSION='0.6.0'
Q_SCHEMA=STATE_SCHEMA=PROTOCOL_VERSION='6.0'
PHASE5_BUILD='f0435d7a6d09ccdf32268391'
PHASE5_MANIFEST_SHA='370251995474a7b2ab4306b87d2456703d1771a4815bbda1ac72f108764173f4'
ACTION_IDS=(1,2,3,9,13,14,15,18,25,26,27,33,37,38,39,42,49,50,51,61,62,63,66,69)

def labels():
    return dict(provenance='SIMULATED',notice='NOT PHYSICAL MEASUREMENT',
                model_classification='SIMULATION-TRAINED',approval='NOT PRODUCTION APPROVED',
                learning_version=VERSION,q_schema=Q_SCHEMA,q_state_version=STATE_SCHEMA,
                q_protocol_version=PROTOCOL_VERSION,simulator_version='4.0',reward_version='4.0',
                environment_state_version='4.0',action_catalog_version='legacy72-v1',phase5_build_id=PHASE5_BUILD)
