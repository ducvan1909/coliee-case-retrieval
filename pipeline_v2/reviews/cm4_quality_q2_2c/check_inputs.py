"""Verify only the four Q2.2c-authorized development/regression bundles."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent
BUNDLES=('cm4_profile_reference_offline_20261216','cm4_profile_eval_f03d4a1',
         'cm4_profile_reference_q22b_20261217','cm4_profile_eval_q22b_20261217')

def verify(main_root):
    result=[]
    for name in BUNDLES:
        root=(main_root/'pipeline_v2/reviews'/name).resolve()
        manifest=root/'CHECKSUMS.sha256'
        rows=[]
        for line in manifest.read_text(encoding='utf-8-sig').splitlines():
            if not line.strip() or line.lstrip().startswith('#'):continue
            expected,relative=line.split(maxsplit=1)
            path=(root/relative.lstrip('*')).resolve()
            if not path.is_relative_to(root):raise ValueError('Checksum escapes authorized bundle')
            actual=sha256(path.read_bytes()).hexdigest()
            if actual!=expected.lower():raise ValueError('Input checksum mismatch: '+str(path))
            rows.append(dict(path=str(path.relative_to(root)).replace('\\','/'),sha256=actual,match=True))
        result.append(dict(bundle=name,root=str(root),manifest_sha256=sha256(manifest.read_bytes()).hexdigest(),files=rows,all_match=True))
    return result

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--main-root',type=Path,required=True)
    args=ap.parse_args()
    result=verify(args.main_root)
    (HERE/'INPUT_CHECKSUMS.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({r['bundle']:len(r['files']) for r in result}))

if __name__=='__main__':main()
