#!/usr/bin/env python3
"""Fail-closed regression for linked cold-branch and DMS byte-lifetime shapes."""
import ast
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]


def functions(path, names):
    tree = ast.parse((ROOT/path).read_text())
    selected = [node for node in tree.body if isinstance(node, ast.FunctionDef)
                and node.name in names]
    assert {node.name for node in selected} == set(names)
    namespace = {}
    exec(compile(ast.Module(body=selected, type_ignores=[]), str(path), 'exec'), namespace)
    return namespace


def rejects(action):
    try:
        action()
    except (AssertionError, KeyError, ValueError, IndexError):
        return
    raise AssertionError('unsupported linked proof shape accepted')


def cold_branches():
    verify = functions('tools/task0039-compare-builds.py',
                       ('word', 'cold_zero_watchdog_branch'))['cold_zero_watchdog_branch']
    # Independent instruction encodings: BRNE +1 word, RJMP +4 words;
    # BREQ -5 words (backward zero path).
    for raw, ops, targets, expected in (
        (bytes.fromhex('09 f4 04 c0'), {0x100:(2,'brne',''),0x102:(2,'rjmp','')},
         {0x100:0x104,0x102:0x10c}, (0x10c,3)),
        (bytes.fromhex('d9 f3'), {0x100:(2,'breq','')}, {0x100:0xf8}, (0xf8,2)),
    ):
        image = dict(enumerate(raw,0x100))
        assert verify(image, ops.__getitem__, targets.__getitem__, 0x100) == expected
        wrong = dict(image);wrong[0x100] ^= 1
        rejects(lambda:verify(wrong,ops.__getitem__,targets.__getitem__,0x100))
        for site in targets:
            wrong = dict(targets);wrong[site] += 2
            rejects(lambda:verify(image,ops.__getitem__,wrong.__getitem__,0x100))
    # Even a correctly encoded BRNE is not allowed to skip multiple words.
    image = dict(enumerate(bytes.fromhex('11 f4 04 c0'),0x100))
    rejects(lambda:verify(image,{0x100:(2,'brne','')}.__getitem__,
                          {0x100:0x106}.__getitem__,0x100))


def dms_paths():
    verify = functions('tools/task0032/dms_foreground.py',
                       ('discarded_data_path',))['discarded_data_path']
    forms = {
        'inline': ('r25', (('add',('r26','r30')),('mov',('r27','r31')),
            ('adc',('r27','r1')),('adiw',('r26','0x04')),('st',('X','r25')),
            ('rjmp',('.+0',)),('ldi',('r25','0x00')))),
        'ack': ('r24', (('add',('r26','r18')),('adc',('r27','r19')),
            ('st',('X','r24')),('ldd',('r24','Z+9')))),
        'nack': ('r24', (('add',('r26','r18')),('mov',('r27','r19')),
            ('adc',('r27','r1')),('st',('X','r24')),('ldd',('r25','Z+9')),
            ('ldd',('r24','Z+8')))),
    }
    for gauge in (0x200,0x2fb):  # also cross the low-address-byte carry
        for index in (0,1):
            base = gauge+4
            for kind,(reg,sequence) in forms.items():
                pc = 0x100
                code = {pc:(4,'lds',(reg,'0x00BB'),'')}
                sites = []
                for i,(op,args) in enumerate(sequence):
                    site=pc+4+2*i
                    code[site]=(2,op,args,hex(site+2) if op=='rjmp' else '')
                    sites.append(site)
                store, = [site for site in sites if code[site][1]=='st']
                mem=bytearray(0x2200);mem[gauge+8]=3;mem[gauge+9]=index+1
                r=bytearray(32);r[30:32]=gauge.to_bytes(2,'little')
                if kind=='ack':
                    r[26:28]=base.to_bytes(2,'little');r[18]=index
                elif kind=='nack':
                    r[18:20]=base.to_bytes(2,'little');r[26]=index
                else:
                    r[26]=index
                owners={'TwiTransfer::active_':gauge,'TwiTransfer::activeBuffer_':base}
                img=SimpleNamespace(code=code,sizes={'TwiTransfer::activeBuffer_':2})
                cpu=SimpleNamespace(img=img,r=r,mem=mem,symget=lambda name,size:owners[name])
                assert verify(cpu,pc,gauge,index)==(reg,sites,store)
                for site in sites:
                    old=code[site];code[site]=(2,'nop',(),'')
                    rejects(lambda:verify(cpu,pc,gauge,index));code[site]=old
                if kind!='inline':
                    for owner in owners:
                        owners[owner]+=1;rejects(lambda:verify(cpu,pc,gauge,index));owners[owner]-=1
                    for address in (gauge+8,gauge+9):
                        mem[address]^=1;rejects(lambda:verify(cpu,pc,gauge,index));mem[address]^=1
                    for regno in (1,18,19,26,30,31):
                        r[regno]^=1;rejects(lambda:verify(cpu,pc,gauge,index));r[regno]^=1


if __name__ == '__main__':
    cold_branches()
    dms_paths()
    print('PASS: exact cold watchdog zero branch and DMS discard proof shapes, including negative controls')
