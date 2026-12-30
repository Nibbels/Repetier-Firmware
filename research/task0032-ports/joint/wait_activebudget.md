# X44 · Geltungsbereich der Timer1-Annahme

Die vier [Referenzfahrten](wait_actual.md) widerlegen eine Übertragung des
[gemischten Budgets](wait_activeblock.md) auf beliebige Abschnitte des
V2-Drucks. Das betrifft sowohl die Zahl der Aufrufe als auch die Eigenzeit.
Ein Gegenbeispiel für einen konkret wartenden Schreiber folgt daraus
noch nicht. Ebenso wenig belegt ein hoher Einzelwert einen Byteverlust.

Der [Prüfer](wait_activebudget.py) nimmt alle Auswahlen ab N15 bis vor
das abschließende LF von ACK 273. Die Eigenzeit reicht von der Auswahl
bis einschließlich RETI. Alle ganz enthaltenen Fremddienste werden
abgezogen, auch über die Grenzen des Auswertebereichs hinweg. Andere
Überlappungen führen zum Abbruch. Die separat aufgezeichneten
verschachtelten TX-Auswahlen müssen exakt übereinstimmen.

| Pause in ms | Timer1 | Über 1.570 | Höchste Eigenzeit | Auswahl bei Takt |
|---:|---:|---:|---:|---:|
| 0 | 9.441 | 1.985 | 4.241 | 151.543.060 |
| 200 | 9.442 | 2.017 | 4.199 | 152.301.351 |
| 275 | 9.444 | 2.171 | 4.349 | 148.098.069 |
| 500 | 10.513 | 2.171 | 4.349 | 148.093.836 |

Von 121.944.193 bis 124.378.473 einschließlich liegen jeweils 1.195
Timer1-Auswahlen. Die Schranke `2 + ⌊t/3001⌋` ergäbe 813. Für diese
Periode wäre in jeder Spur ein Zuschlag von mindestens 384 nötig.
Für alle Intervalle mit erstem und letztem Start i und j maximiert der
Prüfer `(jP − t_j) − (iP − t_i)` über ein laufendes Minimum. Aufrunden
nach Division durch P und Addition von eins ergibt den kleinsten
ganzzahligen Zuschlag. Größere Intervalle mit denselben Auswahlen
erhöhen ihn nie.

Für A, B, Überlauf und RX reichen in allen vier Aufzeichnungen jeweils
2, 2, 2 und 3 bei Perioden 2.470, 4.096, 16.384 und 640. Die Maxima
betragen 231, 592, 85 und 82 Takte. Das ist eine Kontrolle an vier
Spuren. Ein allgemeiner Nachweis aller Startzustände bleibt offen.

```sh
python3 -B -m unittest joint.wait_activebudget_test
python3 -B joint/wait_activebudget.py "$TRACES" | sha256sum
```

SHA-256 der Ergebniszeile einschließlich LF
`f7e137519937164f53c6fc5f652bba197e11e0a5dade00c5f0e08c4ea6d4a10b`.
