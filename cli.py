import argparse
from pathlib import Path
from audit import load_gsc, analyze, add_ga4
from report import write_report
p=argparse.ArgumentParser(); p.add_argument('gsc'); p.add_argument('-o','--output',default='audit.xlsx'); p.add_argument('--ga4'); p.add_argument('--origin'); p.add_argument('--confirm-ga4-aligned',action='store_true'); args=p.parse_args()
a=analyze(load_gsc(Path(args.gsc).read_bytes()))
if args.ga4:
    if not args.origin or not args.confirm_ga4_aligned: p.error('GA4 requires --origin and --confirm-ga4-aligned.')
    add_ga4(a,Path(args.ga4).read_bytes(),args.origin)
write_report(a,args.output)
print('Report:',args.output,'\nHeadline:',a['headline'],'\nTasks:',len(a['tasks']))
