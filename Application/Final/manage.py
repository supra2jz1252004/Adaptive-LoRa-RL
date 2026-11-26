"""Read-only inspection, immutable checkpoint import and recorded export replay."""
import argparse,json
from pathlib import Path
from .store import ExperienceStore

class RecordedController:
    def __init__(self,path):
        self.path=Path(path).resolve();self.saved=json.loads(self.path.read_text())['state']
        if not isinstance(self.saved,dict) or 'domain' not in self.saved:raise ValueError('Final session export required')
    def snapshot(self):
        state=json.loads(json.dumps(self.saved))
        state['domain']='RECORDED_EXPORT / '+state['domain'];state['connected']=False
        state['phase']='RECORDED: '+state['phase'];state['safety'].update(mode='OBSERVE ONLY',armed_seconds=0,hardware_authorized=False,stop_reason='READ_ONLY_REPLAY')
        return state
    def export(self):return str(self.path)
    def poll(self):pass
    def stop(self):pass
    def close(self):pass
    def arm(self,*a,**k):raise PermissionError('Recorded replay cannot control hardware')
    def switch(self,*a,**k):raise PermissionError('Recorded replay cannot control hardware')

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('checkpoint');p.add_argument('--restore-new-store');args=p.parse_args()
    if args.restore_new_store:
        store=ExperienceStore.restore(args.checkpoint,args.restore_new_store)
        try:print(json.dumps({'restored_records':len(store.experiences()),'domain':store.domain,'new_store':str(store.path)}))
        finally:store.close()
    else:
        from .store import digest
        d=json.loads(Path(args.checkpoint).read_text())
        if digest(d['payload'])!=d['checkpoint_id']:raise ValueError('Checkpoint digest mismatch')
        print(json.dumps({'checkpoint':d['checkpoint_id'],'records':len(d['payload']['experiences']),'domain':d['payload']['domain']}))
if __name__=='__main__':main()
