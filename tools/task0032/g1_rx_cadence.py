"""Model-only Timer0 COMPB frequency sensitivity at the original 64 start.

Usage: provide a copy of the exact 2901 fixed or ramp meter (see record),
the original archive, its extracted directory, the output directory and
the ADC profile, spacing in timer ticks, feed and offset. All replays
are diagnostic. Hardware and the archived ELF always use a step of 64.
"""
from pathlib import Path
import tempfile,sys,shutil,hashlib,subprocess,json,zlib,zipfile

def change(p,pairs):
    s=p.read_text()
    for old,new in pairs:
        assert s.count(old)==1,old
        s=s.replace(old,new)
    compile(s,str(p),'exec')
    p.write_text(s)

def settle(bench):
    # The finite check requires no undelivered ticks at the terminal head.
    # Retain the original 48 ms scope cap. Drain by actual foreground code.
    change(bench/'g1_stream_linked.py', [
        ('and per.twi.transaction is None\n            and not c.symget',
         "and per.twi.transaction is None\n            and not any(per.get(flag) for flag in ('temperatureTick', 'featureTick', 'scanTick', 'compensationTick'))\n            and not c.symget")])

def configure(bench,step):
    assert step in (63,64,65)
    settle(bench)
    if step==64:
        return
    change(bench/'peripheral_fixture.py',[
        ('timer0Ocr=[0, 64],',f'diagnosticCompareStep={step}, timer0Ocr=[0, 64],'),
        ("assert value == (self.t0.ocr[1] + 64) & 255",
         "assert value == (self.t0.ocr[1] + 64) & 255\n"
         f"                value = (self.t0.ocr[1] + {step}) & 255"),
        ("0 < delay < 4032",f"0 < delay < {(step-1)*64}")])
    change(bench/'g1_ratio_services.py',[
        ('range(4160,end+1,4096)',f'range(4160,end+1,{step*64})'),
        ("rearm==per['maximumObservedPwmRearmCycles']<4032",
         f"rearm==per['maximumObservedPwmRearmCycles']<{(step-1)*64}")])

def main():
    if not __debug__:
        raise RuntimeError('Assertions required')
    source,archive,evidence,out=map(Path,sys.argv[1:5])
    adc=sys.argv[5]
    step,feed,offset=map(int,sys.argv[6:9])
    assert adc in ('ramp','fixed')
    out.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory() as temp:
        dest=Path(temp)/'meter'
        shutil.copytree(source,dest,ignore=shutil.ignore_patterns('.git','__pycache__'))
        s=dest/'tools/task0032'
        configure(s,step)
        sys.path.insert(0,str(s))
        import g1_combined_matrix as g
        from g1_rx_uart import margin
        assert g.SHA=='2a9faa7748b776846e344bdc8363e7fd20c6e409'
        assert hashlib.sha256(archive.read_bytes()).hexdigest()==g.DIGEST
        job=('RF2000','sweep','on',feed,940,offset)
        path=out/f'{adc}-{step}-{feed}-{offset}.z'
        assert not path.exists()
        subprocess.run([sys.executable,'-B',s/'g1_combined_sweep.py','--archive',archive,
                        '--evidence',evidence,'--advance','on','--feed',str(feed),
                        '--offset',str(offset),'--out',path],check=True)
        elf=json.loads(zipfile.ZipFile(archive).read('summary.json'))['targets']['RF2000']['elf_sha256']
        result=g.verify(path,job,elf)
        raw,=json.loads(zlib.decompress(path.read_bytes()))['rows']
        stats=dict(step=step,adc=adc,feed=feed,offset=offset,modelOnly=True,releaseProof=False,
                   **margin(raw,job,result))
        if raw['status']=='completed':
            per=raw['actualPeripherals']
            pwm=per['actualPwmServices']
            assert per['initialState'].get('diagnosticCompareStep',64)==step
            assert [v['due'] for v in pwm]==list(range(4160,raw['elapsedCycles']+1,step*64))
            assert all(x['value']==512-(0 if adc=='fixed' else (x['cycle']+800000)//1600000)
                       for x in per['adc']['completions'])
            assert result['motion']['x']==3072 and result['motion']['e']['net']==384 and not result['motion']['stops']
            stats.update(peak=result['transport']['udrToCommitBacklog'],rearm=per['maximumObservedPwmRearmCycles'])
        else:
            assert raw['status']=='rx-loss'
            stats.update(loss=result['loss']['offered'],peak=result['loss']['offered']-result['loss']['consumed'])
        path.with_suffix('.json').write_text(json.dumps(stats))
        print(json.dumps(stats))

if __name__=='__main__':
    main()
