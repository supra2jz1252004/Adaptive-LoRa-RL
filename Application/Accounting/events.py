"""Strict proposed JSON records. Only synthetic accounting evidence is admitted.

CRC32 is accidental-corruption detection, not authentication/durability/RF proof.
The small validator implements exactly the JSON Schema keywords generated here.
"""
from copy import deepcopy
import hashlib,json,math,re,zlib
from . import DOMAIN
from Application.Environment.actions import action

PROTOCOL='lora-accounting-proposed-1'
UINT64=2**64-1
STATUSES={'SCHEDULED':['INTENT'],'ATTEMPT_RESERVED':['RESERVED'], 'TX_REQUESTED':['MODE_TX_WRITE_ACK'],
    'TX_STARTED':['MODE_TX_READBACK'],'TX_COMPLETED':['TX_DONE_IRQ'],
    'TX_FAILED':['BEFORE_START','AFTER_START'],'UNKNOWN_AFTER_RESET':['OUTCOME_UNCERTAIN']}
FLAGS=['identity_verified','durability_verified','tx_journal_complete','rx_journal_complete',
       'receiver_listening_verified','capture_start_defined','capture_end_defined','no_serial_gap',
       'config_verified','clock_mapping_verified','firmware_qualified']
HASH={'type':'string','pattern':'^[0-9a-f]{64}$'}
U64={'type':'string','pattern':'^(0|[1-9][0-9]{0,19})$','x-uint64':True}
ID={'type':'string','pattern':'^[A-Za-z0-9:_-]{1,80}$'}
BOOT={'type':'string','pattern':'^[0-9a-f]{32}$'}
BOOL={'type':'boolean'}

def integer(low,high):return {'type':'integer','minimum':low,'maximum':high}
def obj(properties):return {'type':'object','properties':properties,'required':list(properties),'additionalProperties':False}
def array(item,maximum=20000):return {'type':'array','items':item,'maxItems':maximum}
def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode()
def digest(value):return hashlib.sha256(canonical(value)).hexdigest()

CATALOG_SHA256=digest([action(i) for i in range(1,73)])

CONFIG=obj(dict(config_id=integer(1,72),revision=integer(0,2**32-1),sf=integer(7,12),
    bandwidth_khz={'enum':[125,250]},coding_rate_denominator={'enum':[5,7]},tx_power_dbm={'enum':[10,14,17]}))
COMMON=dict(protocol={'const':PROTOCOL},evidence_domain={'const':DOMAIN},firmware_id=HASH,
    catalog_sha256=HASH,checksum={'type':'string','pattern':'^[0-9a-f]{8}$'})
TX_SCHEMA=obj(dict(**COMMON,node_id=ID,boot_id=BOOT,event_sequence=U64,event_type={'enum':list(STATUSES)},
    attempt_id=U64,packet_id=integer(0,2**32-1),configuration=CONFIG,payload_length=integer(1,255),payload_sha256=HASH,
    device_time_us=U64,status={'enum':sum(STATUSES.values(),[])}))
RX_SCHEMA=obj(dict(**COMMON,rx_node=ID,rx_boot=BOOT,rx_event_id=U64,tx_node=ID,tx_boot=BOOT,
    attempt_id=U64,packet_id=integer(0,2**32-1),payload_length=integer(1,255),payload_sha256=HASH,
    payload_reported_configuration=CONFIG,receiver_configuration=CONFIG,receiver_phy_verified=BOOL,
    rssi_dbm=integer(-164,91),snr_db={'type':'number','minimum':-32,'maximum':31.75,'multipleOf':.25},
    device_time_us=U64,payload_valid=BOOL,parser_valid=BOOL))
SEGMENT_SCHEMA=obj(dict(segment_id=ID,tx_node=ID,tx_boot=BOOT,rx_node=ID,rx_boot=BOOT,
    tx_firmware_id=HASH,rx_firmware_id=HASH,declared_attempt_ids={**array(U64,1000),'uniqueItems':True},
    tx_sequence_first=U64,tx_sequence_last=U64,rx_sequence_first=U64,rx_sequence_last=U64,
    receiver_start_us=U64,receiver_end_us=U64,tx_to_rx_offset_us=integer(-(2**63),2**63-1),
    clock_uncertainty_us=integer(0,10**9),evidence_refs={**array(HASH,30),'minItems':1},
    flags=obj({f:BOOL for f in FLAGS}),configuration=CONFIG))
COVERAGE_SCHEMA=obj(dict(protocol={'const':PROTOCOL},evidence_domain={'const':DOMAIN},campaign_id=ID,
    evidence_authority={'const':'SYNTHETIC_FIXTURE_ASSERTIONS_ONLY'},
    catalog_sha256=HASH,tx_ledger_sha256=HASH,rx_ledger_sha256=HASH,segments=array(SEGMENT_SCHEMA,100)))
BUNDLE_SCHEMA=obj(dict(protocol={'const':PROTOCOL},evidence_domain={'const':DOMAIN},
    tx_events=array(TX_SCHEMA),rx_events=array(RX_SCHEMA),coverage=COVERAGE_SCHEMA))


def validate(value,schema,path='$'):
    if 'const' in schema and (type(value)!=type(schema['const']) or value!=schema['const']):raise ValueError(path+': wrong constant')
    if 'enum' in schema and not any(type(value)==type(x) and value==x for x in schema['enum']):raise ValueError(path+': outside enum')
    kind=schema.get('type')
    types={'object':dict,'array':list,'string':str,'integer':int,'boolean':bool}
    if kind=='number':
        if type(value) not in (int,float) or not math.isfinite(value):raise ValueError(path+': finite number required')
    elif kind and type(value) is not types[kind]:raise ValueError(path+': '+kind+' required')
    if kind=='object':
        missing=set(schema.get('required',[]))-set(value)
        extra=set(value)-set(schema['properties'])
        if missing or extra:raise ValueError(path+': fields missing='+str(sorted(missing))+' extra='+str(sorted(extra)))
        for name,s in schema['properties'].items():validate(value[name],s,path+'.'+name)
    if kind=='array':
        if len(value)<schema.get('minItems',0) or len(value)>schema['maxItems']:raise ValueError(path+': array length invalid')
        if schema.get('uniqueItems') and len({canonical(x) for x in value})!=len(value):raise ValueError(path+': duplicates')
        for i,item in enumerate(value):validate(item,schema['items'],path+f'[{i}]')
    if kind=='string' and 'pattern' in schema and not re.fullmatch(schema['pattern'],value):raise ValueError(path+': invalid string')
    if schema.get('x-uint64') and int(value)>UINT64:raise ValueError(path+': uint64 overflow')
    if kind in ('integer','number'):
        if not schema.get('minimum',-math.inf)<=value<=schema.get('maximum',math.inf):raise ValueError(path+': out of range')
        if 'multipleOf' in schema and value/schema['multipleOf']!=int(value/schema['multipleOf']):raise ValueError(path+': wrong quantum')
    return value


def config(identifier=1,revision=1):
    a=action(identifier)
    return dict(config_id=identifier,revision=revision,**{k:a[k] for k in ('sf','bandwidth_khz','coding_rate_denominator','tx_power_dbm')})


def check_config(c):
    if c!=config(c['config_id'],c['revision']):raise ValueError('Configuration tuple disagrees with catalog')


def signed(record):
    r=deepcopy(record);r.pop('checksum',None)
    r['checksum']=f'{zlib.crc32(canonical(r)):08x}';return r


def checked(record,kind):
    validate(record,TX_SCHEMA if kind=='tx' else RX_SCHEMA)
    if signed(record)!=record:raise ValueError('Record checksum mismatch')
    if kind=='tx':
        check_config(record['configuration'])
        if record['status'] not in STATUSES[record['event_type']]:raise ValueError('Event/status contradiction')
        if int(record['event_sequence'])<1:raise ValueError('TX event sequence starts at one')
    else:
        if int(record['rx_event_id'])<1:raise ValueError('RX event sequence starts at one')
        check_config(record['payload_reported_configuration']);check_config(record['receiver_configuration'])
    return record


def schema_documents():
    return {name:{'$schema':'https://json-schema.org/draft/2020-12/schema',
        '$id':'urn:lora:phase8c:'+name,'title':'PROPOSED / SYNTHETIC ONLY — NOT DEPLOYED',**deepcopy(schema)}
        for name,schema in [('tx_attempt_schema.json',TX_SCHEMA),('rx_observation_schema.json',RX_SCHEMA),
        ('capture_coverage_schema.json',COVERAGE_SCHEMA),('accounting_bundle_schema.json',BUNDLE_SCHEMA)]}
