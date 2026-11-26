"""Phase 0 read-only source audit. Regenerates only derived audit outputs."""
from pathlib import Path
import csv, json, hashlib, statistics, collections, datetime, math

ROOT=Path(__file__).resolve().parents[2]
VERSION='phase0-audit-1'
SOURCE=ROOT/'Data/Raw/indoor_dataset.csv'
EXPECTED='timestamp run_id floor place packet_id sf bandwidth_khz coding_rate tx_power_dbm received gps_fix latitude longitude satellites rssi_dbm snr_db'.split()

def write_csv(path,rows,fields=None):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=fields or list(rows[0]));w.writeheader();w.writerows(rows)

def main():
    before=hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    with SOURCE.open(newline='',encoding='utf-8-sig') as f:
        reader=csv.DictReader(f); assert reader.fieldnames==EXPECTED,reader.fieldnames
        raw=list(reader)
    by_run=collections.defaultdict(list);bad=[];issues=collections.Counter()
    for line,r in enumerate(raw,2):
        r=dict(r);r['_source_line']=line;r['_issues']=[]
        if None in r or any(r.get(k) is None for k in EXPECTED): r['_issues'].append('malformed_columns')
        try:
            for k in ['packet_id','sf','bandwidth_khz','tx_power_dbm','received']: r['_'+k]=int(r[k])
            if r['_received'] not in [0,1] or r['_packet_id']<0: raise ValueError('invalid flag/id')
            if r['_sf'] not in range(7,13) or r['_bandwidth_khz'] not in [125,250] or r['coding_rate'] not in ['CR4_5','CR4_7'] or r['_tx_power_dbm'] not in [10,14,17]: r['_issues'].append('invalid_config')
            if r['_received']==1:
                for k in ['rssi_dbm','snr_db']:
                    try:
                        v=float(r[k]);assert math.isfinite(v);r['_'+k]=v
                    except (ValueError,AssertionError):r['_issues'].append('missing_or_invalid_'+k)
                if '_rssi_dbm' in r and not -200<=r['_rssi_dbm']<=20:r['_issues'].append('implausible_rssi')
                if '_snr_db' in r and not -40<=r['_snr_db']<=30:r['_issues'].append('implausible_snr')
                try:r['_time']=datetime.datetime.fromisoformat(r['timestamp'])
                except ValueError:r['_issues'].append('missing_or_invalid_timestamp')
                if r['gps_fix'] not in ['0','1']:r['_issues'].append('invalid_gps_flag')
                if r['gps_fix']=='1':
                    try:assert -90<=float(r['latitude'])<=90 and -180<=float(r['longitude'])<=180
                    except (ValueError,AssertionError):r['_issues'].append('invalid_gps_position')
                elif r['latitude'] not in ['','NA'] or r['longitude'] not in ['','NA']:r['_issues'].append('position_without_fix')
                try:assert 0<=int(r['satellites'])<=100
                except (ValueError,AssertionError):r['_issues'].append('invalid_satellites')
            else:
                if any(r[k] for k in ['rssi_dbm','snr_db']):r['_issues'].append('signal_values_on_loss')
                if any(r[k] for k in ['gps_fix','latitude','longitude','satellites']):r['_issues'].append('gps_values_on_loss')
        except (ValueError,TypeError):r['_issues'].append('invalid_required_number')
        for issue in r['_issues']:bad.append({'source_line':line,'run_id':r['run_id'],'issue':issue})
        issues.update(r['_issues']);by_run[r['run_id']].append(r)
    quality=[];windows=[];cadences=[]
    for run,rs in by_run.items():
        flags=set(x for r in rs for x in r['_issues'])
        ids=[r['_packet_id'] for r in rs if '_packet_id' in r]
        configs=set(tuple(r[k] for k in ['sf','bandwidth_khz','coding_rate','tx_power_dbm']) for r in rs)
        duplicates=len(ids)-len(set(ids)); resets=sum(b<a for a,b in zip(ids,ids[1:])); unfilled=sum(max(0,b-a-1) for a,b in zip(ids,ids[1:]))
        if duplicates:flags.add('duplicate_run_packet_id')
        if resets:flags.add('packet_id_decrease')
        if unfilled:flags.add('unrepresented_sequence_gap')
        if len(configs)>1:flags.add('mixed_configurations')
        if len(set(r['floor'] for r in rs))>1:flags.add('floor_changes_within_run')
        if len(set(r['place'] for r in rs))>1:flags.add('place_changes_within_run')
        if any(r.get('gps_fix')=='1' and r.get('satellites')=='0' for r in rs):flags.add('gps_fix_with_zero_satellites_review')
        times=[r['_time'] for r in rs if '_time' in r]
        if any(b<a for a,b in zip(times,times[1:])):flags.add('time_order_anomaly')
        if len(rs)<10:flags.add('very_small_pilot')
        elif len(rs)<20:flags.add('short_run')
        leading=0
        for r in rs:
            if r.get('_received')==0:leading+=1
            else:break
        rec=[r for r in rs if r.get('_received')==1]
        for a,b in zip(rec,rec[1:]):
            if '_time' in a and '_time' in b and b['_packet_id']>a['_packet_id']:
                dt=(b['_time']-a['_time']).total_seconds()/(b['_packet_id']-a['_packet_id'])
                cadences.append(dt)
        hard=flags-{'short_run','floor_changes_within_run','place_changes_within_run','gps_fix_with_zero_satellites_review'}
        status='QUARANTINE' if hard else 'REVIEW'
        note='Historical logger version/start-stop events unknown; PDR denominator is recorded attempts, not verified TX attempts. '
        note+=('Initial lost rows present; timing inference plausible, provenance not recorded.' if leading else 'Starts on reception; cannot establish whether leading losses were absent or unlogged.')
        quality.append(dict(run_id=run,quality_status=status,issues=';'.join(sorted(flags)) or 'leading_loss_provenance_unknown;trailing_censoring_possible',usable_for_training='false' if hard else 'conditional_exploratory_only',usable_for_evaluation='false',notes=note,attempt_rows=len(rs),received=len(rec),lost=len(rs)-len(rec),recorded_pdr=len(rec)/len(rs),first_packet_id=ids[0] if ids else '',last_packet_id=ids[-1] if ids else '',leading_loss_rows=leading,duplicate_ids=duplicates,packet_id_decreases=resets,unrepresented_gap_count=unfilled,floors=';'.join(sorted(set(r['floor'] for r in rs))),places=';'.join(sorted(set(r['place'] for r in rs))),configurations=';'.join('/'.join(c) for c in sorted(configs)),first_received_time=min(times).isoformat() if times else '',last_received_time=max(times).isoformat() if times else '',source_first_line=rs[0]['_source_line'],source_last_line=rs[-1]['_source_line'],source_file=SOURCE.name,source_sha256=before,preprocessing_version=VERSION))
        if not hard:
            for size in [5,10,20]:
                for i in range(0,len(rs)-size+1,size):
                    block=rs[i:i+size]; received=sum(r['_received'] for r in block)
                    windows.append(dict(run_id=run,window_size=size,window_index=i//size,source_first_line=block[0]['_source_line'],source_last_line=block[-1]['_source_line'],first_packet_id=block[0]['_packet_id'],last_packet_id=block[-1]['_packet_id'],attempts=size,received=received,lost=size-received,pdr=received/size,no_reception=int(received==0),evidence='RECORDED_ATTEMPTS_WITH_INFERRED_LOSSES',preprocessing_version=VERSION))
    write_csv(ROOT/'Data/Derived/run_quality.csv',quality)
    write_csv(ROOT/'Data/Derived/row_issues.csv',bad,['source_line','run_id','issue'])
    write_csv(ROOT/'Data/Derived/window_audit.csv',windows)
    qids={r['run_id'] for r in quality if r['quality_status']=='QUARANTINE'}
    qr=[{**{k:r[k] for k in EXPECTED},'source_line':r['_source_line'],'source_file':SOURCE.name,'source_sha256':before,'preprocessing_version':VERSION} for rs in by_run.values() for r in rs if r['run_id'] in qids]
    write_csv(ROOT/'Data/Quarantine/quarantine_review_rows.csv',qr,EXPECTED+['source_line','source_file','source_sha256','preprocessing_version'])
    groups=[]
    for key in sorted(set(tuple(r[k] for k in ['sf','bandwidth_khz','coding_rate','tx_power_dbm']) for r in raw)):
        selected=[r for r in raw if tuple(r[k] for k in ['sf','bandwidth_khz','coding_rate','tx_power_dbm'])==key]
        good=[r for r in selected if r['run_id'] not in qids]
        groups.append(dict(zip(['sf','bandwidth_khz','coding_rate','tx_power_dbm'],key),attempts=len(selected),received=sum(int(r['received']) for r in selected),lost=sum(r['received']=='0' for r in selected),runs=len(set(r['run_id'] for r in selected)),pdr=sum(int(r['received']) for r in selected)/len(selected),review_attempts=len(good),review_received=sum(int(r['received']) for r in good)))
    write_csv(ROOT/'Data/Derived/configuration_summary.csv',groups)
    summary=dict(version=VERSION,source_sha256=before,rows=len(raw),runs=len(by_run),received=sum(r['received']=='1' for r in raw),lost=sum(r['received']=='0' for r in raw),floors=sorted(set(r['floor'] for r in raw),key=float),places=sorted(set(r['place'] for r in raw)),configurations=groups,row_issues=dict(issues),quarantine_runs=sorted(qids),quarantine_rows=len(qr),quarantine_received=sum(r['received']=='1' for r in qr),runs_with_initial_loss_rows=[r['run_id'] for r in quality if r['leading_loss_rows']],initial_loss_rows=sum(r['leading_loss_rows'] for r in quality),gps_fix_received=collections.Counter(r['gps_fix'] for r in raw if r['received']=='1'),satellites_received=collections.Counter(r['satellites'] for r in raw if r['received']=='1'),rssi_range=[min(float(r['rssi_dbm']) for r in raw if r['received']=='1'),max(float(r['rssi_dbm']) for r in raw if r['received']=='1')],snr_range=[min(float(r['snr_db']) for r in raw if r['received']=='1'),max(float(r['snr_db']) for r in raw if r['received']=='1')],time_range=[min(r['timestamp'] for r in raw if r['timestamp']),max(r['timestamp'] for r in raw if r['timestamp'])],gap_normalized_interval_median=statistics.median(cadences),gap_normalized_interval_min=min(cadences),gap_normalized_interval_max=max(cadences),window_benchmark=[dict(size=n,full_windows=sum(w['window_size']==n for w in windows),zero_reception=sum(w['window_size']==n and w['received']==0 for w in windows),target_met=sum(w['window_size']==n and w['pdr']>=.9 for w in windows),excluded_tail_rows=sum(r['attempt_rows']%n for r in quality if r['quality_status']!='QUARANTINE')) for n in [5,10,20]])
    assert hashlib.sha256(SOURCE.read_bytes()).hexdigest()==before
    (ROOT/'Data/Derived/dataset_summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    print(json.dumps(summary,indent=2))

if __name__=='__main__':main()
