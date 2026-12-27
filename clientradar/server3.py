"""Run the unified, loopback-only ClientRadar 3.3 interface."""
from __future__ import annotations
import argparse, json, sqlite3, threading, webbrowser
from http.server import ThreadingHTTPServer
from pathlib import Path
from .campaigns3 import Campaigns
from .local_verifier34 import LocalVerifier
from .preview import STATIC, make_server as legacy_server

BASE=Path(__file__).resolve().parent.parent
def make_server(port=8770,*,data_dir=None,store=None):
    # Use the already-tested legacy Handler for the offline workbench/plan endpoints.
    with legacy_server(0) as legacy: Legacy=legacy.RequestHandlerClass
    engine=store if store is not None else Campaigns(Path(data_dir or BASE/'data')/'clientradar3.sqlite3',imports=(Path(data_dir).parent/'imports' if data_dir else BASE/'imports'))
    verifier=LocalVerifier(engine.path.parent,engine.imports)
    def handoff(data):
        if data.get('confirmed') is not True:raise ValueError('confirm one map object for manual review')
        cid=data.get('campaign_id')
        with engine.db() as db:
            camp=engine._campaign(db,cid)
            if camp['kind']!='agency_fit' or camp['country']!='IQ':raise ValueError('select an Iraqi agency-fit campaign')
        preview=verifier.handoff_preview({'id':data.get('id')})
        res=engine.import_records({'id':cid,'records':[preview['record']]})
        return {'counts':res['counts'],'qualified':False,'review_only':True}
    class Handler(Legacy):
        def do_GET(self):
            if not self.permitted():return self.write({'error':'local origin only'},403)
            if self.path=='/api/v3/state':
                try:return self.write(engine.state())
                except (RuntimeError,ValueError,sqlite3.Error):return self.write({'error':'could not read local state'},500)
            if self.path=='/api/v3/local-verifier/status':
                try:return self.write(verifier.status())
                except (RuntimeError,ValueError,sqlite3.Error,OSError):return self.write({'error':'local index unavailable'},503)
            names={'/verifier34.js':('verifier34.js','text/javascript'),'/agency33.js':('agency33.js','text/javascript'),'/':('sales.html','text/html'),'/sales.js':('sales.js','text/javascript'),'/sales.css':('sales.css','text/css'),'/preview':('index.html','text/html')}
            if self.path not in names:return super().do_GET()
            n,m=names[self.path]
            return self.write((STATIC/n).read_bytes(),mime=m+'; charset=utf-8')
        def do_POST(self):
            if not self.path.startswith('/api/v3/'):return super().do_POST()
            if not self.permitted():return self.write({'error':'local origin only'},403)
            if self.headers.get_content_type()!='application/json':return self.write({'error':'JSON required'},415)
            routes={'/api/v3/campaign':engine.create,'/api/v3/run':engine.run,'/api/v3/import':engine.import_records,'/api/v3/places':lambda d:engine.run(d,places=True),'/api/v3/review':engine.review,'/api/v3/draft':engine.draft,'/api/v3/site-audit':engine.site_audit}
            routes.update({
                '/api/v3/local-verifier/import':verifier.import_snapshot,
                '/api/v3/local-verifier/import-osm':verifier.import_osm,
                '/api/v3/local-verifier/search':verifier.search,
                '/api/v3/local-verifier/batch':verifier.batch,
                '/api/v3/local-verifier/reconcile':verifier.reconcile,
                '/api/v3/local-verifier/handoff':handoff})
            if hasattr(engine,'features'):
                routes.update({'/api/v3/history/record':engine.features.record_history,'/api/v3/history/preview':engine.features.preview_history,'/api/v3/history/commit':engine.features.commit_history,'/api/v3/social':engine.features.social})
            if hasattr(engine,'agency'):
                from .receipts331 import add as add_receipts
                routes.update({'/api/v3/agency/evidence':engine.agency.record,'/api/v3/agency/lookups':lambda d:add_receipts(engine.agency,d)})
            if hasattr(engine,'search_queue'):
                q=engine.search_queue
                routes.update({'/api/v3/queue/add':q.enqueue,'/api/v3/queue/cancel':q.cancel,'/api/v3/queue/next':lambda d:q.step(queued=True),'/api/v3/queue/start':q.start,'/api/v3/queue/pause':q.pause})
            if self.path not in routes:return self.write({'error':'unknown endpoint'},404)
            try:
                limit=46000 if self.path=='/api/v3/agency/evidence' else 300000 if self.path=='/api/v3/import' else 275000 if self.path=='/api/v3/site-audit' else 14000
                n=int(self.headers.get('Content-Length','0'))
                if not 0<n<=limit:return self.write({'error':'request size limit'},413)
                self.connection.settimeout(15)
                d=json.loads(self.rfile.read(n))
                if not isinstance(d,dict):raise ValueError('JSON object required')
                res=routes[self.path](d)
                return self.write(res)
            except (ValueError,TypeError,KeyError,TimeoutError,OverflowError) as exc:return self.write({'error':str(exc)[:480]},400)
            except (sqlite3.Error,OSError,RuntimeError):return self.write({'error':'local operation unavailable; no automatic fallback'},503)
    return ThreadingHTTPServer(('127.0.0.1',port),Handler)

def main():
    p=argparse.ArgumentParser(description='ClientRadar 3.4 local campaign desk')
    p.add_argument('--port',type=int,default=8770)
    p.add_argument('--data-dir',type=Path,help='separate data directory; never use legacy databases')
    p.add_argument('--no-browser',action='store_true')
    a=p.parse_args()
    with make_server(a.port,data_dir=a.data_dir) as srv:
        url='http://127.0.0.1:'+str(srv.server_port)
        print('ClientRadar 3.4: '+url,flush=True)
        if not a.no_browser:threading.Timer(.2,lambda:webbrowser.open(url)).start()
        try:srv.serve_forever()
        except KeyboardInterrupt:pass

if __name__=='__main__':main()
