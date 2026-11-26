"""Transactional experience history; evidence domains remain isolated."""
from contextlib import contextmanager
from pathlib import Path
import hashlib,json,sqlite3
from . import VERSION,MODEL_VERSION,SYNTHETIC,PHYSICAL,LEGACY,LEGACY_SAMPLE,PORTABLE,PORTABLE_SAMPLE,DEMO8_LIVE,DEMO8_SAMPLE
from Application.Learning.q_persistence import atomic_versioned

def encoded(value):return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)
def digest(value):return hashlib.sha256(encoded(value).encode()).hexdigest()

class ExperienceStore:
    def __init__(self,path,domain):
        if domain not in (SYNTHETIC,PHYSICAL,LEGACY,LEGACY_SAMPLE,PORTABLE,PORTABLE_SAMPLE,DEMO8_LIVE,DEMO8_SAMPLE):raise ValueError('Explicit evidence domain required')
        self.path=Path(path);self.domain=domain;self.path.parent.mkdir(parents=True,exist_ok=True)
        try:
            self.db=sqlite3.connect(self.path,check_same_thread=False)
            self.db.execute('PRAGMA journal_mode=WAL');self.db.execute('PRAGMA synchronous=FULL')
            self.db.executescript('''CREATE TABLE IF NOT EXISTS metadata(key TEXT PRIMARY KEY,value TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS experiences(id TEXT PRIMARY KEY,sha TEXT NOT NULL,body TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS updates(sequence INTEGER PRIMARY KEY AUTOINCREMENT,experience_id TEXT UNIQUE NOT NULL,body TEXT NOT NULL,sha TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS checkpoints(id TEXT PRIMARY KEY,body TEXT NOT NULL,sha TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS audit(sequence INTEGER PRIMARY KEY AUTOINCREMENT,body TEXT NOT NULL,sha TEXT NOT NULL);''')
            for key,value in [('domain',domain),('model_version',MODEL_VERSION),('software',VERSION)]:
                row=self.db.execute('SELECT value FROM metadata WHERE key=?',(key,)).fetchone()
                if row and row[0]!=value:raise ValueError('Incompatible store '+key)
                self.db.execute('INSERT OR IGNORE INTO metadata VALUES (?,?)',(key,value))
            self.db.commit();self.verify()
        except (sqlite3.DatabaseError,ValueError):
            if hasattr(self,'db'):self.db.close()
            raise ValueError('Store corrupt or incompatible; preserve it and restore a verified checkpoint into a NEW path')
    def close(self):self.db.close()
    def verify(self):
        if self.db.execute('PRAGMA integrity_check').fetchone()[0]!='ok':raise ValueError('SQLite integrity failure')
        for table in ('experiences','updates','checkpoints','audit'):
            for raw,h in self.db.execute('SELECT body,sha FROM '+table):
                if hashlib.sha256(raw.encode()).hexdigest()!=h:raise ValueError('Record digest mismatch: '+table)
    def append(self,experience,update):
        if experience['domain']!=self.domain or update['model_version']!=MODEL_VERSION:raise ValueError('Cross-domain/model update')
        if update['experience_id']!=experience['experience_id']:raise ValueError('Unattributable update')
        raw=encoded(experience);h=digest(experience)
        with self.db:
            prior=self.db.execute('SELECT sha FROM experiences WHERE id=?',(experience['experience_id'],)).fetchone()
            if prior:
                if prior[0]!=h:raise ValueError('Conflicting duplicate experience')
                return False
            self.db.execute('INSERT INTO experiences VALUES (?,?,?)',(experience['experience_id'],h,raw))
            self.db.execute('INSERT INTO updates(experience_id,body,sha) VALUES (?,?,?)',(experience['experience_id'],encoded(update),digest(update)))
        return True
    def experiences(self):
        self.verify();return [json.loads(r[0]) for r in self.db.execute('SELECT body FROM experiences ORDER BY rowid')]
    def audit(self,event):
        with self.db:self.db.execute('INSERT INTO audit(body,sha) VALUES (?,?)',(encoded(event),digest(event)))
    def checkpoint(self,folder):
        self.verify();body=dict(version=MODEL_VERSION,domain=self.domain,experiences=self.experiences(),
            updates=[json.loads(r[0]) for r in self.db.execute('SELECT body FROM updates ORDER BY sequence')])
        identifier=digest(body);doc=dict(checkpoint_id=identifier,payload=body)
        path=Path(folder).resolve()/(identifier+'.json');atomic_versioned(path,(encoded(doc)+'\n').encode())
        with self.db:self.db.execute('INSERT OR IGNORE INTO checkpoints VALUES (?,?,?)',(identifier,encoded(body),digest(body)))
        return str(path)
    @classmethod
    def restore(cls,checkpoint,new_path):
        if Path(new_path).exists():raise ValueError('Restore requires a new path; never overwrite history')
        doc=json.loads(Path(checkpoint).read_text());p=doc['payload']
        if digest(p)!=doc['checkpoint_id'] or p['version']!=MODEL_VERSION or len(p['updates'])!=len(p['experiences']):raise ValueError('Invalid checkpoint')
        store=cls(new_path,p['domain'])
        try:
            for e,u in zip(p['experiences'],p['updates']):store.append(e,u)
            store.audit(dict(event='RESTORED_CHECKPOINT',checkpoint_id=doc['checkpoint_id']))
        except Exception:store.close();raise
        return store

