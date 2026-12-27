"""Bounded HTTPS probe of an explicitly supplied, permitted business website.

No credentials, redirects, social platforms, external files, cookies, rate-limit
bypass or HTML execution.  A positive result is a website pointer, not identity
proof. A failure is never proof that a website does not exist.
"""
import argparse,http.client,ipaddress,json,socket,ssl,time,re
from html.parser import HTMLParser
from urllib.parse import urlsplit,urlunsplit
from urllib.robotparser import RobotFileParser

UA='ClientRadarPublicWebsiteVerifier/0.1'
LIMIT=256*1024
BLOCKED=('instagram.com','facebook.com','linkedin.com','tiktok.com','x.com','twitter.com','reddit.com','youtube.com','t.me','telegram.org','google.com','bing.com','brave.com')
def target(raw):
 p=urlsplit(raw)
 if p.scheme!='https' or not p.hostname or p.username or p.password or p.port not in (None,443):raise ValueError('HTTPS business domain required')
 host=p.hostname.encode('idna').decode('ascii').lower().rstrip('.')
 if '.' not in host or host.endswith(('.local','.internal','.localhost')) or any(host==d or host.endswith('.'+d) for d in BLOCKED):raise ValueError('source not permitted')
 try:ipaddress.ip_address(host);raise ValueError('IP literals not allowed')
 except ValueError as e:
  if str(e)=='IP literals not allowed':raise
 if p.fragment:raise ValueError('remove URL fragment')
 return host,p.path or '/',p.query

def resolve(host):
 infos=socket.getaddrinfo(host,443,type=socket.SOCK_STREAM)
 ips=list(dict.fromkeys(i[4][0] for i in infos))
 if not ips or any(not ipaddress.ip_address(i).is_global for i in ips):raise ValueError('private or unresolved network destination')
 return ips[0]

class PinnedHTTPS(http.client.HTTPSConnection):
 def __init__(self,host,ip,timeout=8):super().__init__(host,443,timeout=timeout,context=ssl.create_default_context());self.ip=ip
 def connect(self):
  self.sock=socket.create_connection((self.ip,443),self.timeout)
  try:self.sock=self._context.wrap_socket(self.sock,server_hostname=self.host)
  except BaseException:self.sock.close();raise

def get(host,path,limit):
 ip=resolve(host);conn=PinnedHTTPS(host,ip)
 try:
  conn.request('GET',path,headers={'User-Agent':UA,'Accept':'text/html,text/plain','Accept-Encoding':'identity','Connection':'close'})
  r=conn.getresponse()
  ctype=r.getheader('Content-Type','').lower()
  if r.status!=200:return r.status,ctype,b''
  if r.getheader('Content-Encoding','identity').lower()!='identity':return r.status,ctype,b''
  if not ('text/html' in ctype or 'text/plain' in ctype):return r.status,ctype,b''
  body=r.read(limit+1)
  if len(body)>limit:return r.status,ctype,b''
  return r.status,ctype,body
 finally:conn.close()

class Meta(HTMLParser):
 def __init__(self):super().__init__(convert_charrefs=True);self.in_title=False;self.title=[];self.desc=''
 def handle_starttag(self,tag,attrs):
  a=dict(attrs)
  if tag=='title':self.in_title=True
  if tag=='meta' and a.get('name','').lower()=='description':self.desc=(a.get('content') or '')[:500]
 def handle_endtag(self,tag):
  if tag=='title':self.in_title=False
 def handle_data(self,data):
  if self.in_title and len(''.join(self.title))<250:self.title.append(data[:250])

def probe(url):
 host,path,q=target(url);relative=path+('?' + q if q else '')
 start=time.monotonic()
 result={'url':url,'access':'unknown','website_missing':False,'ownership_verified':False,'new_live_evidence':False,'requests':0,'ai_calls':0}
 try:
  # Conservatively require readable robots policy, do not follow redirects or infer permission on errors.
  result['requests']+=1;code,ct,robots=get(host,'/robots.txt',64*1024)
  result['robots_http']=code
  if code!=200 or not robots or 'text/plain' not in ct:
   result['access']='robots_unavailable';return result
  lines=robots.decode('utf-8','replace').splitlines()
  # stdlib robotparser does not implement wildcard/end-anchor matching correctly.
  # Refuse ambiguous directives rather than accidentally violating a site's policy.
  if any(re.match(r'^\s*(?:allow|disallow)\s*:',line,re.I) and any(ch in line.split(':',1)[1].split('#',1)[0] for ch in ('*','$')) for line in lines):
   result['access']='crawl_policy_requires_review';return result
  parser=RobotFileParser();parser.parse(lines)
  if not parser.can_fetch(UA,url):
   result['access']='robots_disallow';return result
  delay=parser.crawl_delay(UA) or parser.crawl_delay('*') or 0
  rate=parser.request_rate(UA) or parser.request_rate('*')
  if delay>2 or rate is not None:
   result['access']='crawl_policy_requires_review';return result
  if delay:time.sleep(delay)
  result['requests']+=1;code,ct,body=get(host,relative,LIMIT)
  result['website_http']=code
  if code!=200 or not body or 'text/html' not in ct:
   result['access']='unresolved';return result
  h=Meta();h.feed(body.decode('utf-8','replace'))
  result.update(access='opened_public_html',new_live_evidence=True,title=''.join(h.title).strip()[:250],description=h.desc)
  return result
 except (OSError,ValueError,http.client.HTTPException,ssl.SSLError):
  result['access']='unresolved';return result
 finally:result['elapsed_ms']=round((time.monotonic()-start)*1000)
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--url',required=True);p.add_argument('--confirm-source-permitted',action='store_true',required=True)
 a=p.parse_args();print(json.dumps(probe(a.url),ensure_ascii=False,indent=2))
