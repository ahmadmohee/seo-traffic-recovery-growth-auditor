"""Restricted HTTPS downloads: no arbitrary hosts, redirects, private addresses or proxies."""
import http.client, ssl, socket, ipaddress, os, time, json, re
from urllib.parse import urlsplit
from datetime import date, datetime
from zoneinfo import ZoneInfo
from audit import AuditError, MAX_FILE

def fetch(url, *, official=False, limit=MAX_FILE):
    try: u=urlsplit(url); host=u.hostname; port=u.port
    except ValueError: raise AuditError('Invalid download URL.')
    if not host or u.scheme!='https' or port not in (None,443) or u.username or u.password or u.fragment: raise AuditError('Only approved HTTPS file URLs are accepted.')
    allowed={x.strip().lower() for x in os.getenv('FILE_DOWNLOAD_HOSTS','files.oaiusercontent.com').split(',') if x.strip()}
    if official:
        if host!='status.search.google.com' or u.path!='/incidents.json' or u.query: raise AuditError('Invalid status feed URL.')
    elif host not in allowed:
        # Reveal only a syntactically valid hostname, never the signed URL, path or query.
        diagnostic = host if len(host) <= 253 and re.fullmatch(r'[a-z0-9.-]+', host) else '[invalid hostname]'
        raise AuditError('File download host not configured; contact plugin administrator. Rejected hostname: '+diagnostic)
    try:
        ips=list(dict.fromkeys(r[4][0] for r in socket.getaddrinfo(host,443,family=socket.AF_INET,type=socket.SOCK_STREAM)))
        if not ips or any(not ipaddress.ip_address(ip).is_global for ip in ips): raise AuditError('Download address blocked.')
        # Connect to the already validated address, while verifying TLS for original hostname.
        class Pinned(http.client.HTTPSConnection):
            def connect(self):
                raw=socket.create_connection((ips[0],443),timeout=self.timeout)
                self.sock=self._context.wrap_socket(raw,server_hostname=self.host)
        con=Pinned(host,443,timeout=8,context=ssl.create_default_context()); start=time.monotonic()
        try:
            con.request('GET', (u.path or '/')+('?' + u.query if u.query else ''),headers={'Accept-Encoding':'identity','User-Agent':'SEO-Traffic-Auditor/1.0'})
            res=con.getresponse()
            if res.status!=200: raise AuditError('Download unavailable or expired; upload the file again.')
            size=res.getheader('Content-Length')
            if size and int(size)>limit: raise AuditError('Download too large.')
            buf=bytearray()
            while True:
                if time.monotonic()-start>25: raise AuditError('Download timeout.')
                chunk=res.read(min(65536,limit+1-len(buf)))
                if not chunk: break
                buf.extend(chunk)
                if len(buf)>limit: raise AuditError('Download too large.')
            return bytes(buf)
        finally: con.close()
    except AuditError: raise
    except (OSError,ValueError,http.client.HTTPException): raise AuditError('Secure download failed; retry with a fresh file.') from None

def status_updates(report, incidents=None):
    ranges=report['headline']['ranges']
    if not ranges: return []
    if incidents is None: incidents=json.loads(fetch('https://status.search.google.com/incidents.json',official=True,limit=4*1024*1024))
    if not isinstance(incidents,list): raise AuditError('Unexpected Google status format.')
    def pacific(x): return datetime.fromisoformat(x.replace('Z','+00:00')).astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat()
    out=[]
    for inc in incidents:
        if not isinstance(inc,dict) or inc.get('service_name') not in ('Ranking','Indexing','Crawling','Serving'): continue
        try: start=pacific(inc['begin']); end=pacific(inc['end']) if inc.get('end') else None
        except (ValueError,KeyError,TypeError): continue
        text=' '.join(x.get('text','') for x in inc.get('updates',[]) if isinstance(x,dict)).lower()
        preannounced='preannounced' in text and 'released the' not in text
        overlaps=[p for p,r in ranges.items() if start<=r['end'] and (end or date.today().isoformat())>=r['start']]
        if not overlaps: continue
        out.append({'title':str(inc.get('external_desc',''))[:200],'start':start,'end':end,'overlap':', '.join(overlaps)+(' (announcement only)' if preannounced else ''),'url':'https://status.search.google.com/summary'})
    return out[:50]
