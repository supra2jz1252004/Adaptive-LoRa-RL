"""Record this interpreter without connecting to any hardware."""
import argparse
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from Application.Utilities.models import environment_record, utc_now
from Application.Utilities.settings import load_settings

parser=argparse.ArgumentParser()
parser.add_argument('location',choices=['workspace','desktop'])
args=parser.parse_args()
record=environment_record(load_settings())
record.update(recorded_utc=utc_now(), project_root=str(ROOT), location=args.location)
path=ROOT/f'Results/Reports/phase1_environment_{args.location}.json'
path.write_text(json.dumps(record,indent=2)+'\n',encoding='utf-8')
print(f'Environment recorded: {path}')
