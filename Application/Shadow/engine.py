"""Chronological offline engine. Source advances independently of recommendations."""
from copy import deepcopy
from . import MOCK,HISTORICAL,LABELS,VERSION,SCHEMA
from .events import validate
from .metrics import summarize_window
from .policy_adapters import Policies
from .integrity import ROOT

class Engine:
    def __init__(self,events,metadata,policies):
        self._tape=tuple(validate(e) for e in events)
        self.metadata=deepcopy(metadata);self.mode=metadata['source_mode'];self.policies=policies
        if self.mode not in LABELS or any(e['source_mode']!=self.mode or e['event_index']!=i+1 for i,e in enumerate(self._tape)):
            raise ValueError('Mixed source mode or nonchronological event indices')
        if len({e['record_id'] for e in self._tape})!=len(self._tape): raise ValueError('Duplicate source evidence identity')
        self.reset()

    def reset(self):
        self.policies.reset();self.cursor=0;self.ended=False;self.observed=None;self.boundary=None
        self.burst=0;self.buffer=[];self.windows=[];self.recommendations=[];self.events=[];self.last_rx=None;self.last_event=None
        self.counts=dict(attempts=0,received=0,explicit_synthetic_losses=0,legacy_inferred_losses=0,
            unknown_intervals=0,censored_represented_attempts=0,quarantined_attempts=0)
        self.current_recommendations=self.policies.recommend(None,self.mode,None)
        self.log('SESSION_START',dict(session=self.metadata.get('source_version'),observed_configuration=None))

    def log(self,kind,data):
        self.events.append(dict(log_index=len(self.events)+1,source_event_index=self.cursor,kind=kind,
            source_mode=self.mode,evidence_label=LABELS[self.mode],radio_command_sent=False,data=deepcopy(data)))

    def close_window(self,closure=None):
        if not self.buffer: return
        w=summarize_window(self.buffer,closure,self.mode,self.burst);self.buffer=[];self.windows.append(w)
        self.log('WINDOW_CLOSED',w)
        self.current_recommendations=self.policies.recommend(w,self.mode,self.observed)
        for r in self.current_recommendations:
            self.recommendations.append(deepcopy(r));self.log('RECOMMENDATION',r)

    def step(self):
        if self.ended: return False
        if self.cursor==len(self._tape): self.finish();return False
        e=deepcopy(self._tape[self.cursor]);self.cursor+=1
        boundary=(e['source_session_id'],e['source_run_id'],e['segment_id'],e['observed_configuration'])
        if boundary!=self.boundary or e['evidence_type']=='DISCONTINUITY':
            self.close_window();self.policies.reset();self.burst=0;self.boundary=boundary;self.observed=e['observed_configuration']
            self.current_recommendations=self.policies.recommend(None,self.mode,self.observed)
            self.log('OBSERVATION_BOUNDARY',dict(source_session_id=boundary[0],source_run_id=boundary[1],
                segment_id=boundary[2],observed_configuration=self.observed,reason=e['evidence_type']))
        self.last_event=e
        if e['is_attempt']:
            self.counts['attempts']+=1;self.counts['received']+=int(e['received'])
            self.counts['censored_represented_attempts']+=int(e['censored'])
            self.counts['quarantined_attempts']+=int(e['quarantined'])
            if e['received']:
                self.burst=0;self.last_rx=dict(packet_id=e['packet_id'],timestamp=e['timestamp'],logical_time_s=e['logical_time_s'],
                    source_run_id=e['source_run_id'],source_session_id=e['source_session_id'])
            else:
                self.burst+=1;self.counts['explicit_synthetic_losses' if self.mode==MOCK else 'legacy_inferred_losses']+=1
            self.log('PACKET',e)
            if e['window_admissible']: self.buffer.append(e)
            if e['closed_window'] is not None: self.close_window(e['closed_window'])
            elif self.mode==MOCK and len(self.buffer)==10:
                self.close_window(dict(window_id='mock_window_'+str(len(self.windows)+1),attempts=10,
                    received=sum(r['received'] for r in self.buffer),complete=True))
        else:
            if e['evidence_type']=='UNKNOWN_CENSORED': self.counts['unknown_intervals']+=1
            self.log(e['evidence_type'],e)
        if self.cursor==len(self._tape): self.finish()
        return True

    def finish(self):
        if not self.ended:
            self.close_window();self.ended=True;self.policies.verify_unchanged();self.log('END_OF_REPLAY',self.summary())

    def run(self):
        while self.step(): pass
        return self.summary()

    def summary(self):
        return dict(dashboard_version=VERSION,event_schema=SCHEMA,source_mode=self.mode,evidence_label=LABELS[self.mode],
            consumed_events=self.cursor,total_source_events=len(self._tape),ended=self.ended,**self.counts,
            unknown_attempt_count=0 if self.mode==MOCK else None,window_count=len(self.windows),
            complete_windows=sum(w['complete'] for w in self.windows),
            verified_pdr=(self.counts['received']/self.counts['attempts'] if self.counts['attempts'] else None) if self.mode==MOCK else None,
            policy_counterfactual_pdr=None,observed_configuration=self.observed,no_radio_control=True,
            source_influenced_by_recommendations=False,training=False,model_updates=False)

    def view(self):
        current=(summarize_window(self.buffer,None,self.mode,self.burst) if self.buffer else
                 self.windows[-1] if self.windows and self.last_event and all(self.windows[-1][k]==self.last_event[k]
                 for k in ['source_session_id','source_run_id','segment_id','observed_configuration']) else None)
        return deepcopy(dict(summary=self.summary(),window=current,open_window=bool(self.buffer),last_received=self.last_rx,
            last_event=self.last_event,observed_configuration=self.observed,current_loss_burst=self.burst if self.mode==MOCK else None,
            recommendations=self.current_recommendations,
            windows=self.windows[-50:],events=self.events[-80:],recent_attempts=[r['data'] for r in self.events if r['kind']=='PACKET'][-60:]))

def create(mode=MOCK,root=ROOT,policies=None):
    from . import mock_source,historical_source
    if mode not in LABELS: raise ValueError('Only two offline source modes are supported')
    events,meta=(mock_source if mode==MOCK else historical_source).load(root)
    return Engine(events,meta,policies or Policies(root))
