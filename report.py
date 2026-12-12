"""Generate an Excel worklist on the deployed server (not an external service)."""
import re
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.chart import LineChart, Reference
from openpyxl.utils import get_column_letter
from openpyxl.formatting.rule import ColorScaleRule

NAVY='183B51'; BLUE='E8F0F5'

def safe(v):
    if isinstance(v,str):
        v=re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]','',v)[:32767]
        if v.lstrip().startswith(('=','+','-','@')): return "'"+v
    return v

def write_report(a,path):
    w=Workbook(); w.remove(w.active)
    def sheet(name, headers, rows, widths=None, pct=(), money=(), decimals=()):
        s=w.create_sheet(name); s.append(headers)
        for r in rows: s.append([safe(x) for x in r])
        s.freeze_panes='A2'; s.auto_filter.ref=s.dimensions; s.sheet_view.showGridLines=False
        for c in s[1]: c.fill=PatternFill('solid',fgColor=NAVY); c.font=Font(color='FFFFFF',bold=True); c.alignment=Alignment(wrap_text=True,vertical='center')
        s.row_dimensions[1].height=30
        for j,h in enumerate(headers,1):
            s.column_dimensions[get_column_letter(j)].width=(widths[j-1] if widths and j<=len(widths) else max(15,min(38,len(h)+4)))
        for row in s.iter_rows(min_row=2):
            for c in row:
                if c.row%2==0: c.fill=PatternFill('solid',fgColor=BLUE)
                if isinstance(c.value,str): c.alignment=Alignment(wrap_text=True,vertical='top')
                if isinstance(c.value,(int,float)): c.number_format='0.0%' if c.column in pct else '#,##0.00' if c.column in money or c.column in decimals else '#,##0'
            s.row_dimensions[row[0].row].height=31 if name!='Data quality' else 60
        return s
    h=a['headline']; c=h['current']; p=h['previous'] or {}; d=h['change'] or {}
    summary=[['Source',h['source'],None,None],['Current period',str(h['ranges'].get('current',h['labels'][:1])),None,None],['Baseline period',str(h['ranges'].get('previous',h['labels'][1:])),None,None],['Clicks',c['clicks'],p.get('clicks'),d.get('click_delta')],['Impressions',c['impressions'],p.get('impressions'),d.get('impression_delta')],['CTR',c['ctr'],p.get('ctr'),d.get('ctr_pp')],['Average position',c['position'],p.get('position'),d.get('position_delta')],['Click change %',d.get('click_change'),None,None],['Impression effect (clicks)',d.get('visibility_effect'),None,None],['CTR effect (clicks)',d.get('ctr_effect'),None,None],['Actionable page tasks',len(a['tasks']),None,None]]
    s=sheet('Executive dashboard',['Metric','Current / value','Baseline','Change (CTR in pp)'],summary,[34,65,26,25])
    for cell in ('B7','C7','B9'): s[cell].number_format='0.0%'
    for cell in ('B8','C8','D8','D7'): s[cell].number_format='0.00'
    # Executive branding and navigation; preserve metric formatting during insertion.
    s.insert_rows(1, 3)
    s.freeze_panes='A5'; s.auto_filter.ref=f'A4:D{4+len(summary)}'
    s.merge_cells('A1:D1'); s['A1']='SEO Traffic Drop Analysis, Recovery & Growth Auditor'
    s['A1'].fill=PatternFill('solid',fgColor=NAVY); s['A1'].font=Font(color='FFFFFF',bold=True,size=16)
    s['A1'].alignment=Alignment(vertical='center',wrap_text=True); s.row_dimensions[1].height=32
    s.merge_cells('A2:D2'); s['A2']='Developed by Ahmad Mohee, for support email ahmadmohee@gmail.com'
    s['A2'].fill=PatternFill('solid',fgColor=BLUE); s['A2'].font=Font(color=NAVY,italic=True,size=11)
    s['A2'].alignment=Alignment(vertical='center',wrap_text=True); s.row_dimensions[2].height=24
    s.row_dimensions[3].height=10; s.row_dimensions[4].height=30
    for r in range(5,5+len(summary)): s.row_dimensions[r].height=31
    r=6+len(summary)
    def guide(text, heading=False):
        nonlocal r
        s.merge_cells(start_row=r,start_column=1,end_row=r,end_column=4)
        cell=s.cell(r,1,text)
        cell.fill=PatternFill('solid',fgColor=NAVY if heading else BLUE if r%2==0 else 'FFFFFF')
        cell.font=Font(color='FFFFFF' if heading else NAVY,bold=heading,size=11)
        cell.alignment=Alignment(vertical='center',wrap_text=True)
        s.row_dimensions[r].height=24 if heading else 32
        r+=1
    guide('HOW TO USE THIS FILE',True)
    guide('1. Executive dashboard — Review the source, comparison periods, click changes and impression/CTR effects. Check Data quality for any incomplete or inconsistent export coverage.')
    guide('2. Pages, Queries and available dimension tabs — Compare losses and gains, identify affected URLs or search terms, and examine ranking and CTR signals. Separate dimensions are not additive.')
    guide('3. CTR opportunities and Striking distance — Review high-visibility opportunities. Scenario clicks are illustrative estimates, not forecasts.')
    guide('4. Action plan — Prioritize P1 tasks, assign owners, follow suggested windows and update the Status field. Track success measures after implementation.')
    guide('5. Data quality — Read methodological caveats before drawing conclusions. Google updates and GA4 business value are available only when the corresponding evidence is provided or retrieved.')
    r+=1
    guide('ABOUT THE PLUGIN',True)
    guide('Analyze one Google Search Console export to identify organic traffic declines, ranking and CTR signals, and recovery and growth opportunities.')
    guide('Generate a prioritized SEO implementation worklist. Optional GA4 data supports business-value analysis; official Google update dates provide temporal context where available.')
    guide('No paid SEO API or Google account credentials required. Findings are evidence and hypotheses, not confirmed causal explanations or guaranteed gains.')
    if a['chart']:
        ch=sheet('Daily trend',['Current date','Current clicks','Current impressions','Baseline date','Baseline clicks','Baseline impressions'],[[r['current'].get('date') if r['current'] else None,r['current']['clicks'] if r['current'] else None,r['current']['impressions'] if r['current'] else None,r['previous'].get('date') if r['previous'] else None,r['previous']['clicks'] if r['previous'] else None,r['previous']['impressions'] if r['previous'] else None] for r in a['chart']])
        chart=LineChart(); chart.title='Clicks by relative chart row'; chart.y_axis.title='Clicks'; chart.x_axis.title='Relative period row'; chart.add_data(Reference(ch,min_col=2,min_row=1,max_row=ch.max_row),titles_from_data=True)
        if p: chart.add_data(Reference(ch,min_col=5,min_row=1,max_row=ch.max_row),titles_from_data=True)
        chart.width=24; chart.height=10; s.add_chart(chart,f'A{r+1}')
    def metricrow(r):
        c=r['current']; p=r['previous'] or {}; d=r['change'] or {}
        return [r['key'],c['clicks'],p.get('clicks'),d.get('click_delta'),d.get('click_change'),c['impressions'],p.get('impressions'),c['ctr'],p.get('ctr'),d.get('ctr_pp'),c['position'],p.get('position'),d.get('position_delta'),r.get('signal'),r.get('action')]
    headers=['Dimension value','Current clicks','Baseline clicks','Click delta','Click change %','Current impressions','Baseline impressions','Current CTR','Baseline CTR','CTR delta (pp)','Current position','Baseline position','Position delta','Observed signal','Recommended action']
    for kind,rr in a['dimensions'].items():
        ss=sheet({'page':'Pages','query':'Queries','country':'Countries','device':'Devices','appearance':'Search appearance'}[kind],headers,[metricrow(r) for r in rr],[65,17,17,15,16,20,20,16,16,17,18,18,17,35,75],pct=(5,8,9),decimals=(10,11,12,13))
        if ss.max_row>1: ss.conditional_formatting.add(f'D2:D{ss.max_row}',ColorScaleRule(start_type='min',start_color='F3B7B7',mid_type='num',mid_value=0,mid_color='FFFFFF',end_type='max',end_color='B2DDC2'))
    if a['folders']: sheet('Site sections',headers[:13],[metricrow(r)[:13] for r in a['folders']],[45],pct=(5,8,9),decimals=(10,11,12,13))
    for title,typ in [('CTR opportunities','CTR peer scenario'),('Striking distance','Striking distance')]:
        oo=[r for r in a['opportunities'] if r['type']==typ]; oo.sort(key=lambda r:(r.get('incremental_clicks',0),r['impressions']),reverse=True)
        sheet(title,['Dimension','Page or query','Impressions','Position','Current CTR','Peer median CTR','Peer count','Scenario clicks','Action'],[[r['dimension'],r['key'],r['impressions'],r['position'],r['current_ctr'],r.get('peer_ctr'),r.get('peer_count'),r.get('incremental_clicks'),r['action']] for r in oo],[17,65,18,16,16,18,15,18,75],pct=(5,6),decimals=(4,))
    tkeys=['priority','url','observed_clicks_lost','scenario_clicks','signal','action','owner','measure','window']
    th=['Priority','URL','Observed clicks lost','Scenario clicks','Signal','Action','Owner','Success measure','Window']
    if 'ga4' in a: tkeys+=['current_ga4_revenue','current_ga4_key_events']; th+=['Current GA4 revenue','Current GA4 key events']
    from openpyxl.worksheet.datavalidation import DataValidation
    work=sheet('Action plan',th+['Status'],[[t.get(k) for k in tkeys]+['Open'] for t in a['tasks']],[14,65,20,18,32,76,22,50,22]+([22,22] if 'ga4' in a else [])+[18],money=(10,) if 'ga4' in a else ())
    status=DataValidation(type='list',formula1='"Open,In progress,Done,Deferred"'); work.add_data_validation(status); status.add(f'{get_column_letter(len(th)+1)}2:{get_column_letter(len(th)+1)}{max(2,work.max_row)}')
    if 'ga4' in a: sheet('GA4 business value',['URL','Clicks lost','Current clicks','Current sessions','Current key events','Current revenue','Revenue per session'],[[r[k] for k in ('url','clicks_lost','current_clicks','sessions','key_events','revenue','revenue_per_session')] for r in a['ga4']],[65,18,18,20,20,20,22],money=(6,7))
    if a.get('updates'): sheet('Google updates',['Incident','Start','End','Temporal overlap only','Source'],[[r.get(k) for k in ('title','start','end','overlap','url')] for r in a['updates']],[55,18,18,32,65])
    sheet('Data quality',['Warning / method'],[[x] for x in a['warnings']]+[['CTR scenario: median of at least five other rows in same position band, each with at least 100 impressions. Not a forecast; no device/brand adjustment.'],['Click decomposition: impression delta × mean CTR, plus CTR delta × mean impressions; effects reconcile to observed click change when both periods have impressions. This is arithmetic, not causal attribution.'],['Priority P1: ≥100 observed clicks lost; P2: ≥25 lost or ≥50 modeled CTR clicks; P3: other actionable items. Thresholds are heuristics.'],['Google Search Console filter metadata: '+str(a['filters'])[:5000]]],[115])
    w.save(path)
