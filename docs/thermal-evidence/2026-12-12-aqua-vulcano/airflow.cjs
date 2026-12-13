// Offline comparison only. Reuse A53's synthetic training, load, quantization
// and PID model unchanged. No firmware or measured part-fan trace is run here.
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const root = path.resolve(__dirname, '../../..');
const study = require(path.join(root, 'tools/task0034/thermal-pid-airflow.cjs'));
const source = fs.readFileSync(path.join(root, 'Repetier/TemperatureSensors.cpp'), 'utf8');

// The historical parser expects a named first dimension. Only restore those
// four declaration tokens in its input text, never change the table data.
const seen = [];
const tables = source.replace(/const short temptable_(3|4|8|13)\[\]\[2\] PROGMEM/g,
    (_, id) => {
        seen.push(Number(id));
        return `const short temptable_${id}[NUMTEMPS_${id}][2] PROGMEM`;
    });
assert.deepEqual(seen.sort((a, b) => a - b), [3, 4, 8, 13]);
for (const steps of [4, 8]) {
    const {trained, traces, results} = study(steps, tables);
    console.log(steps, 'substeps, trained hotend/bed', trained, 'traces', traces);
    for (const profile of ['hotend/J0/3', 'hotend/J1/13', 'bed/J2/4']) {
        for (const scenario of ['fan/feasible', 'overload/limited']) {
            const key = profile + '/' + scenario;
            const r = results[key];
            assert(r && r.n > 0);
            console.log(key, r.n, 'mean abs error C, last loaded window', r.holdAbs.toFixed(3),
                        'after recovery', r.finalAbs.toFixed(3));
        }
    }
}
