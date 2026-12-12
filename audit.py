"""Deterministic, local GSC comparison audit. No network or LLM calls."""
from __future__ import annotations
import csv, io, re, math, zipfile, statistics
from collections import defaultdict
from datetime import date
from urllib.parse import urlsplit

MAX_FILE = 10 * 1024 * 1024
MAX_EXPANDED = 40 * 1024 * 1024
MAX_ROWS = 20_000
MAX_GSC_ROWS = 5_000
TABLES = {'pages':'page','queries':'query','countries':'country','devices':'device', 'search appearance':'appearance','search appearances':'appearance','chart':'chart','dates':'chart','filters':'filters'}
METRICS = ('clicks','impressions','ctr','position')
class AuditError(ValueError): pass

def norm(x): return re.sub(r'\s+', ' ', str(x or '').strip().lower())

def number(x, metric):
    s = str(x if x is not None else '').strip().replace('\u00a0','').replace(',','').replace(' ','')
    if s in ('','-','—','–','N/A','n/a'): return None
    pct = s.endswith('%')
    try: n = float(s.rstrip('%'))
    except ValueError: raise AuditError(f'Invalid {metric} value. Use an English-language Google export.')
    if not math.isfinite(n) or n < 0: raise AuditError(f'Invalid {metric} value.')
    if metric == 'ctr' and pct: n /= 100
    if metric == 'ctr' and n > 1: raise AuditError('CTR must be a percentage (e.g. 2.5%) or fraction.')
    if metric in ('clicks','impressions') and n != int(n): raise AuditError(f'{metric} must contain whole counts.')
    return n

def csv_rows(data):
    try: text = data.decode('utf-8-sig')
    except UnicodeDecodeError: raise AuditError('Use the original UTF-8 English CSV export.')
    try: dialect = csv.Sniffer().sniff(text[:8192], delimiters=',;\t')
    except csv.Error: dialect = csv.excel
    rows = []
    for row in csv.reader(io.StringIO(text), dialect):
        if len(rows) >= MAX_ROWS + 10: raise AuditError('CSV row limit exceeded.')
        if len(row) > 50: raise AuditError('CSV column limit exceeded.')
        rows.append(row)
    return rows

def load_gsc(blob, filename=''):
    if len(blob) > MAX_FILE: raise AuditError('Upload exceeds 10 MiB.')
    tables = {}
    if zipfile.is_zipfile(io.BytesIO(blob)):
        with zipfile.ZipFile(io.BytesIO(blob)) as z:
            infos = z.infolist()
            if len(infos) > 30 or sum(i.file_size for i in infos) > MAX_EXPANDED: raise AuditError('Archive exceeds safe expansion limits.')
            if '[Content_Types].xml' in z.namelist():
                if any(i.filename.lower().endswith('vbaproject.bin') for i in infos): raise AuditError('Macro-enabled workbooks are not accepted.')
                from openpyxl import load_workbook
                wb = load_workbook(io.BytesIO(blob), read_only=True, data_only=True, keep_links=False)
                try:
                    for sh in wb:
                        kind = TABLES.get(norm(sh.title))
                        if kind:
                            if sh.max_row and sh.max_row > MAX_GSC_ROWS: raise AuditError('Sheet row limit exceeded.')
                            if sh.max_column and sh.max_column > 50: raise AuditError('Sheet column limit exceeded.')
                            if kind in tables: raise AuditError('Duplicate report tabs.')
                            tables[kind] = [list(r) for r in sh.iter_rows(max_col=min(sh.max_column or 50,50), max_row=min(sh.max_row or MAX_GSC_ROWS,MAX_GSC_ROWS), values_only=True)]
                finally: wb.close()
            else:
                for i in infos:
                    if i.is_dir() or not i.filename.lower().endswith('.csv'): continue
                    kind = TABLES.get(norm(i.filename.rsplit('/',1)[-1][:-4]))
                    if not kind: continue
                    if kind in tables: raise AuditError('Duplicate report files.')
                    tables[kind] = csv_rows(z.read(i))
    else:
        rows = csv_rows(blob)
        if not rows: raise AuditError('Empty export.')
        first = norm(rows[0][0]) if rows[0] else ''
        kind = {'top pages':'page','page':'page','pages':'page','top queries':'query','query':'query','queries':'query'}.get(first)
        if not kind: raise AuditError('Upload the original Search Console comparison ZIP or Excel export, or a Pages/Queries CSV.')
        tables[kind] = rows
    if not any(k in tables for k in ('page','query','chart')): raise AuditError('No recognizable English Search Console performance tables.')
    return tables

def columns(headers):
    out = defaultdict(list)
    for i,h in enumerate(headers):
        h = norm(h)
        if re.search(r'\b(difference|change|delta)\b',h): continue
        for m in METRICS:
            if h == m: out[m].append((i,'')); break
            if h.endswith(' '+m): out[m].append((i,h[:-len(m)].strip())); break
            if h.startswith(m+' '): out[m].append((i,h[len(m):].strip())); break
    return out

def date_value(x):
    if hasattr(x,'date'): return x.date().isoformat()
    try: return date.fromisoformat(str(x)[:10]).isoformat()
    except (ValueError,TypeError): return None

def parse_table(rows, kind):
    if not rows: return [], False, []
    if len(rows)>MAX_GSC_ROWS+1: raise AuditError(f'{kind}: exceeds 5,000 rows; use a standard GSC export.')
    headers = rows[0]; cols = columns(headers)
    if not cols['clicks'] or not cols['impressions']: raise AuditError(f'{kind}: missing Clicks or Impressions columns.')
    compare = len(cols['clicks']) == 2
    expected = 2 if compare else 1
    if any(len(cols[m]) != expected for m in ('clicks','impressions')): raise AuditError(f'{kind}: ambiguous comparison columns.')
    labels = [p for _,p in cols['clicks']]
    for m in METRICS[1:]:
        if cols[m] and (len(cols[m]) != expected or [p for _,p in cols[m]] != labels): raise AuditError(f'{kind}: inconsistent period labels.')
    if compare and labels[0] and labels[0] == labels[1]: raise AuditError(f'{kind}: identical period labels.')
    # Standard GSC Compare exports place selected/current first and comparison second.
    # If labels explicitly invert that ordering, correct it.
    order = [0,1] if compare else [0]
    if compare and re.search(r'\b(previous|prior|baseline)\b',labels[0]) and not re.search(r'\b(previous|prior|baseline)\b',labels[1]): order.reverse()
    datecols = [i for i,h in enumerate(headers) if norm(h)=='date' or norm(h).endswith(' date') or norm(h).startswith('date ')]
    out=[]; seen=set()
    for raw in rows[1:]:
        if not raw or not any(x is not None and str(x).strip() for x in raw): continue
        raw = list(raw)+[None]*max(0,len(headers)-len(raw))
        key = str(raw[0] or '').strip()
        if kind != 'chart' and (not key or key in seen): raise AuditError(f'{kind}: missing or duplicate dimension value.')
        seen.add(key)
        periods=[]
        for p in order:
            d={m:number(raw[cols[m][p][0]],m) if cols[m] else None for m in METRICS}
            dt = date_value(raw[datecols[p]]) if len(datecols)>p else None
            if kind=='chart' and len(datecols)==expected and not dt and d['clicks'] is None and d['impressions'] is None:
                periods.append(None); continue
            if d['clicks'] is None or d['impressions'] is None: raise AuditError(f'{kind}: missing counts; do not edit exported values.')
            if d['clicks'] > d['impressions']: raise AuditError(f'{kind}: clicks exceed impressions.')
            d['ctr'] = d['clicks']/d['impressions'] if d['impressions'] else None
            if not d['impressions']: d['position']=None
            if dt: d['date']=dt
            periods.append(d)
        out.append({'key':key,'current':periods[0],'previous':periods[1] if compare else None})
    return out,compare,[labels[i] for i in order]

def totals(records, period):
    data = [r[period] for r in records if r[period] is not None]
    if not data: return None
    c=sum(d['clicks'] for d in data); i=sum(d['impressions'] for d in data)
    weighted=[(d['position'],d['impressions']) for d in data if d['position'] is not None]
    denom=sum(w for _,w in weighted)
    return {'clicks':c,'impressions':i,'ctr':c/i if i else None,'position':sum(p*w for p,w in weighted)/denom if denom else None,'rows':len(data)}

def changes(c,p):
    if p is None: return None
    diff=c['clicks']-p['clicks']
    imp=c['impressions']-p['impressions']
    # Symmetric decomposition exactly reconciles click delta when both periods have impressions.
    a,b=c['ctr'],p['ctr']; visibility=ctr_effect=None
    if a is not None and b is not None:
        visibility=imp*(a+b)/2; ctr_effect=(a-b)*(c['impressions']+p['impressions'])/2
    return {'click_delta':diff,'click_change':diff/p['clicks'] if p['clicks'] else None,'impression_delta':imp,
        'ctr_pp':(a-b)*100 if a is not None and b is not None else None,
        'position_delta':c['position']-p['position'] if c['position'] is not None and p['position'] is not None else None,
        'visibility_effect':visibility,'ctr_effect':ctr_effect}

def signal(c,p,d):
    if not p: return 'No comparison','Export date comparison if decline diagnosis is needed.'
    if d['click_delta']>=0: return 'Stable / growing','Monitor and protect existing performance.'
    if p['clicks']<10: return 'Low-volume decline','Monitor; small counts can fluctuate substantially.'
    if c['impressions']==0: return 'Visibility disappeared','Inspect URL indexing, redirects, canonical and recent changes; zero reported impressions is not proof of deindexing.'
    if d['position_delta'] is not None and d['position_delta']>=1 and d['impression_delta']<0: return 'Ranking + visibility deterioration','Inspect search intent, competitors, content coverage and indexing.'
    if d['position_delta'] is not None and d['position_delta']>=1: return 'Ranking deterioration','Review relevance, content quality, internal links and current results.'
    if d['ctr_pp'] is not None and d['ctr_pp']<=-0.5 and c['impressions']>=100: return 'CTR deterioration','Inspect current SERP layout, intent, titles and snippets; changes in query mix may contribute.'
    if d['impression_delta']<0: return 'Reduced impressions','Check demand, seasonality, visibility and query mix.'
    return 'Mixed / unclear','Inspect query mix and landing page changes; cause not established.'

def folder(key):
    try:
        u=urlsplit(key); parts=[p for p in u.path.split('/') if p]; return f'{u.netloc}/'+(parts[0]+'/' if parts else '')
    except ValueError: return '(unknown)'

def peer_groups(rows):
    bands=defaultdict(list)
    for r in rows:
        d=r['current']; pos=d['position']
        if pos is not None and 1<=pos<=20 and d['impressions']>=100 and d['ctr'] is not None:
            band=0 if pos<=3 else 1 if pos<=5 else 2 if pos<=10 else 3
            bands[band].append((d['ctr'],r['key'],d['impressions']))
    result={}
    for band,entries in bands.items():
        entries.sort(); result[band]=(entries,{k:i for i,(_,k,_) in enumerate(entries)},sum(im for _,_,im in entries))
    return result

def benchmark(groups, current):
    pos=current['current']['position']; own=current['current']
    if pos is None or not 1<=pos<=20 or own['impressions']<100 or own['ctr'] is None: return None
    band=0 if pos<=3 else 1 if pos<=5 else 2 if pos<=10 else 3
    if band not in groups: return None
    entries,index,im=groups[band]; n=len(entries)-1
    if n<5 or im-own['impressions']<1000: return None
    excluded=index[current['key']]
    value=lambda i: entries[i+(i>=excluded)][0]
    target=value(n//2) if n%2 else (value(n//2-1)+value(n//2))/2
    gain=round(own['impressions']*max(0,target-own['ctr']))
    return {'peer_ctr':target,'peer_count':n,'incremental_clicks':gain} if gain>=5 else None

def analyze(tables):
    warnings=['Separate GSC dimensions overlap; never add their losses together. Query/page relationships and cannibalization are not established by these exports.', 'Signals are observational, not proof of causation. No verified live indexing or SERP checks in v1.', 'GSC page/query rows can be truncated or anonymized; reported zeros do not establish absence from Google.']
    parsed={}; comparisons={}; labels={}
    for kind,rows in tables.items():
        if kind=='filters': continue
        try: parsed[kind],comparisons[kind],labels[kind]=parse_table(rows,kind)
        except AuditError as e:
            if kind in ('page','query','chart'): raise
            warnings.append(str(e)); continue
        if len(parsed[kind])>=1000 and kind in ('page','query'): warnings.append(f'{kind}: at least 1,000 rows; coverage may be truncated.')
    if not parsed: raise AuditError('No usable metrics.')
    compare=any(comparisons.values())
    if not compare: warnings.append('No date comparison: growth-only audit. Traffic drop diagnosis is unavailable.')
    if len(set(comparisons.values()))>1: warnings.append('Mixed comparison and single-period tables; only paired tables are used for changes.')
    chart=parsed.get('chart',[]); source='chart' if chart else ('page' if parsed.get('page') else 'query')
    c=totals(parsed.get(source,[]),'current'); p=totals(parsed.get(source,[]),'previous')
    if c is None: raise AuditError('No data rows to audit.')
    if source!='chart': warnings.append('Chart data unavailable; headline totals are visible table subtotals, not full site totals.')
    ranges={}
    for per in ('current','previous'):
        dates=[r[per].get('date') for r in chart if r[per] and r[per].get('date')]
        if dates:
            if len(set(dates))!=len(dates): raise AuditError('Duplicate dates in chart.')
            ranges[per]={'start':min(dates),'end':max(dates),'days_with_rows':len(dates)}
    if len(ranges)==2:
        for per,rng in ranges.items():
            period_rows=rng['days_with_rows']; total=c if per=='current' else p
            if total: total['clicks_per_chart_row']=total['clicks']/period_rows
            if (date.fromisoformat(rng['end'])-date.fromisoformat(rng['start'])).days+1 != period_rows: warnings.append(f'{per}: chart dates are not contiguous daily rows; verify granularity before interpreting daily averages.')
        if ranges['current']['start']<ranges['previous']['start']: raise AuditError('Current chart dates precede baseline; re-export with current period first.')
        if ranges['current']['start']<=ranges['previous']['end']: raise AuditError('Date comparison periods overlap; select nonoverlapping periods.')
        if ranges['current']['days_with_rows']!=ranges['previous']['days_with_rows']: warnings.append('Chart period row counts differ. Raw totals and task priorities are not like-for-like; check period duration and re-export equal-length periods before acting.')
    elif compare: warnings.append('Both date ranges not verified from chart; confirm equal duration and identical filters in GSC.')
    # A filter-only comparison (e.g. mobile vs desktop) is not a temporal decline.
    for kind,labs in labels.items():
        if len(labs)==2 and any(re.search(r'\b(mobile|desktop|tablet|image|video|news)\b',lab) for lab in labs):
            raise AuditError('Use a Date comparison, not a device or search-type comparison.')
    if 'filters' in tables:
        for fr in tables['filters']:
            if len(fr)>=2 and norm(fr[0]) in ('device','country','query','page','search appearance','search type') and 'compare' in norm(fr[1]): raise AuditError('Choose Date comparison, not a comparison of other filters.')
        filter_text=' '.join(str(v) for row in tables['filters'] for v in row if v is not None)
        if 'compare' not in filter_text.lower() and compare: warnings.append('Date comparison filter could not be verified from Filters tab.')
    else: warnings.append('Filters tab missing; confirm Search results, Date comparison and consistent filters.')
    dimensions={}; opportunities=[]
    for kind,rows in parsed.items():
        if kind=='chart': continue
        results=[]
        groups_for_ctr=peer_groups(rows) if kind in ('page','query') else {}
        for r in rows:
            cur,prev=r['current'],r['previous']; d=changes(cur,prev) if prev else None
            sig,action=signal(cur,prev,d)
            x={'key':r['key'],'current':cur,'previous':prev,'change':d,'signal':sig,'action':action}
            results.append(x)
            if kind in ('page','query'):
                b=benchmark(groups_for_ctr,r)
                if b: opportunities.append({'dimension':kind,'key':r['key'],'type':'CTR peer scenario',**b,'impressions':cur['impressions'],'position':cur['position'],'current_ctr':cur['ctr'],'action':'Review search intent and snippets; peer median is not a guaranteed target.'})
                if cur['position'] is not None and 4<=cur['position']<=20 and cur['impressions']>=100:
                    opportunities.append({'dimension':kind,'key':r['key'],'type':'Striking distance','impressions':cur['impressions'],'position':cur['position'],'current_ctr':cur['ctr'],'action':'Review relevance and internal links; validate search intent before optimization.'})
        dimensions[kind]=sorted(results,key=lambda r: (r['change']['click_delta'] if r['change'] else 0,r['key']))
    groups=defaultdict(list)
    for r in parsed.get('page',[]): groups[folder(r['key'])].append(r)
    folders=[]
    for k,rr in groups.items():
        cc,pp=totals(rr,'current'),totals(rr,'previous'); dd=changes(cc,pp) if pp else None
        folders.append({'key':k,'current':cc,'previous':pp,'change':dd,'pages':len(rr)})
    folders.sort(key=lambda x:x['change']['click_delta'] if x['change'] else 0)
    tasks=[]
    for r in dimensions.get('page',[]):
        d=r['change']; lost=max(0,-d['click_delta']) if d else 0
        if lost>=5:
            tasks.append({'url':r['key'],'priority':'P1' if lost>=100 else 'P2' if lost>=25 else 'P3','observed_clicks_lost':lost,'scenario_clicks':None,'signal':r['signal'],'action':r['action'],'owner':'SEO','measure':'GSC clicks, impressions, position and CTR','window':'0–30 days' if lost>=25 else '31–60 days'})
    existing={t['url'] for t in tasks}
    for o in sorted(opportunities,key=lambda x:(x.get('incremental_clicks',0),x['impressions']),reverse=True):
        if o['dimension']!='page' or o['key'] in existing: continue
        existing.add(o['key']); tasks.append({'url':o['key'],'priority':'P2' if o.get('incremental_clicks',0)>=50 else 'P3','observed_clicks_lost':0,'scenario_clicks':o.get('incremental_clicks'),'signal':o['type'],'action':o['action'],'owner':'SEO / Content','measure':'GSC clicks and CTR; compare equivalent dates','window':'31–60 days'})
    if len(ranges)==2 and ranges['current']['days_with_rows']!=ranges['previous']['days_with_rows']:
        tasks=[t for t in tasks if not t['observed_clicks_lost']]
        warnings.append('Loss-based action tasks suppressed because chart row counts differ. Re-export equal-duration periods.')
    tasks.sort(key=lambda t:(t['priority'],-max(t['observed_clicks_lost'],t['scenario_clicks'] or 0)))
    return {'headline':{'source':source,'current':c,'previous':p,'change':changes(c,p) if p else None,'ranges':ranges,'labels':labels.get(source,[])},'dimensions':dimensions,'folders':folders,'opportunities':opportunities,'tasks':tasks,'chart':chart,'warnings':warnings,'filters':tables.get('filters',[])}

def add_ga4(report, blob, origin):
    """Optional current-period GA4 landing page CSV, prefiltered to Google organic.
    Exact path+query match, no revenue attribution to keywords."""
    rows=csv_rows(blob)
    header=None
    for i,r in enumerate(rows[:50]):
        h=[norm(x) for x in r]
        if 'sessions' in h and any(x in h for x in ('landing page','landing page + query string')):
            header=i; break
    if header is None: raise AuditError('GA4: export Landing page report with Sessions and optional Key events / Total revenue.')
    h=[norm(x) for x in rows[header]]
    idx=lambda *names: next((h.index(n) for n in names if n in h),None)
    lp=idx('landing page + query string','landing page'); sess=idx('sessions'); events=idx('key events','conversions'); rev=idx('total revenue','purchase revenue')
    o=urlsplit(origin)
    if o.scheme not in ('https','http') or not o.hostname or o.path not in ('','/') or o.query or o.fragment: raise AuditError('GA4: specify exact website origin, e.g. https://www.example.com.')
    def key(x):
        u=urlsplit(x)
        if u.netloc and u.netloc.lower()!=o.netloc.lower(): return None
        return (u.path or '/')+('?' + u.query if u.query else '')
    data={}
    for row in rows[header+1:]:
        if not row or len(row)<=max(lp,sess) or not row[lp] or row[lp] in ('(not set)','(other)','Total','Totals','Grand total'): continue
        if not row[lp].startswith(('/', 'https://','http://')): continue
        k=key(row[lp]);
        if k is None: continue
        if k in data: raise AuditError('GA4: duplicate landing pages; remove secondary dimensions before export.')
        def get(i,m): return number(row[i],m) if i is not None and i<len(row) else None
        data[k]={'sessions':get(sess,'sessions'),'key_events':get(events,'key events'),'revenue':get(rev,'revenue')}
    if not data: raise AuditError('GA4: no usable landing pages.')
    joined=[]
    for r in report['dimensions'].get('page',[]):
        u=urlsplit(r['key'])
        if u.scheme!=o.scheme or u.netloc.lower()!=o.netloc.lower(): continue
        k=key(r['key'])
        if k not in data: continue
        a=data[k]; d=r['change']; lost=max(0,-d['click_delta']) if d else 0
        joined.append({'url':r['key'],'clicks_lost':lost,'current_clicks':r['current']['clicks'],**a,'revenue_per_session':a['revenue']/a['sessions'] if a['revenue'] is not None and a['sessions'] else None})
    report['ga4']=sorted(joined,key=lambda x:(x['revenue'] or 0,x['clicks_lost']),reverse=True)
    report['warnings'].append(f'GA4: {len(joined)} exact URL matches. User must confirm current GSC dates, Google / organic traffic, currency and property. Revenue is observed current-period landing-page revenue, not a recovery forecast. GSC clicks and GA4 sessions differ.')
    if not joined: report['warnings'].append('GA4: no URL matches; check origin, path and query-string differences.')
    byurl={r['url']:r for r in joined}
    for t in report['tasks']:
        a=byurl.get(t['url']); t['current_ga4_revenue']=a['revenue'] if a else None; t['current_ga4_key_events']=a['key_events'] if a else None
    # Keep priority class but surface high business value within a class.
    report['tasks'].sort(key=lambda t:(t['priority'],-(t.get('current_ga4_revenue') or 0),-max(t['observed_clicks_lost'],t['scenario_clicks'] or 0)))
    return report
