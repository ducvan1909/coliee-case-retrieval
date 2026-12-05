"""Read-only progress for disposable local integration tests."""
import json
from pathlib import Path
import sqlite3

root=Path(__file__).resolve().parents[3]
for path in sorted(root.glob('tmp*/p2/session/events.sqlite3'),key=lambda p:p.stat().st_mtime,reverse=True)[:4]:
    db=sqlite3.connect('file:'+path.as_posix()+'?mode=ro',uri=True)
    count=db.execute('select count(*) from events').fetchone()[0]
    data=db.execute('select seq,record from events order by seq desc limit 1').fetchone()
    event=json.loads(data[1]) if data else {}
    context=event.get('cm_context',{})
    print(json.dumps({'run':str(path.parent.parent),'events':count,'last_kind':event.get('kind'),
                      'tool':(event.get('action') or {}).get('action'),
                      'last_receipt_status':event.get('status'),
                      'query_conclusions':len(context.get('query_conclusions',{})),
                      'consumed_permits':len(context.get('survey',{}).get('consumed_permits',{})),
                      'consumed_keys':list(context.get('survey',{}).get('consumed_permits',{})),
                      'citation_edges':len(context.get('citation_edges',{}))}))
    db.close()
