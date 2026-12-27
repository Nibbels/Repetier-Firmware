"""One-step startup policy test. Host projections use the original #2995 sources."""
from bisect import bisect_right
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
from zipfile import ZipFile

import solo_booking as book
import solo_endpoint_print_check as printed
from solo_first_routes import CASES, packets, units


def host(root,archive,inputs):
    # Check source identity before running the production adapter.
    assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip()==book.SHA
    assert not subprocess.check_output(['git','status','--porcelain','--','tests','Repetier'],cwd=root)
    with archive.open('rb') as f:
        assert hashlib.file_digest(f,'sha256').hexdigest()==book.DIGEST
    with ZipFile(archive) as z:
        info=json.loads(z.read('summary.json'))
        assert info['sha']==book.SHA and not info['failures'] and info['host_requested']
        assert hashlib.sha256(z.read(book.BOARD+'/build/Repetier.ino.elf')).hexdigest()==book.ELF
        for source in ('HAL.cpp','ExtrusionOutput.h','PhysicalEClock.h'):
            marker,data=z.read(book.BOARD+'/build/sketch/'+source).split(b'\n',1)
            assert marker.startswith(b'#line 1 "') and data==(root/'Repetier'/source).read_bytes()
    tests=root/'tests'
    adapter=tests/'e-clock-owner.py'
    assert hashlib.sha256(adapter.read_bytes()).hexdigest()=='02648145c32951c2e37131db22fd3e6b824f245d7a13f8e5e3769308636c9466'
    assert hashlib.sha256((tests/'e-clock-timer.h').read_bytes()).hexdigest()=='cd59958db3a949687a3b8378d29a54f8cac8b7fec759ec457d495cbc88750089'
    code=runpy.run_path(str(adapter))['cpp']
    prefix,marker,_=code.partition('// Exhaust the relative old OCR')
    assert marker and 'void ExtrusionOutput::serviceTimerCompare()' in prefix
    fixture=Path(__file__).with_suffix('.inc').read_text()
    header=(root/'Repetier/ExtrusionOutput.h').read_text()
    key='return !advanceEnabled_ || pending >= 2'
    assert header.count(key)==1
    results=[]
    for early in (0,1):
        with tempfile.TemporaryDirectory() as tmp:
            src=Path(tmp)/'first.cpp'
            exe=src.with_suffix('')
            local=header.replace(key,'return !direction_ || !advanceEnabled_ || pending >= 2') if early else header
            src.with_name('ExtrusionOutput.h').write_text(local)
            src.write_text(prefix+fixture)
            subprocess.run([os.environ.get('CXX','c++'),'-std=c++11','-O2','-Wall','-Wextra','-Werror',
                            '-fsanitize=undefined','-fno-sanitize-recover=all',
                            '-I',str(root/'Repetier'),'-I',str(tests),str(src),'-o',str(exe)],check=True)
            out=subprocess.check_output([str(exe),str(early)],text=True,input='\n'.join(inputs)+'\n',timeout=120)
            rows=[]
            for row in out.splitlines():
                tag,pulses,total,target,edges=row.split()
                assert tag=='CASE'
                signs=edges.replace('.','')
                assert len(signs)==int(total) and signs.count('+')-signs.count('-')==int(target)
                rows.append((int(pulses),int(total),int(target),signs))
            assert len(rows)==len(inputs)
            results.append(rows)
    return list(zip(*results,strict=True))


def wire(d,name):
    text=[s for _,s in d['sender']]
    assert text==['G28\n',printed.ASCII[1].replace('X35 E0.5','X9.4')+'N14 M110*22\n']
    w=[[t+i*640,v] for t,s in d['sender'] for i,v in enumerate(s.encode())]
    assert len(w)==68 and not any(s in d['tx'] for s in ('Error:', 'Resend', 'Skip'))
    acks=d['acknowledgements']
    for i,((n,t,end),(ack,done),data) in enumerate(zip(d['packets'],acks,packets(name),strict=True)):
        assert n==ack==i+15 and end==t+640*len(data)<done
        ready=acks[i-5][1]+640 if i>=5 else d['eLog']['begin'][0]+10000
        assert t==max(w[-1][0],ready) and d['tx'].count('ok '+str(n)+'\r\n')==1
        assert data[-2]==sum(data[:-2])%255
        assert data[-1]==sum((len(data)-2-j)*v for j,v in enumerate(data[:-2]))%255
        w.extend([t+(j+1)*640,v] for j,v in enumerate(data))
    return printed.base.audit_wire(d,w)


def route(d,name,targets,signs):
    assert d['case']==name and d['adc13']==107 and d['adcLost']==0
    age=wire(d,name)
    printed.base.clocks(d)
    et,net,width=printed.motor(d)
    assert width==(31 if et else None)
    cmd=d['commands']
    assert len(cmd)==10+len(targets) and all(t<u for t,u in zip(cmd,cmd[1:]))
    x,times,positions=[],[],[[36,28,40]]
    high=[None]*3
    for t,a,s,r,_,n in d['pulses']:
        assert 0<=a<3 and (not times or t>times[-1]) and n==bisect_right(cmd,t)
        assert (high[a] is None)==r
        pos=positions[-1].copy()
        if r:
            high[a]=s
            pos[a]+=1 if s else -1
            if t>cmd[7]:
                assert s and not a
                x.append(t)
        else:
            assert high[a]==s
            high[a]=None
        positions.append(pos)
        times.append(t)
    assert high==[None]*3
    for i,(t,row) in enumerate(zip(cmd,d['checkpoints'],strict=True)):
        j=bisect_right(et,t)
        assert row==[i+1,t,*positions[bisect_right(times,t)],net[j],j]
    assert d['checkpoints'][7][2:]==[1432,0,256,0,0]
    assert d['checkpoints'][-2][2:]==[1432+len(x),0,256,targets[-1],len(et)]
    # Raster from G1 endpoints. Check each low byte against its own X invocation.
    indices=[]
    for i,(a,b) in enumerate(zip([0]+targets,targets)):
        stop=round((9.4+(i+1)/5)*152.38)-1432
        start=round((9.4+i/5)*152.38)-1432
        assert stop-start in (30,31) and 1<=abs(b-a)<=2
        indices.extend(start+j*(stop-start)//abs(b-a) for j in range(abs(b-a)))
    assert stop==len(x)
    log=d['eLog']
    assert log['begin'][1:]==['0000000000240000002400000000000104','00'*8,5,0,128]
    assert log['end'][1][:8]=='00'*4 and log['end'][2:4]==['00'*8,5]
    assert not any(v for t,pc,v,*_ in log['entries'] if pc==0x2ee78)
    assert not any(v for t,pc,a,v,*_ in log['writes'] if 0x7da<=a<0x7e2)
    drain=[t for t,pc,*_ in log['entries'] if pc==0x2eeb0]
    assert cmd[-3]<x[-1]<drain[0]<=drain[-1]<cmd[-2]
    switches=[r for r in log['writes'] if r[1]==0x2eed0]
    assert switches==[[t+36,0x2eed0,0xa43,int(net[bisect_right(et,t)]!=targets[-1]),0,0] for t in drain]
    base=[t for t,pc,*_ in log['writes'] if pc==0x2d454]
    gap=min(u-t for t,u in zip(base,base[1:]+drain[:1],strict=True))
    assert gap>=403695
    rows=d['rows']['17']
    starts=[s for _,s,_ in rows]
    changes=[]
    for t,j,c in zip(base,indices,signs,strict=True):
        k=bisect_right(starts,t)-1
        assert k>=0 and bisect_right(x,t)==j and starts[k]<t<x[j]<rows[k][2]
        changes.append((t,0x2d454,17,1 if c=='+' else -1))
    steps=d['extruder'][::2]
    changes.extend((t+4,0xda4a,21,-s) for t,s,r,n in steps)
    actual=[row for row in log['writes'] if row[2] in (0xa35,0xa36)]
    p=0
    expected=[]
    for t,pc,k,delta in sorted(changes):
        p+=delta
        expected.extend([[t-2,pc-(4 if k==17 else 2),0xa36,(p>>8)&255,0,k],
                         [t,pc,0xa35,p&255,0,k]])
    assert p==0 and expected==actual
    dirs=[r for r in log['writes'] if r[2]==0xa42]
    if steps:
        start=base[1] if abs(targets[-1])==31 else drain[0]
        assert start<d['rows']['21'][0][1] and d['rows']['21'][-1][-1]<cmd[-2]
        assert len(dirs)==1 and dirs[0][1:]==[0xdad8,0xa42,steps[0][1]&255,0,21]
        assert start<dirs[0][0]<=et[0]-40*64
    else:
        assert not dirs
    # Compare pre-drain, final, direction and every pulse with the host model.
    if name in ('positive','negative'):
        assert base[1]<et[0]<et[2]<base[2] and et[-1]<x[-1]
    elif name=='cancel':
        assert not et and not d['rows']['21']
    else:
        assert len(et)==2 and drain[0]<et[0]<et[-1]<drain[-1]
    before=sum(t<drain[0] for t,*_ in steps)
    edges=''.join('+' if s>0 else '-' for t,s,r,n in steps)
    print(name,len(d['reads']),age,'X',len(x),'base',len(base),'gap',gap,'drain',drain,
          'first STEP relative to drain',et[0]-drain[0] if et else None)
    return before,len(steps),d['finalE'],edges


def opening(d,ms):
    assert d['ms']==ms
    printed.wire(d,True,pause=16000*ms)
    et,_,_=printed.motor(d)
    x=[t for t,a,s,r,*_ in d['pulses'] if t>d['commands'][7] and a==0 and r and not s]
    assert len(x)==1402
    log=d['eLog']
    bases=[t for t,pc,*_ in log['writes'] if pc==0x2d454 and t<x[-1]]
    assert not any(v for t,pc,v,*_ in log['entries'] if pc==0x2ee78 and t<x[-1])
    pulses=[t for t in et[::2] if t<x[-1]]
    assert all(s==1 for t,s,r,n in d['extruder'] if t<x[-1])
    assert [bisect_right(x,t) for t in bases]==[0,350,701,1051]
    assert [bisect_right(x,t) for t in pulses]==[353,354,702,1051]
    assert pulses[0]-bases[0]==1093344
    # Physical E minus a linearly interpolated 3.5 or 4 steps, after every edge.
    errors=[(0,0)]
    m=j=0
    for t,dx,dm in sorted([(t,1,0) for t in x]+[(t,0,1) for t in pulses]):
        j+=dx
        m+=dm
        errors.append((2804*m-7*j,1402*m-4*j))
    limits=[(min(v),max(v)) for v in zip(*errors)]
    assert limits==[(-2471,3859),(-1412,1404)]
    print(ms,'ms pause, N15 errors',limits)


def negatives(d,name,u,signs):
    log=d['eLog']
    checks=[
        (d['reads'][103],2),
        (d['acknowledgements'][6],0),
        (d['checkpoints'][-2],5),
        (next(r for r in log['writes'] if r[1]==0x2d454),3),
        (next(r for r in log['entries'] if r[1]==0x2ee78),2),
        (next(r for r in log['entries'] if r[1]==0x2eeb0),1),
        (next(r for r in log['writes'] if r[2]==0xa42),3),
        (d['extruder'][0],1),
    ]
    for row,i in checks:
        row[i]+=1
        try:
            route(d,name,u,signs)
        except AssertionError:
            pass
        else:
            raise AssertionError((row,i))
        finally:
            row[i]-=1
    print(len(checks),'negative controls rejected')


def main():
    if not __debug__ or len(sys.argv)!=8:
        raise SystemExit('Supply CURRENT ZIP2995 first-folder watch-{0,200,275,500}.json')
    root,archive,folder,*watches=(Path(x).resolve() for x in sys.argv[1:])
    for ms,path in zip((0,200,275,500),watches,strict=True):
        opening(json.loads(path.read_text()),ms)
    paths=[]
    actual=[]
    for name in CASES:
        d=json.loads((folder/(name+'.json')).read_text())
        u=units(name)
        signs=''.join(('+' if b>a else '-')*abs(b-a) for a,b in zip([0]+u,u))
        paths.append(signs)
        actual.append(route(d,name,u,signs))
        if name=='alternating':
            negatives(d,name,u,signs)
    rows=host(root,archive,paths)
    for name,seq,avr,(current,early) in zip(CASES,paths,actual,rows,strict=True):
        assert current==avr
        if name in ('positive','negative'):
            assert early==current and current[3]==seq
        elif name=='cancel':
            assert early==(1,2,0,'+-')
        else:
            assert early==(61,61,current[2],seq)
        print(name,'#2995',current[:3],'early',early[:3])
    print('PASS 5 AVR routes, 4 N15 openings and 262144 exhaustive host cases')


if __name__=='__main__':
    main()
