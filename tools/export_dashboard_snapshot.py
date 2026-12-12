"""Explicitly export sanitized API observations for a public dashboard."""
from datetime import datetime,timezone
from pathlib import Path
import argparse
import json
import os
from dashboard.data_access import read_api,presentation_export


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--api-url',default='http://127.0.0.1:8000')
    parser.add_argument('--confirm-public-data',action='store_true')
    args=parser.parse_args()
    if not args.confirm_public_data:
        parser.error('Confirm the data/terms decision before writing a file intended for a public repository.')
    bundle=presentation_export(read_api(args.api_url))
    if bundle['metadata']['data_kind']!='fred_acquisition':
        parser.error('This path expects the real local API dataset; use the demo generator for invented data.')
    bundle['metadata']['dashboard_exported_at']=datetime.now(timezone.utc).isoformat()
    path=Path(__file__).resolve().parents[1]/'dashboard/data/published.json'
    temporary=path.with_suffix('.tmp')
    path.parent.mkdir(parents=True,exist_ok=True)
    temporary.write_text(json.dumps(bundle,indent=2)+'\n',encoding='utf-8')
    os.replace(temporary,path)
    print(f'Exported {bundle["metadata"]["row_count"]} sanitized real historical rows to {path}.')
    print('This is a deliberate public-data artifact. Review it before committing; no raw responses or private paths were copied.')


if __name__=='__main__':main()