#!/usr/bin/env python3
"""Negative controls for finite foreground ADC-stamp comparison only."""
import copy
import hashlib
from pathlib import Path
import sys

# The canonical evidence capture requires an unchanged checkout.
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools' / 'task0032'))
from foreground_stamp_order import verify_foreground_stamp_orders


class Image:
    addresses = {'heaterBatchStart': 0x210, 'heaterSampleStamp': 0x220}
    sizes = {'heaterBatchStart': 2, 'heaterSampleStamp': 4}
    code = {100: (4,'lds',('r24','0x94'),None), 104: (4,'lds',('r25','0x95'),None),
            108: (4,'sts',('0x211','r25'),None), 112: (4,'sts',('0x210','r24'),None),
            116: (4,'lds',('r22','0x210'),None), 120: (4,'lds',('r23','0x211'),None),
            124: (2,'st',('X','r23'),None), 126: (2,'st',('-X','r22'),None)}

    def addr(self, name):
        return self.addresses[name]


def rehash(case, state):
    data = bytes.fromhex(state['sramHex']) + bytes.fromhex(state['registersHex'])
    data += bytes([state['sreg']]) + state['stackPointer'].to_bytes(2, 'little')
    state['sha256'] = case['actualPeripherals']['finalCpuAndSramSha256'] = hashlib.sha256(data).hexdigest()


def fixture(early):
    late = (early+1)&65535
    cases, states = [], []
    for adc in ('write-before-edge', 'edge-before-write'):
        for order, value in (('early-before-clock',early), ('late-after-clock',late)):
            low,high=value&255,value>>8
            events = [dict(cycle=t,pc=pc,vector=22,address=a,value=v,operation=op)
                      for t,pc,a,v,op in ((11,100,0x94,low,'read'),(13,104,0x95,high,'read'),
                        (15,108,0x211,high,'write'),(17,112,0x210,low,'write'),
                        (50,116,0x210,low,'read'),(52,120,0x211,high,'read'),
                        (55,124,0x223,high,'write'),(57,126,0x222,low,'write'))]
            p = dict(initialState=dict(adcStartTieOrder=adc,timer16ReadOrder=order,adcChannels=[13,14]),
                     timer16ReadCoincidences=[dict(timer=3,firstCycle=11,lastCycle=12,beforeClock=early,
                         afterClock=late,selected=value,logicalAccessBoundary=11 if value==early else 12,
                         clockOrder='before' if value==early else 'after')],
                     actualPwmServices=[dict(start=0,end=20),dict(start=40,end=70)],
                     adc=dict(resultReads=[{}]*31+[dict(highCycle=10,channel=13)]+[{}]*31+
                              [dict(highCycle=45,channel=14)]),stopCycle=80)
            ram=bytearray(8192);ram[0x22:0x24]=value.to_bytes(2,'little')
            witness=dict(words={n:dict(symbol=n,address=a,size=Image.sizes[n]) for n,a in Image.addresses.items()},
                         minimumSp=0x2100,postTieInstructions=100,postTieAccesses=20,postTieMmioWrites=2,
                         postTieExecutionSha256='1'*64,events=events)
            state=dict(sramStart=0x200,sramHex=ram.hex(),registersHex=bytes(32).hex(),sreg=128,
                       stackPointer=0x21ff,stampAccessWitness=witness)
            case=dict(actualPeripherals=p)
            rehash(case,state);cases.append(case);states.append(state)
    return cases,states


if __name__ == '__main__':
    for value in (0x1202,0x12ff,0xffff):
        c,s=fixture(value);original=copy.deepcopy((c,s))
        assert verify_foreground_stamp_orders(c,s,Image())['stampAddress']=='0x222'
        assert (c,s)==original
    for tag in ('later-read','other-sram','register','execution','publication','adc-channel','opcode','order'):
        c,s=fixture(0x1202);img=Image();img.code=dict(img.code)
        e=s[1]['stampAccessWitness']['events']
        if tag=='later-read':e.append(dict(cycle=71,pc=116,vector=22,address=0x222,value=3,operation='read'))
        elif tag=='other-sram':s[1]['sramHex']='01'+s[1]['sramHex'][2:];rehash(c[1],s[1])
        elif tag=='register':s[1]['registersHex']='01'+s[1]['registersHex'][2:];rehash(c[1],s[1])
        elif tag=='execution':s[1]['stampAccessWitness']['postTieExecutionSha256']='2'*64
        elif tag=='publication':e[-1]['value']=2
        elif tag=='adc-channel':c[1]['actualPeripherals']['adc']['resultReads'][63]['channel']=13
        elif tag=='opcode':img.code[126]=(2,'nop',(),None)
        elif tag=='order':c[3]['actualPeripherals']['initialState']['adcStartTieOrder']='write-before-edge'
        try:verify_foreground_stamp_orders(c,s,img)
        except (AssertionError,ValueError,KeyError,IndexError):pass
        else:raise AssertionError(tag)
    print('foreground stamp: 3 positive controls, 8 negative controls PASS')
