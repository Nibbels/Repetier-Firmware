#!/usr/bin/env python3
"""Read historical M3939 zip (read only); preserve signed reported digits, do not infer delivered flow."""
import argparse,csv,hashlib,io,json,math,re,statistics as st,zipfile,xml.etree.ElementTree as ET
from pathlib import Path
NS={'s':'http://schemas.openxmlformats.org/spreadsheetml/2006/main','c':'http://schemas.openxmlformats.org/drawingml/2006/chart'}

def workbook(z,name):
    with zipfile.ZipFile(io.BytesIO(z.read(name))) as w:
        ss=ET.fromstring(w.read('xl/sharedStrings.xml'))
        strings=[''.join(t.text or '' for t in s.findall('.//s:t',NS)) for s in ss.findall('s:si',NS)]
        rows={}
        for row in ET.fromstring(w.read('xl/worksheets/sheet1.xml')).findall('.//s:row',NS):
            v={}
            for cell in row.findall('s:c',NS):
                x=cell.find('s:v',NS)
                if x is not None:v[re.match('[A-Z]+',cell.attrib['r'])[0]]=strings[int(x.text)] if cell.attrib.get('t')=='s' else x.text
            rows[int(row.attrib['r'])]=v
        charts=[ET.fromstring(w.read(n)) for n in w.namelist() if re.fullmatch(r'xl/charts/chart\d+\.xml',n)]
    return rows,charts

def num(s):return float(s.strip().replace(',','.'))
def timestamp(s):
    m=re.match(r'(\d+):(\d\d):(\d\d)[.,](\d{3}):\s*(.*)',s)
    if m:return int(m[1])*3600+int(m[2])*60+int(m[3])+int(m[4])/1000,m[5]
    return None,s

def analyze(path,out):
    runs=[]; timing=[]
    with zipfile.ZipFile(path) as z:
        def add(source,label,pts):
            if not pts:return
            if len(pts)<2:raise ValueError((source,label,pts))
            key=tuple((round(p['v'],5),p['force']) for p in pts)
            if any(key==r['key'] for r in runs):
                r=next(r for r in runs if key==r['key']);r['aliases'].append(source+' '+label);return
            runs.append(dict(id=f'R{len(runs)+1:02}',source=source,label=label,points=pts,key=key,aliases=[]))
            timing.extend(b['t']-a['t'] for a,b in zip(pts,pts[1:]) if a['t'] is not None and b['t'] is not None and 0<b['t']-a['t']<10)
        for name in z.namelist():
            if not name.endswith('.csv'):continue
            pts=[];label='';temp=None;idx=0
            for line in z.read(name).decode('utf-8-sig',errors='replace').splitlines():
                parts=line.split(';');t,first=timestamp(parts[0].strip()); vals=[x.strip() for x in parts]
                m=re.fullmatch(r'(\d+)\s*[^\d;]*°?C\s*',first)
                if m:
                    if pts:add(name,label,pts);pts=[]
                    temp=int(m[1]);label=f'{temp} C';continue
                if 'CSV-Logfile:START' in first or 'Extruder Temperature' in first:
                    if pts:add(name,label,pts);pts=[]
                    idx+=1;label=f'run {idx}';continue
                if 'CSV-Logfile:ENDE' in first:
                    if pts:add(name,label,pts);pts=[]
                    continue
                if t is None:continue
                try:
                    if 'e [mm/s]=' in first:
                        v=num(vals[1]);f=int(num(vals[3] if 'digits' in vals[2] else vals[2])); actual=None; corrected=None
                    elif name in ['228test.csv','4.csv'] and not first:
                        actual=num(vals[1]);v=num(vals[2]);f=int(num(vals[3]));corrected=int(num(vals[4])) if len(vals)>4 and vals[4] else None
                    elif name=='abs.csv':
                        actual=num(first);v=num(vals[1]);f=int(num(vals[2]));corrected=int(num(vals[3]))
                    else:continue
                except (ValueError,IndexError):continue
                if pts and v<=pts[-1]['v']:
                    add(name,label,pts);pts=[];idx+=1;label=f'run {idx}'
                pts.append(dict(v=v,force=f,t=t,temp_actual=actual,temp_label=temp,corrected=corrected))
            add(name,label,pts)
        csv_count=len(runs);csv_points=sum(len(r['points']) for r in runs)
        # 228 chart labels are explicit. Independently validate cached data against source cells.
        rows,charts=workbook(z,'228test.xlsx');stand=[]
        for ser in charts[0].findall('.//c:ser',NS):
            title=ser.find('c:tx/c:v',NS).text
            refs=[ser.find(f'c:{a}//c:f',NS).text for a in ('xVal','yVal')]
            m=re.search(r'\$C\$(\d+):\$C\$(\d+)',refs[0]);lo,hi=map(int,m.groups())
            cached_x=[float(a.text) for a in ser.findall('c:xVal//c:pt/c:v',NS)];cached_y=[int(float(a.text)) for a in ser.findall('c:yVal//c:pt/c:v',NS)]
            pts=[]
            for i in range(lo,hi+1):
                v=rows[i];t,_=timestamp(v['A']);pts.append(dict(v=float(v['C']),force=int(float(v['D'])),t=t,temp_actual=float(v['B']),temp_label=228,corrected=int(float(v['E'])) if v.get('E') else None))
            assert cached_x==[p['v'] for p in pts] and cached_y==[p['force'] for p in pts]
            add('228test.xlsx',title,pts);stand.append((title,pts))
        for name in ['test_abs_esun230 x3.xlsx','test_abs_esun.xlsx','test_abs_esun_2.xlsx','test_abs_esun_parabeln.xlsx','test_asa_x.xlsx']:
            rows,_=workbook(z,name);pts=[];temp=None;idx=1;label='run 1'
            for i,v in rows.items():
                t,first=timestamp(v.get('A',''));m=re.fullmatch(r'(\d+)\s*[^\d;]*°?C\s*',first)
                if m:
                    add(name,label,pts);pts=[];temp=int(m[1]);label=f'{temp} C';continue
                if t is None or 'e [mm/s]=' not in first:continue
                try:vel=float(v['B']);force=int(float(v['D'] if 'D'in v else v['C']))
                except (ValueError,KeyError):continue
                if pts and vel<=pts[-1]['v']:
                    add(name,label,pts);pts=[];idx+=1;label=f'run {idx}'
                pts.append(dict(v=vel,force=force,t=t,temp_actual=None,temp_label=temp,corrected=None))
            add(name,label,pts)
        # Spreadsheet copies can retain the startup prefix removed from a CSV.
        # Merge only exact contiguous contained sequences with matching timestamps,
        # speed, and digits; preserve all source aliases. No fuzzy deduplication.
        def identity(p):return (p['t'],round(p['v'],5),p['force'])
        merged=[]
        for r in runs:
            if r in merged:continue
            a=[identity(p) for p in r['points']]
            for other in runs:
                if other is r or other in merged or len(other['points'])<=len(a):continue
                b=[identity(p) for p in other['points']]
                if None not in [p[0] for p in a] and any(b[i:i+len(a)]==a for i in range(len(b)-len(a)+1)):
                    r['points']=other['points'];r['key']=other['key'];r['aliases'] += [other['source']+' '+other['label']]+other['aliases'];merged.append(other)
                    break
        runs=[r for r in runs if r not in merged]
        for i,r in enumerate(runs,1):r['id']=f'R{i:02}'
        timing=[b['t']-a['t'] for r in runs for a,b in zip(r['points'],r['points'][1:]) if a['t'] is not None and b['t'] is not None and 0<b['t']-a['t']<10]
        def value(p,v):return next(x['force'] for x in p if math.isclose(x['v'],v,abs_tol=1e-6))
        def compact(p,start,end,step):
            seg=[x for x in p if start-1e-6<=x['v']<=end+1e-6]; knots=[x for x in seg if abs((x['v']-start)/step-round((x['v']-start)/step))<1e-6]
            errs=[]
            for a,b in zip(knots,knots[1:]):
                errs.extend(abs(x['force']-(a['force']+(b['force']-a['force'])*(x['v']-a['v'])/(b['v']-a['v']))) for x in seg if a['v']+1e-6<x['v']<b['v']-1e-6)
            return errs
        stand_results=[]
        for name,p in stand:
            i=max((i for i,x in enumerate(p) if x['v']<=.9),key=lambda i:p[i]['force']);j=min((j for j in range(i+1,len(p)) if p[j]['v']<=1.3),key=lambda j:p[j]['force'])
            stand_results.append(dict(label=name,early_peak_v=p[i]['v'],early_peak_force=p[i]['force'],subsequent_min_v=p[j]['v'],subsequent_min_force=p[j]['force'],drop=p[i]['force']-p[j]['force'],nominal_e_mm_to_min=round(4*sum(x['v'] for x in p[:j+1]),2),nominal_seconds_to_min=4*(j+1)))
        spread=[dict(v=v,min=min(value(p,v) for _,p in stand),max=max(value(p,v) for _,p in stand)) for v in [.05,.1,.2,.3,.5,.75,1,1.25,1.5,2,2.5]]
        sparse=[]
        for step in [.25,.5,.75]:
            for lo,hi in [(0.05,2.55),(1,2.5)]:
                errors=[x for _,p in stand for x in compact(p,lo,hi,step)];sparse.append(dict(start=lo,end=hi,spacing=step,n=len(errors),mae=round(st.mean(errors),2),max=round(max(errors),2)))
        matched=[]
        for temp in [230,240,250,255,260]:
            a=next((r for r in runs if r['source']=='test_abs_esun_2.csv' and r['points'][0]['temp_label']==temp),None);b=next((r for r in runs if r['source']=='test_abs_esun_nozzle_clogged.csv' and r['points'][0]['temp_label']==temp),None)
            if not a or not b:continue
            vs=sorted(set(x['v'] for x in a['points'])&set(x['v'] for x in b['points']));d=[value(b['points'],v)-value(a['points'],v) for v in vs if v>=1]
            matched.append(dict(temp_label=temp,at_1mm_s=[value(a['points'],1),value(b['points'],1)],at_2mm_s=[value(a['points'],2),value(b['points'],2)],n_common_ge_1=len(d),mean_labelled_clog_minus_comparison=round(st.mean(d),2),range=[min(d),max(d)]))
        summary=dict(archive_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),csv_runs=csv_count,csv_points=csv_points,total_runs=len(runs),total_points=sum(len(r['points']) for r in runs),median_sample_interval_s=round(st.median(timing),3),standstill=stand_results,spread=spread,sparse=sparse,matched_labelled_clog=matched,inventory=[{k:v for k,v in r.items() if k not in ('points','key')}|{'n':len(r['points']),'v_min':r['points'][0]['v'],'v_max':r['points'][-1]['v'],'temp_label':r['points'][0]['temp_label']} for r in runs])
    out.mkdir(parents=True,exist_ok=True)
    (out/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')
    with (out/'historical_vf_clean.csv').open('w',newline='',encoding='utf-8') as f:
        w=csv.writer(f);w.writerow(['run','source','label','E_mm_s','digits_reported','actual_temperature_C','nominal_temperature_label_C','digits_minus_idle_reported','time_s_since_midnight'])
        for r in runs:
            for p in r['points']:w.writerow([r['id'],r['source'],r['label'],p['v'],p['force'],p['temp_actual'],p['temp_label'],p['corrected'],p['t']])
    print(json.dumps({k:v for k,v in summary.items() if k!='inventory'},ensure_ascii=False,indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('archive',type=Path);p.add_argument('output',type=Path);a=p.parse_args();analyze(a.archive,a.output)
