import io,csv,zipfile,unittest,tempfile
from pathlib import Path
from audit import load_gsc,analyze,add_ga4,AuditError,changes
from report import write_report
from network import status_updates,fetch
from openpyxl import load_workbook, Workbook

def fixture():
    pages=[['Top pages','Last 28 days Clicks','Previous 28 days Clicks','Last 28 days Impressions','Previous 28 days Impressions','Last 28 days CTR','Previous 28 days CTR','Last 28 days Position','Previous 28 days Position']]
    pages.append(['https://example.com/lost',100,300,2000,3000,'5%','10%',8,4])
    pages.append(['https://example.com/low-ctr',10,20,1000,1000,'1%','2%',8,8])
    for n in range(6): pages.append([f'https://example.com/blog/{n}',50,40,1000,1000,'5%','4%',8,8])
    chart=[['Last 28 days Date','Last 28 days Clicks','Last 28 days Impressions','Last 28 days Position','Previous 28 days Date','Previous 28 days Clicks','Previous 28 days Impressions','Previous 28 days Position'],['2026-11-01',200,4000,6,'2026-10-04',400,5000,4],['2026-11-02',210,4200,6,'2026-10-05',410,5000,4]]
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED) as z:
        for name,rr in [('Pages',pages),('Chart',chart),('Filters',[['Filter','Value'],['Date','Last 28 days Compare to previous period'],['Search type','Web']])]:
            s=io.StringIO(); csv.writer(s).writerows(rr); z.writestr(name+'.csv',s.getvalue())
    return buf.getvalue()
class Tests(unittest.TestCase):
    def test_compare(self):
        a=analyze(load_gsc(fixture())); h=a['headline']; self.assertEqual(h['current']['clicks'],410); self.assertEqual(h['previous']['clicks'],810); self.assertEqual(h['change']['click_delta'],-400)
        self.assertAlmostEqual(h['change']['ctr_effect']+h['change']['visibility_effect'],-400)
        self.assertEqual(a['tasks'][0]['url'],'https://example.com/lost'); self.assertEqual(a['tasks'][0]['priority'],'P1')
        self.assertTrue(any(o.get('incremental_clicks')==40 and o['key'].endswith('/low-ctr') for o in a['opportunities']))
    def test_single(self):
        a=analyze(load_gsc(b'Top pages,Clicks,Impressions,CTR,Position\nhttps://example.com/a,10,100,10%,8\n')); self.assertIsNone(a['headline']['change']); self.assertTrue(a['opportunities'])
    def test_ga4(self):
        a=analyze(load_gsc(fixture())); add_ga4(a,b'# GA4\nLanding page,Sessions,Key events,Total revenue\n/lost,90,4,400\n','https://example.com'); self.assertEqual(a['ga4'][0]['revenue'],400); self.assertEqual(a['tasks'][0]['current_ga4_revenue'],400)
    def test_workbook(self):
        a=analyze(load_gsc(fixture()))
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'audit.xlsx'; write_report(a,path); w=load_workbook(path); self.assertIn('Action plan',w.sheetnames); self.assertEqual(w['Executive dashboard']['B8'].value,410); self.assertEqual(w['Executive dashboard']['D8'].value,-400); w.close()
    def test_xlsx(self):
        w=Workbook(); s=w.active; s.title='Pages'; s.append(['Top pages','Clicks','Impressions','CTR','Position']); s.append(['https://example.com/a',10,100,.1,8]); b=io.BytesIO(); w.save(b); self.assertEqual(analyze(load_gsc(b.getvalue()))['headline']['current']['clicks'],10)
    def test_invalid(self):
        for blob in [b'not,a,gsc,export',b'Top pages,Clicks,Impressions\nhttps://example.com/,100,10\n',b'Top pages,Mobile Clicks,Desktop Clicks,Mobile Impressions,Desktop Impressions\nhttps://example.com/,10,10,100,100\n']:
            with self.assertRaises(AuditError): analyze(load_gsc(blob))
    def test_no_ssrf(self):
        for u in ['http://files.oaiusercontent.com/x','https://127.0.0.1/x','https://files.oaiusercontent.com.evil.test/x','https://files.oaiusercontent.com@evil.test/x']:
            with self.assertRaises(AuditError): fetch(u)
    def test_unconfigured_host_diagnostic(self):
        with self.assertRaises(AuditError) as cm:
            fetch('https://unapproved.invalid/secret-path?sig=private-token')
        self.assertIn('Rejected hostname: unapproved.invalid', str(cm.exception))
        self.assertNotIn('secret-path', str(cm.exception))
        self.assertNotIn('private-token', str(cm.exception))
    def test_executive_branding(self):
        a=analyze(load_gsc(fixture()))
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'audit.xlsx'; write_report(a,path); w=load_workbook(path)
            s=w['Executive dashboard']; self.assertEqual(s['A1'].value,'SEO Traffic Drop Analysis, Recovery & Growth Auditor')
            self.assertEqual(s['A2'].value,'Developed by Ahmad Mohee, for support email ahmadmohee@gmail.com')
            self.assertEqual(s['B8'].number_format,'#,##0')
            self.assertEqual(s['B10'].number_format,'0.0%')
            self.assertIn('HOW TO USE THIS FILE',[c.value for c in s['A']]); self.assertIn('ABOUT THE PLUGIN',[c.value for c in s['A']]); w.close()
    def test_update(self):
        a=analyze(load_gsc(fixture())); u=status_updates(a,[{'service_name':'Ranking','begin':'2026-11-01T12:00:00Z','end':'2026-11-02T12:00:00Z','external_desc':'Example update','updates':[]}]); self.assertEqual(u[0]['overlap'],'current')
    def test_formula_injection(self):
        a=analyze(load_gsc(b'Top queries,Clicks,Impressions,Position\n=1+1,5,100,8\n'))
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'a.xlsx'; write_report(a,path); w=load_workbook(path); self.assertNotEqual(w['Queries']['A2'].data_type,'f'); w.close()
    def test_zero(self):
        a=analyze(load_gsc(b'Top pages,Current Clicks,Previous Clicks,Current Impressions,Previous Impressions,Current Position,Previous Position\nhttps://example.com/a,0,50,0,1000,,5\n')); self.assertEqual(a['dimensions']['page'][0]['signal'],'Visibility disappeared'); self.assertIsNone(a['headline']['change']['ctr_effect'])
if __name__=='__main__': unittest.main()
