#!/usr/bin/env node
// Task-private archived source-equivalence reproducer, not a build gate.
// Run in a checkout containing the two pinned commits.
import {execFileSync} from "node:child_process";
const old="f2dc975059779b022be5f461e0434a2fc1a839f8";
const now="e85b04010e2b1eec7bebb58eed4faec99dae995a";
const paths=["Repetier/EventLog.h","Repetier/EventLogRead.h","Repetier/CompactEvent.h","Repetier/ThermalEventSource.h","Repetier/EventLogText.h"];
const all=[old,now].map(ref=>paths.map(path=>execFileSync("git",["show",ref+":"+path],{encoding:"utf8"})));
const fmt=all[1][0].match(/namespace Format \{([\s\S]*?)\n\}\nconstexpr uint8_t EntryBytes/)[1];
const vals={};
function number(s) {
    s=s.trim();
    if(s.includes("+"))return s.split("+").reduce((v,x)=>v+number(x),0);
    if(s.includes("*"))return s.split("*").reduce((v,x)=>v*number(x),1);
    if(/^(0x[\da-f]+|\d+)$/i.test(s))return Number(s);
    if(Object.hasOwn(vals,s))return vals[s];
    throw Error("unknown "+s);
}
for(const m of fmt.matchAll(/(?:constexpr uint(?:8|16)_t\s+([^;{}\n]+);|enum : uint16_t \{([^}]+)\};)/g)) {
    for(const kv of (m[1]||m[2]).split(",")) {
        const [k,v]=kv.trim().split("=");
        vals[k.trim()]=number(v);
    }
}
const expected={Marker:0,VersionOffset:1,Sequence:2,SequenceBytes:4,HeaderBytes:6,TimeBytes:4,ValueBytes:2,ValueCount:4,RawBytes:2,ContextCount:5,ValidBytes:2,Uptime:0,Window:4,Values:8,Raw:16,Context:18,Valid:23,Id:25,PayloadBytes:26,MeasuredValid:1,TargetValid:2,DeltaValid:4,ThresholdValid:8,RawValid:16,RequestedValid:32,AdmittedValid:64,ProfileValid:128,UptimeValid:256,WindowValid:512,SensorTypeValid:1024,PowerLimitValid:2048,ContributorShift:12,ValidMask:32767,Measured:0,Target:1,Delta:2,Threshold:3,Requested:0,Admitted:1,SensorType:2,PowerLimit:3,Profile:4,ScanOperation:0};
for(const [k,v] of Object.entries(expected))
    if(vals[k]!==v)throw Error(k+" "+vals[k]+" != "+v);
if(Object.keys(vals).length!==Object.keys(expected).length)throw Error("unknown constants");
if(!fmt.includes("return HeaderBytes+payloadOffset;"))throw Error("record offset formula changed");
function normalize(s,candidate) {
    if(candidate) {
        s=s.replace(/namespace Format \{[\s\S]*?\n\}\nconstexpr uint8_t EntryBytes/,"constexpr uint8_t EntryBytes");
        s=s.replace(/static_assert\(Format::HeaderBytes==6[\s\S]*?"EventLog version 1 byte layout"\);/,"");
        s=s.replace(/static_assert\(\(Format::UptimeValid&0xff\)==0,"compact v1 validity"\);/,"");
        s=s.replace(/static_assert\(uint16_t\(E::Measured\)[\s\S]*?"Thermal evidence must match the EventLog v1 validity bits"\);/,"");
        s=s.replace(/uint8_t\(Format::UptimeValid>>8\)/g,String(vals.UptimeValid>>8));
        s=s.replace(/Format::recordOffset\(Format::(\w+)\)/g,(_,k)=>String(vals.HeaderBytes+vals[k]));
        s=s.replace(/Format::(\w+)\+Format::(\w+)/g,(_,k,l)=>String(vals[k]+vals[l]));
        s=s.replace(/Format::Valid\+1/g,String(vals.Valid+1));
        s=s.replace(/Format::(\w+)/g,(_,k)=>{
            if(!Object.hasOwn(vals,k))throw Error("unknown "+k);
            return String(vals[k]);
        });
        s=s.replace(/\boffset-0\b/g,"offset");
    }
    return (s.match(/"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|\/\/[^\n]*|\/\*[\s\S]*?\*\/|[A-Za-z_]\w*|0x[0-9a-fA-F]+|\d+|::|>>|<<|&&|\|\||==|!=|>=|<=|\+\+|--|[^\s]/g)||[])
        .filter(t=>!t.startsWith("//")&&!t.startsWith("/*"))
        .map(t=>/^0x[0-9a-f]+$/i.test(t)?String(Number(t)):t);
}
let total=0;
for(let i=0;i<paths.length;i++) {
    const a=normalize(all[0][i],false),b=normalize(all[1][i],true);
    if(a.length!==b.length||!a.every((t,j)=>t===b[j])) {
        const d=a.findIndex((t,j)=>t!==b[j]);
        throw Error(paths[i]+" differs at token "+d+": "+a.slice(d,d+10).join(" ")+" vs "+b.slice(d,d+10).join(" "));
    }
    total+=a.length;
    process.stdout.write(paths[i]+": "+a.length+" identical normalized tokens\n");
}
process.stdout.write(Object.keys(vals).length+" constants; "+total+" matching tokens; PASS (source-level only)\n");
