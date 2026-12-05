"""Read-only source-shape inventory before freezing an evidence expansion policy."""
from collections import Counter
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
OUT = Path(__file__).resolve().parent


def main():
    from pipeline_v2.experiments.cm4_citation_probe import core
    run = ROOT / 'cache/cm4-citation-p0-v2-20261126'
    plan = core.load_prepared(run)
    core.summarize(run)
    rows = []
    for job in plan['jobs']:
        body = core.read(run / 'requests' / job['job_id'] / 'payload.json')
        roles = body['m6']['identity_check']['roles']
        a_refs = set(roles['a_refs'])
        text = '\n'.join(r['text'] for r in body['excerpts'] if r['ref'] in a_refs)
        # Inventory literal pointers only, never bare [N] paragraph headings.
        pointers = re.findall(r'\bat\s+(?:para(?:graph)?s?\.?\s*)\[?(\d+)\]?', text, re.I)
        rows.append({'case_id': job['case_id'], 'excerpts': len(body['excerpts']),
                     'role_counts': {k: len(v) for k,v in roles.items()},
                     'literal_at_para_pointers': pointers, 'old_input_tokens': job['input_tokens']})
    value = {'completed_cases': len(rows), 'max_original_excerpts': max(r['excerpts'] for r in rows),
             'original_excerpt_counts': dict(Counter(r['excerpts'] for r in rows)),
             'max_original_role_refs': {k: max(r['role_counts'][k] for r in rows) for k in roles},
             'cases_with_literal_pointers': [r['case_id'] for r in rows if r['literal_at_para_pointers']],
             'cases': rows, 'new_provider_calls': 0}
    (OUT / 'input_inventory.json').write_text(json.dumps(value, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({k:v for k,v in value.items() if k != 'cases'}, indent=2))


if __name__ == '__main__':
    main()
