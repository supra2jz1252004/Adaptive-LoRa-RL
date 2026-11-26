"""Explicit synthetic truth for accounting tests; no physical measurements."""
from copy import deepcopy
import hashlib
from . import DOMAIN,LABEL
from .events import PROTOCOL,FLAGS,signed,digest,config,UINT64
from Application.Environment.actions import action

CATALOG=digest([action(i) for i in range(1,73)])
TX_FW='a'*64;RX_FW='b'*64


def seal(bundle, records=True):
    if records:
        for key in ('tx_events','rx_events'):bundle[key]=[signed(r) for r in bundle[key]]
    bundle['coverage']['tx_ledger_sha256']=digest(bundle['tx_events'])
    bundle['coverage']['rx_ledger_sha256']=digest(bundle['rx_events'])
    return bundle


def base(count=10,received=None,tx_boot='1'*32,rx_boot='2'*32,first_id=1,offset=0,sid='segment-1'):
    received=set(range(count) if received is None else received);tx=[];rx=[];ids=[]
    for i in range(count):
        aid=str(first_id+i);ids.append(aid);at=1000000+i*2000000
        payload=('synthetic:'+tx_boot+':'+aid).encode();payload_hash=hashlib.sha256(payload).hexdigest()
        common=dict(protocol=PROTOCOL,evidence_domain=DOMAIN,catalog_sha256=CATALOG,
            node_id='tx:test',boot_id=tx_boot,attempt_id=aid,packet_id=i+1,configuration=config(),
            payload_length=len(payload),payload_sha256=payload_hash,firmware_id=TX_FW)
        for stage,(etype,status,delta) in enumerate([('ATTEMPT_RESERVED','RESERVED',0),('TX_REQUESTED','MODE_TX_WRITE_ACK',100),
            ('TX_STARTED','MODE_TX_READBACK',200),('TX_COMPLETED','TX_DONE_IRQ',80200)]):
            tx.append(signed(dict(**common,event_sequence=str(i*4+stage+1),event_type=etype,status=status,device_time_us=str(at+delta))))
        if i in received:
            rx.append(signed(dict(protocol=PROTOCOL,evidence_domain=DOMAIN,catalog_sha256=CATALOG,firmware_id=RX_FW,
                rx_node='rx:test',rx_boot=rx_boot,rx_event_id=str(len(rx)+1),tx_node='tx:test',tx_boot=tx_boot,attempt_id=aid,
                packet_id=i+1,payload_length=len(payload),payload_sha256=payload_hash,payload_reported_configuration=config(),
                receiver_configuration=config(),receiver_phy_verified=True,rssi_dbm=-80-i,snr_db=5.0,
                device_time_us=str(at+80210+offset),payload_valid=True,parser_valid=True)))
    seg=dict(segment_id=sid,tx_node='tx:test',tx_boot=tx_boot,rx_node='rx:test',rx_boot=rx_boot,
        tx_firmware_id=TX_FW,rx_firmware_id=RX_FW,declared_attempt_ids=ids,tx_sequence_first='1',tx_sequence_last=str(len(tx)),
        rx_sequence_first='1',rx_sequence_last=str(len(rx)),receiver_start_us=str(max(0,offset)),
        receiver_end_us=str(1000000+count*2000000+offset),tx_to_rx_offset_us=offset,clock_uncertainty_us=100,
        evidence_refs=['c'*64],flags={f:True for f in FLAGS},configuration=config())
    return seal(dict(protocol=PROTOCOL,evidence_domain=DOMAIN,tx_events=tx,rx_events=rx,
        coverage=dict(protocol=PROTOCOL,evidence_domain=DOMAIN,campaign_id='synthetic-campaign',
            evidence_authority='SYNTHETIC_FIXTURE_ASSERTIONS_ONLY',catalog_sha256=CATALOG,
            tx_ledger_sha256='',rx_ledger_sha256='',segments=[seg])))


def cases():
    out=[]
    def add(name,bundle,expected,description):
        out.append(dict(case_id=name,label=LABEL,description=description,bundle=bundle,
            expected_accounting_pdr=expected,expected_gate_pass=expected is not None,verified_physical_pdr=None))
    add('all_received',base(),1.,'10 eligible local-start attempts, 10 matched receptions; synthetic only')
    add('nine_received',base(received=range(9)),.9,'10 eligible attempts, 9 RX records; complete RX journal has nine event IDs')
    add('zero_received',base(received=[]),0.,'Complete coverage and explicit empty RX journal; zero-reception window')
    b=base();b['rx_events'].pop(4);seal(b)
    add('missing_rx_record',b,None,'A missing RX event creates a journal sequence gap despite asserted coverage flags')
    b=base();b['rx_events'].append(deepcopy(b['rx_events'][0]));seal(b)
    add('duplicate_rx_record',b,1.,'Byte-identical duplicate serial/export record counts once')
    b=base(5);c=base(5,tx_boot='3'*32,rx_boot='4'*32,sid='segment-2')
    b['tx_events']+=c['tx_events'];b['rx_events']+=c['rx_events'];b['coverage']['segments']+=c['coverage']['segments'];seal(b)
    add('tx_reboot_bounded_segments',b,1.,'Two explicitly closed boots; 5+5 attempts pool descriptively, never form one 10-attempt window')
    b=base();seg=b['coverage']['segments'][0];second=deepcopy(seg)
    seg.update(declared_attempt_ids=[str(i) for i in range(1,6)],tx_sequence_last='20',rx_sequence_last='5',receiver_end_us='10000000')
    second.update(segment_id='segment-2',rx_boot='4'*32,declared_attempt_ids=[str(i) for i in range(6,11)],tx_sequence_first='21',rx_sequence_last='5',receiver_start_us='0')
    for r in b['rx_events'][5:]:r['rx_boot']='4'*32;r['rx_event_id']=str(int(r['rx_event_id'])-5)
    b['coverage']['segments'].append(second);seal(b)
    add('rx_reboot_bounded_segments',b,1.,'Receiver boot change explicitly splits coverage and windows; no cross-boot window')
    b=deepcopy(out[5]['bundle'])
    add('duplicate_packet_ids_across_boots',b,1.,'Packet IDs 1..5 recur; node/boot/attempt identity keeps ten attempts distinct')
    b=base();b['tx_events'].pop(18);seal(b)
    add('missing_tx_started_event',b,None,'Required TX_STARTED event and journal sequence are missing')
    b=base();b['coverage']['segments'][0]['receiver_start_us']='10000000';seal(b)
    add('capture_start_gap',b,None,'Early attempts fall outside the defined receiver interval; no inferred leading loss')
    b=base();b['coverage']['segments'][0]['receiver_end_us']='10000000';seal(b)
    add('capture_end_gap',b,None,'Late attempts are right-censored; no inferred trailing loss')
    b=base();b['tx_events']=b['tx_events'][:37];b['rx_events']=b['rx_events'][:9]
    b['coverage']['segments'][0].update(tx_sequence_last='37',rx_sequence_last='9');seal(b)
    add('reserved_only',b,None,'Reservation 10 has no proof of local radio start; cannot enter denominator')
    b=base();b['tx_events'][-1].update(event_type='UNKNOWN_AFTER_RESET',status='OUTCOME_UNCERTAIN');seal(b)
    add('unknown_after_tx_reset',b,None,'Local start is recorded but reboot destroys terminal/coverage certainty')
    b=base();b['coverage']['segments'][0]['flags']['no_serial_gap']=False;seal(b)
    add('serial_interruption',b,None,'Capture continuity is not verified, even if received IDs look consecutive')
    b=base();b['rx_events'].reverse();b['tx_events'].reverse();seal(b)
    add('out_of_order_records',b,1.,'Import order is irrelevant; durable event IDs and monotonic clocks define chronology')
    b=base();b['rx_events'][4]['payload_reported_configuration']=config(2);seal(b)
    add('configuration_conflict',b,None,'Payload-reported configuration contradicts TX evidence')
    b=base();b['rx_events'][4]['rssi_dbm']=-500;seal(b,records=False)
    add('corrupted_rx_record',b,None,'Out-of-range signal and invalid checksum are isolated; numeric PDR refused')
    b=base();b['tx_events'][0]['protocol']='unqualified-protocol';seal(b)
    add('incompatible_protocol',b,None,'Unsupported source version cannot be promoted into qualified evidence')
    b=base(offset=60000000)
    add('clock_skew_mapped',b,1.,'Known synthetic 60-second TX/RX offset is corrected with explicit uncertainty')
    b=base(first_id=UINT64-4)
    for i,r in enumerate(b['tx_events']):r['attempt_id']=str((UINT64-4+i//4)%(2**64))
    for i,r in enumerate(b['rx_events']):r['attempt_id']=str((UINT64-4+i)%(2**64))
    b['coverage']['segments'][0]['declared_attempt_ids']=[str((UINT64-4+i)%(2**64)) for i in range(10)];seal(b)
    add('counter_rollover_same_boot',b,None,'Attempt counter wraps inside one boot; fail closed rather than reuse identity')
    b=base(offset=60000000);b['coverage']['segments'][0]['flags']['clock_mapping_verified']=False;seal(b)
    add('clock_skew_unverified',b,None,'Supplying a numeric offset alone does not establish clock mapping evidence')
    b=base(count=6)
    add('incomplete_six_attempt_window',b,1.,'Six fully bounded attempts support a descriptive 6/6 interval but no complete 10-attempt SHADOW window')
    b=base();b['rx_events'][0]['attempt_id']='999';seal(b)
    add('unmatched_rx',b,None,'Unknown TX identity is not converted to a fabricated transmitter attempt')
    b=base();b['tx_events'][-1].update(event_type='TX_FAILED',status='AFTER_START');b['rx_events'].pop()
    b['coverage']['segments'][0]['rx_sequence_last']='9';seal(b)
    add('failed_after_start',b,.9,'Local start-confirmed failure remains in denominator; not labelled RF channel loss')
    b=base(20,received=list(range(8))+[15,16,17,18,19])
    add('burst_across_windows',b,13/20,'Trailing misses carry across adjacent closed windows within one safe segment')
    b=base();b['tx_events'][-2:]=[];b['tx_events'][-1].update(event_type='TX_FAILED',status='BEFORE_START')
    b['tx_events'][-1]['device_time_us']=b['tx_events'][-2]['device_time_us'];b['rx_events'].pop()
    b['coverage']['segments'][0].update(tx_sequence_last='38',rx_sequence_last='9');seal(b)
    add('proven_prestart_abort',b,1.,'Durable reservation then explicit prestart abort: nine eligible attempts, not ten')
    return out
