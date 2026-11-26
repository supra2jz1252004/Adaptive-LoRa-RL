"""Replay receive evidence with Phase 1 rules; keep damaged intervals censored."""
from dataclasses import asdict
from Application.Communication.parser import PacketParser
from Application.Configuration_Control.catalog import RadioConfig, by_id
from Application.Data_Collection.accounting import RunTracker
from Application.Utilities.models import DataPacket, BootEvent, ConfigEvent
from Application.Utilities.settings import Settings
from Application.Utilities.errors import PacketParseError, AccountingError
from .core import strict_json, finalize_run, digest
from .recovery import inspect, recover
from .schemas import PipelineError

def ingest_session(ctx,directory):
    session_file=directory+'/session.json'
    try:
        meta=strict_json(ctx.sources.read(session_file).decode('utf-8'))
        sid=meta['session_id']; domain=meta['evidence']; settings=Settings(**meta['settings'])
        if meta['schema_version']!=1 or not isinstance(sid,str) or domain not in {'SIMULATED','LIVE_EXPLORATORY'}: raise ValueError('Unsupported session')
    except (KeyError,ValueError,TypeError) as exc: raise PipelineError('Invalid session metadata: '+session_file) from exc
    # Include all producer run summaries in source inventory, even though they are not independent attempt evidence.
    for p in sorted((ctx.sources.root/directory).glob('run_*.json')): ctx.sources.read(p.relative_to(ctx.sources.root).as_posix())
    inspection=inspect(ctx,directory,sid,domain)
    if inspection['issues']: ctx.recoveries.append(recover(ctx,inspection))
    sref=ctx.sources.ref(session_file,session=sid)
    ctx.record('session',sref,domain,session_kind='PHASE1_JOURNAL',started_utc=meta.get('started_utc'),
               completion_status=inspection['completion_status'],recovery_required=bool(inspection['issues']),issues=inspection['issues'])
    ctx.boundary(sref,domain,None,None,'SESSION_START')
    tracker=RunTracker(sid,settings,domain); parser=PacketParser(settings.max_line_bytes)
    run=None; segment=None; counter=0; startref=None; anchorref=None; previousref=None; labels={}; flags=[]; seen_runs=set()
    source_epoch=None; last_source_epoch=None; pending_epoch_change=False
    damage_lines={i['line']:i for i in inspection['issues'] if i['line'] is not None}
    byline={r['line']:r for r in inspection['records']}

    def boundary(ref,reason,at,*,confirmed=False,node='tx',reset=True,unknown=True):
        nonlocal counter,segment,previousref,anchorref,pending_epoch_change
        before=segment
        if run: counter+=1;segment=run+'_segment_'+str(counter)
        ctx.boundary(ref,domain,before,segment,reason,unknown=unknown,confirmed=confirmed)
        if reset: tracker.boundary(reason,max(at,tracker.last_time),node=node,confirmed=confirmed)
        previousref=anchorref=None;flags.append(reason)
        pending_epoch_change=True

    def close(ref,reason):
        nonlocal run,segment,startref,flags
        if not run: return
        ctx.boundary(ref,domain,segment,None,reason,unknown=reason!='RUN_END_EXPLICIT_ATTEMPT_BOUNDARY')
        finalize_run(ctx,startref,domain,flags+['INCOMPLETE_PHYSICAL_DENOMINATOR'],
                     status='CENSORED' if inspection['issues'] or reason!='RUN_END_EXPLICIT_ATTEMPT_BOUNDARY' else 'ACCEPT_EXPLORATORY',
                     day=(meta.get('started_utc') or '')[:10] or None,route=labels.get('route'))
        if tracker.run: tracker.stop(max(tracker.last_time,0))
        run=segment=startref=None;flags=[]

    for line in sorted(set(byline)|set(damage_lines)):
        if line in damage_lines:
            ref=ctx.sources.ref(inspection['source_file'],'jsonl:'+str(line),sid,run)
            boundary(ref,damage_lines[line]['reason'],max(tracker.last_time,0))
            ctx.evidence(ref,domain,segment or 'outside_run','REJECTED_INPUT',reason=damage_lines[line]['reason'])
            continue
        event=byline[line]['event']; kind=event['kind']; at=event['observed_monotonic']; payload=event['payload']
        ref=ctx.sources.ref(inspection['source_file'],'jsonl:'+str(line),sid,event['run_id'])
        ctx.record('transport_event',ref,domain,event_kind=kind,observed_monotonic=at,epoch_id=event['epoch_id'],payload=payload)
        source_epoch=event['epoch_id']
        if last_source_epoch is not None and source_epoch!=last_source_epoch:
            if not pending_epoch_change: boundary({**ref,'run_id':run},'SOURCE_EPOCH_CHANGED_WITHOUT_REPLAYABLE_CAUSE',max(at,tracker.last_time))
            pending_epoch_change=False
        last_source_epoch=source_epoch
        # Producer derived records corroborate original raw observations; never count twice.
        if kind in {'parsed_event','packet_accounting','parse_rejected','observation_boundary','boot_observed'}: continue
        if at<tracker.last_time:
            ref['run_id']=run;boundary(ref,'NONMONOTONIC_JOURNAL_TIME',tracker.last_time)
            ctx.evidence(ref,domain,segment or 'outside_run','REJECTED_INPUT',reason='Event clock moved backwards');continue
        tracker._time(at)
        if kind=='run_started':
            if run: close(startref,'INTERRUPTED_RUN_WITHOUT_STOP')
            run=event['run_id']
            if not run or run in seen_runs or payload.get('run_id')!=run: raise PipelineError('Invalid/repeated source run identity')
            seen_runs.add(run);counter=1;segment=run+'_segment_1';startref=ref;labels=payload;flags=[]
            explicit=payload.get('requested_config')
            try:
                if explicit: config=RadioConfig(**explicit)
                elif 'LEADING_NOMINAL_INTERVAL_ASSUMPTION' in payload.get('flags',[]) and tracker.anchor:
                    config=tracker.anchor.config;flags.append('REQUESTED_CONFIG_INFERRED_FROM_PHASE1_START_FLAG')
                else:
                    config=by_id(1);tracker.anchor=None  # Internal placeholder only; no configuration claim in output.
                if not tracker.connected: tracker.connected=True;tracker.anchor=None;flags.append('RUN_STARTED_WITHOUT_RECONNECT_EVIDENCE')
                tracker.start(at,config,floor=payload.get('floor',''),place=payload.get('place',''));tracker.run.run_id=run
                if not explicit and 'REQUESTED_CONFIG_INFERRED_FROM_PHASE1_START_FLAG' not in flags:tracker.run_config=None
            except (ValueError,TypeError,AccountingError) as exc: raise PipelineError('Invalid run start') from exc
            ctx.boundary(ref,domain,None,segment,'RUN_START')
            if tracker.expected_first is None: ctx.evidence(ref,domain,segment,'UNKNOWN_CENSORED',reason='LEADING_NO_ADMITTED_ANCHOR')
            previousref=anchorref
            continue
        if event['run_id']!=run:
            boundary({**ref,'run_id':run},'EVENT_RUN_ID_MISMATCH',at)
            ctx.evidence(ref,domain,segment or 'outside_run','REJECTED_INPUT',reason='Event does not match active run');continue
        if kind=='run_stopped':
            explicit=payload.get('attempt_boundary'); final='RUN_END_UNKNOWN_CENSORED_TAIL'
            if explicit is not None:
                valid=(domain=='SIMULATED' and isinstance(explicit,dict) and explicit.get('evidence')=='MOCK_GROUND_TRUTH'
                       and explicit.get('epoch_id')==source_epoch and tracker.connected and tracker.run_config is not None
                       and explicit.get('config_id')==tracker.run_config.config_id and type(explicit.get('last_attempted_id')) is int
                       and tracker.previous is not None and tracker.counts.get('received',0)>0
                       and 0<=explicit['last_attempted_id']-tracker.previous<=min(settings.max_inferred_gap,ctx.policy['max_inferred_gap'])
                       and explicit['last_attempted_id']<=2**32-1)
                if valid:
                    for pid in range(tracker.previous+1,explicit['last_attempted_id']+1):
                        ctx.evidence(ref,domain,segment,'EXPLICIT_ATTEMPT_MISSED',config=tracker.run_config,packet=pid,
                                     refs=[sref,startref]+([previousref] if previousref else []),reason='Persisted simulator attempt boundary matches source epoch/configuration.',floor=labels.get('floor',''),place=labels.get('place',''))
                    final='RUN_END_EXPLICIT_ATTEMPT_BOUNDARY'
                else: flags.append('REJECTED_ATTEMPT_BOUNDARY')
            elif payload.get('counts',{}).get('trailing_lost',0):
                ctx.discrepancies.append(dict(source=ref,reason='Phase 1 trailing summary lacks persisted explicit attempt boundary.',
                                              summary_trailing_lost=payload['counts']['trailing_lost'],admitted_trailing_lost=0))
            close(ref,final);continue
        if kind in {'transport_disconnected','transport_connected','transport_reconnected'}:
            tracker.connected=kind!='transport_disconnected';boundary(ref,kind.upper(),at);continue
        if kind=='transport_boot':
            confirmed=domain=='SIMULATED' and payload.get('node') in {'tx','rx'}
            boundary(ref,'SIMULATED_REBOOT' if confirmed else 'UNVERIFIED_BOOT_NOTICE',at,confirmed=confirmed,node=payload.get('node','tx'));continue
        if kind in {'transport_framing_error','control_pause'}:
            boundary(ref,kind.upper(),at);continue
        if kind in {'transport_timeout','transport_eof','transport_mock_loss'}:
            # An isolated loss marker has no complete range proof; retained in transport table only.
            continue
        if kind!='transport_line':
            boundary(ref,'UNRECOGNIZED_EVENT_KIND',at);continue
        try:
            raw=bytes.fromhex(payload['raw']['hex']); parsed=parser.parse(raw)
        except (KeyError,TypeError,ValueError,PacketParseError) as exc:
            boundary(ref,'MALFORMED_INPUT_INFERENCE_GAP',at)
            ctx.evidence(ref,domain,segment or 'outside_run','REJECTED_INPUT',reason=str(exc));continue
        if isinstance(parsed,BootEvent): boundary(ref,parsed.evidence,at,node=parsed.node);continue
        if isinstance(parsed,ConfigEvent):
            if parsed.index_matches_tuple is False: flags.append('CONFIG_INDEX_TUPLE_MISMATCH')
            if parsed.name in {'CONFIG_QUEUED','CONFIG_SENT','CONFIG_SYNCED','CONFIG_APPLIED_UNCONFIRMED','CONFIG_WARNING'}:
                boundary(ref,parsed.name+'_CONTROL_TIMING_UNKNOWN',at)
            elif parsed.name=='CONFIG_STATUS' and tracker.anchor and parsed.config!=tracker.anchor.config:
                boundary(ref,'STATUS_CONFIGURATION_CHANGED',at)
            continue
        if not isinstance(parsed,DataPacket):continue
        ref={**ref,'packet_id':parsed.packet_id}
        if not tracker.connected:
            boundary(ref,'DATA_DURING_DISCONNECT',at)
            ctx.evidence(ref,domain,segment or 'outside_run','REJECTED_INPUT',packet=parsed.packet_id,reason='Receiver observation while marked disconnected');continue
        if run and tracker.run_config is not None and parsed.config!=tracker.run_config:
            boundary(ref,'DATA_CONFIGURATION_CHANGED',at)
        if run and tracker.previous is not None and parsed.packet_id-tracker.previous-1>min(settings.max_inferred_gap,ctx.policy['max_inferred_gap']):
            boundary(ref,'HUGE_SEQUENCE_GAP',at)
        old_epoch=tracker.epoch.epoch_id; first=bool(run and tracker.counts['received']==0)
        leading=first and tracker.expected_first is not None
        outcome=tracker.accept(parsed,at)
        if old_epoch!=tracker.epoch.epoch_id: boundary(ref,tracker.epoch.source,at,reset=False)
        if not run:
            anchorref=ref;continue
        disposition=outcome['disposition']
        if disposition!='ACCEPTED':
            ctx.evidence(ref,domain,segment,'DUPLICATE' if disposition=='DUPLICATE' else 'PRESTART_EXCLUDED',
                         config=parsed.config,packet=parsed.packet_id,reason=disposition);continue
        gap=outcome['inferred_gap']
        refs=[sref,startref]+([previousref] if previousref else [])
        for pid in range(parsed.packet_id-gap,parsed.packet_id):
            ctx.evidence(ref,domain,segment,'TIMING_INFERRED' if leading else 'SEQUENCE_GAP_INFERRED',config=parsed.config,packet=pid,
                         refs=refs,reason='Fresh matching SF7/BW125 nominal cadence anchor.' if leading else 'Bounded sequence gap in one uninterrupted epoch/configuration.',
                         floor=labels.get('floor',''),place=labels.get('place',''))
        ctx.evidence(ref,domain,segment,'DIRECT_RECEIVED',config=parsed.config,packet=parsed.packet_id,refs=[sref,startref],reason='Strictly parsed original DATA bytes.',
                     timestamp=event['observed_utc'],floor=labels.get('floor',''),place=labels.get('place',''),gps_fix=int(parsed.gps_fix),
                     latitude=parsed.latitude,longitude=parsed.longitude,satellites=parsed.satellites,rssi_dbm=parsed.rssi_dbm,snr_db=parsed.snr_db,
                     gps_quality='GPS_REVIEW_REQUIRED' if parsed.gps_fix and parsed.satellites==0 else 'UNVERIFIED_FIX' if parsed.gps_fix else 'NO_FIX')
        previousref=anchorref=ref
    if run: close(startref,'MISSING_RUN_STOP_UNKNOWN_CENSORED_TAIL')
    ctx.boundary(sref,domain,None,None,'SESSION_END_'+inspection['completion_status'])
    return inspection
