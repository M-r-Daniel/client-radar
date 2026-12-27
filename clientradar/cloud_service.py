"""Private staging API and real MCP SDK Streamable HTTP on one loopback listener."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
import re
import secrets
import time
from pathlib import Path
from starlette.requests import Request
from starlette.responses import JSONResponse
from mcp.server.fastmcp import FastMCP, Context
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations
from .cloud_queue import SharedQueue, QueueError

SCOPES={'enqueue','claim','complete','status','evidence_page'}
MAX_BODY=65536

def load_tokens(path):
    if path.stat().st_size>65536:raise ValueError('Token config too large')
    if os.name=='posix' and path.stat().st_mode & 0o077:raise ValueError('Token config must be owner-only (chmod 600)')
    rows=json.loads(path.read_text())
    if not isinstance(rows,list) or not 1<=len(rows)<=100:raise ValueError('Invalid token config')
    names=set(); hashes=set()
    for r in rows:
        if set(r)!={'agent','sha256','scopes','expires'} or not re.fullmatch(r'[A-Za-z0-9_-]{1,64}',r['agent']) or not re.fullmatch(r'[a-f0-9]{64}',r['sha256']) or not isinstance(r['scopes'],list) or not all(isinstance(s,str) and s in SCOPES for s in r['scopes']) or type(r['expires']) is not int or r['agent'] in names or r['sha256'] in hashes:
            raise ValueError('Invalid token identity or scope')
        names.add(r['agent']); hashes.add(r['sha256'])
    return rows

def build_app(queue, tokens, port):
    hosts=[f'127.0.0.1:{port}',f'localhost:{port}']
    origins=[f'http://{h}' for h in hosts]
    server=FastMCP('ClientRadar Cloud Staging',stateless_http=True,json_response=True,
                   streamable_http_path='/mcp',max_request_body_size=MAX_BODY,
                   transport_security=TransportSecuritySettings(allowed_hosts=hosts,allowed_origins=origins))
    def run(scope, op, data):
        principal=scope.get('clientradar_principal')
        if principal is None:raise QueueError(401,'Authentication required')
        if op not in principal['scopes']:raise QueueError(403,'Insufficient scope')
        if op=='status':return queue.status()
        if op=='evidence_page':return queue.evidence_page(data)
        return getattr(queue,op)(principal['agent'],data)
    def tool(ctx, op, data):
        try:
            req=ctx.request_context.request
            if req is None:raise QueueError(401,'Authentication required')
            return run(req.scope,op,data)
        except QueueError as err:raise ValueError(f'{err.status}: {err.message}') from None

    @server.tool(annotations=ToolAnnotations(readOnlyHint=False,destructiveHint=False,idempotentHint=True,openWorldHint=False))
    def radar_enqueue(request_key:str,campaign:str,kind:str,country:str,city:str,query:str,ctx:Context)->dict:
        """Queue bounded research only; does not execute searches, contact businesses, or fetch URLs."""
        return tool(ctx,'enqueue',{'request_key':request_key,'campaign':campaign,'kind':kind,'country':country,'city':city,'query':query})

    @server.tool(annotations=ToolAnnotations(readOnlyHint=False,destructiveHint=False,idempotentHint=False,openWorldHint=False))
    def radar_claim(request_key:str,lease_seconds:int,ctx:Context)->dict:
        """Reserve one task for this agent. Lost response: retry with same key yields receipt, never another lease."""
        return tool(ctx,'claim',{'request_key':request_key,'lease_seconds':lease_seconds})

    @server.tool(annotations=ToolAnnotations(readOnlyHint=False,destructiveHint=False,idempotentHint=True,openWorldHint=False))
    def radar_complete(request_key:str,task_id:str,lease_token:str,evidence:list[dict],ctx:Context)->dict:
        """Complete an owned lease with public business-only evidence (name, city, source_url, observation, status)."""
        return tool(ctx,'complete',{'request_key':request_key,'task_id':task_id,'lease_token':lease_token,'evidence':evidence})

    @server.tool(annotations=ToolAnnotations(readOnlyHint=True,destructiveHint=False,idempotentHint=True,openWorldHint=False))
    def radar_status(ctx:Context)->dict:
        """Show shared queue counts, not verified company counts."""
        return tool(ctx,'status',{})

    @server.tool(annotations=ToolAnnotations(readOnlyHint=True,destructiveHint=False,idempotentHint=True,openWorldHint=False))
    def radar_evidence_page(after:str,limit:int,ctx:Context)->dict:
        """Read a bounded page of shared evidence; use empty cursor first. Not a snapshot during concurrent imports."""
        return tool(ctx,'evidence_page',{'after':after,'limit':limit})

    @server.custom_route('/api/v1/queue/{operation}',methods=['GET','POST'])
    async def rest(req:Request):
        op=req.path_params['operation']
        if op not in SCOPES:return JSONResponse({'error':'Not found'},status_code=404)
        if (op=='status')!=(req.method=='GET'):return JSONResponse({'error':'Method not allowed'},status_code=405)
        try:
            if req.method=='POST':
                if req.headers.get('content-type','').split(';')[0].strip()!='application/json':raise QueueError(415,'JSON required')
                data=await req.json()
            else:data={}
            return JSONResponse(run(req.scope,op,data))
        except QueueError as err:return JSONResponse({'error':err.message},status_code=err.status)
        except (ValueError,TypeError,RecursionError):return JSONResponse({'error':'Invalid input'},status_code=400)

    inner=server.streamable_http_app()
    async def app(scope,receive,send):
        if scope['type']!='http':
            return await inner(scope,receive,send)
        hdrs=scope['headers']
        def values(k):return [v.decode('latin1') for key,v in hdrs if key==k]
        async def deny(status,msg):
            headers={'WWW-Authenticate':'Bearer realm="clientradar-staging"'} if status==401 else {}
            await JSONResponse({'error':msg},status_code=status,headers=headers)(scope,receive,send)
        if values(b'host') not in [[h] for h in hosts]:return await deny(421,'Host denied')
        if values(b'origin') not in [[],*[[o] for o in origins]]:return await deny(403,'Origin denied')
        auth=values(b'authorization')
        if len(auth)!=1 or not re.fullmatch(r'Bearer [A-Za-z0-9_-]{32,128}',auth[0]):return await deny(401,'Authentication required')
        digest=hashlib.sha256(auth[0][7:].encode()).hexdigest()
        principal=None
        for candidate in tokens:
            if secrets.compare_digest(candidate['sha256'],digest) and candidate['expires']>int(time.time()):principal=candidate
        if principal is None:return await deny(401,'Authentication required')
        scope['clientradar_principal']=principal
        if scope['path']=='/mcp' and scope['method'] in ('GET','DELETE'):return await deny(405,'Stateless POST only')
        body=bytearray()
        more=True
        while more:
            msg=await receive()
            if msg['type']=='http.disconnect':return
            body.extend(msg.get('body',b''))
            if len(body)>MAX_BODY:return await deny(413,'Request too large')
            more=msg.get('more_body',False)
        emitted=False
        async def replay():
            nonlocal emitted
            if not emitted:
                emitted=True
                return {'type':'http.request','body':bytes(body),'more_body':False}
            return await receive()
        return await inner(scope,replay,send)
    return app

def main(argv=None):
    parser=argparse.ArgumentParser(description='ClientRadar private cloud-MCP staging: loopback only')
    parser.add_argument('--data-dir',type=Path,required=True)
    parser.add_argument('--token-file',type=Path)
    admin=parser.add_mutually_exclusive_group()
    admin.add_argument('--import-intake',type=Path,help='Offline owner-only intake JSON import; exits without launching server')
    admin.add_argument('--export-evidence',action='store_true',help='Offline owner-only JSONL export to stdout; exits without launching server')
    admin.add_argument('--export-archive',action='store_true',help='Offline grouped native-compatible archive JSON export to stdout')
    parser.add_argument('--port',type=int,default=8765)
    args=parser.parse_args(argv)
    if not 1024<=args.port<=65535:parser.error('port out of range')
    if args.import_intake is not None:
        from .cloud_admin import import_intake
        print(json.dumps(import_intake(SharedQueue(args.data_dir),args.import_intake)))
        return
    if args.export_archive:
        from .cloud_admin import export_archive
        print(json.dumps(export_archive(SharedQueue(args.data_dir)),ensure_ascii=True))
        return
    if args.export_evidence:
        with SharedQueue(args.data_dir).connect() as db:
            for r in db.execute('SELECT e.id,e.payload,g.entity_key FROM evidence e JOIN evidence_entity g ON e.id=g.evidence_id ORDER BY e.id'):
                print(json.dumps({'id':r['id'],'provisional_entity_key':r['entity_key'],**json.loads(r['payload'])},ensure_ascii=True))
        return
    if args.token_file is None:parser.error('--token-file required to serve')
    import uvicorn
    uvicorn.run(build_app(SharedQueue(args.data_dir),load_tokens(args.token_file),args.port),
                host='127.0.0.1',port=args.port,proxy_headers=False,access_log=False,log_level='warning')

if __name__=='__main__':main()
