"""Phase 6B: offline discounted contextual bandits, independent of frozen Q."""
from Application.Learning import ACTION_IDS, PHASE5_BUILD

VERSION = '0.6b.0'
SCHEMA = '6B.0'
Q_BUILD = 'b893b9679aa9eba3a6e79438'
Q_MODEL = '369939d72126e22db5615161'
Q_SELECTION = '362f6fa061a6043b66d2377a'
CONTEXT_COUNT = 12
CELL_COUNT = CONTEXT_COUNT * len(ACTION_IDS)

def labels():
    return dict(provenance='SIMULATED', notice='NOT PHYSICAL MEASUREMENT',
                model_classification='SIMULATION-TRAINED', approval='NOT PRODUCTION APPROVED',
                bandit_version=VERSION, bandit_schema=SCHEMA, context_version=SCHEMA,
                simulator_version='4.0', reward_version='4.0', action_catalog_version='legacy72-v1',
                phase5_build_id=PHASE5_BUILD, phase6_build_id=Q_BUILD, primary_q_model_id=Q_MODEL)
