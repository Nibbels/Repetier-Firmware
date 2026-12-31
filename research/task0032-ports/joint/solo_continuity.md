# RF2000-X44 · Bahnvergleich nach den Halten N237 und N238

**Im AVR-Modell von Arduino #2995 stimmen die X-Positionen an
allen 40 geprüften Zeilenenden überein.** Vor dem nächsten X-Puls
unterscheiden sich die beiden Fahrten an 23 Stellen in E und an
vier Stellen in Z. Nach M400 liegen beide bei X 7.802, Z 254 und
netto E 896. Die lokalen Unterschiede sind an diesem Endpunkt
nicht mehr zu sehen.

Der [Prüfer](solo_continuity.py) vergleicht die beiden
[Referenzfahrten](wait_observe.md) mit 275 und 500 ms Pause.
Bei 275 ms fällt die Anschlussrate an zwei Übergängen auf null.
Beim Ausscheiden von N237 und N238 sind noch sechs bzw. zwölf
Einträge belegt. Bei 500 ms wird die Queue nach N237 leer.
Der [Planungszeitpunkt](../solo_dual_cost.md) und die spätere
Restbelegung beschreiben unterschiedliche Zustände.

## Gemeinsame Ortsmarken

Die Positionen sind Motorimpulse im Modell. X ist die vorzeichenrichtig
fortgeschriebene Koordinate ab X 1.432. Der laufende Flankenzähler
der [Interruptanalyse](wait_rxforkx.md) ist an diesen Stellen um
1.372 größer. Jede X-Position wird mit dem Ziel aus den tatsächlichen
[V2-Paketen](wait_job.py) verglichen. E ist die Summe der vorwärts
und rückwärts ausgegebenen Impulse einschließlich Advance.
Z ist die Motorposition ab Z 256 mit ausgeführter Bettkorrektur.

| Nach G1 | X beider Fahrten | E bei 275 ms | E bei 500 ms | Z bei 275 ms | Z bei 500 ms |
|---|---:|---:|---:|---:|---:|
| N236 | 6.766 | 786 | 786 | 251 | 251 |
| N237 | 6.796 | 780 | 780 | 251 | 251 |
| N238 | 6.827 | 784 | 790 | 251 | 251 |
| N239 | 6.857 | 793 | 794 | 251 | 251 |
| N240 | 6.888 | 797 | 799 | 252 | 251 |
| N245 | 7.040 | 818 | 818 | 252 | 252 |
| N252 | 7.253 | 842 | 844 | 252 | 253 |
| N253 | 7.284 | 848 | 848 | 252 | 253 |
| N265 | 7.649 | 892 | 891 | 254 | 253 |
| N268 | 7.741 | 902 | 901 | 254 | 254 |
| N269 | 7.771 | 903 | 903 | 254 | 254 |
| N270 nach M400 | 7.802 | 896 | 896 | 254 | 254 |

Die Entnahmen von N230 bis N270 geben die Marken unabhängig von der
Zahl der Pulse vor. Die zweite Fahrt enthält nach N237 vier zusätzliche
Warteeinträge. N264 und N265 teilen eine Entnahme am Ende von N265.
Der Prüfer zählt X bei jeder Entnahme. Er erfasst E und Z unmittelbar
vor der nächsten steigenden X-Flanke, zuletzt vor dem Aufruf nach M400.
So gehört der Vorhaltabbau im Stillstand noch zum erreichten Ort.

Der größte E-Unterschied beträgt sechs Schritte bei N238. Bei N245
sind die Salden erstmals wieder gleich. Später weichen sie erneut ab,
zuletzt bei N268. Ein vorübergehend anderer Vorhalt lässt sich allein
aus diesen Impulsen nicht von einer falschen Grundbuchung unterscheiden.
Die Werte belegen weder einen Materialfehler noch eine mechanische Toleranz.

Für Z ergeben sich aus dem Bettprofil die nächsten Solländerungen
bei X 6.857, 7.238 und 7.619. Die Z-Flanken folgen bei 275 ms nach
weiteren 26, 57 und 16 X-Schritten, bei 500 ms nach 37, 14 und 39.
Beide Fahrten liegen bei N239 einen Z-Schritt hinter dem aktuellen
Soll. Ein bloßer Vergleich der Fahrten untereinander würde das
übersehen. An keiner der 40 Marken liegt der Rückstand über einem
Schritt. Diese Aussage betrifft die gewählten Marken einer einzigen
Schicht. Ein wachsender Versatz über viele Schichten, ausgelassene
Motorschritte am Drucker und Fehler zwischen den Marken bleiben offen.

## Gegenproben und Wiederholung

Für jede Fahrt und jede der drei Achsen ändert der Prüfer bei
festen Messzeitpunkten eine positive Flanke im Zählprotokoll.
Weglassen oder Verdoppeln verschiebt auch das Ende um einen Schritt.
Eine nachgeholte Flanke ändert genau eine Marke und lässt den Endwert
unverändert. Alle 18 Gegenproben werden erkannt. Diese Eingriffe prüfen
die Auswertung, sie simulieren keine Firmwarefehler.

Mit den beiden unveränderten JSON-Dateien aus der
[Aufzeichnung](wait_observe.md) im Verzeichnis observe4 ab
research/task0032-ports ausführen. Die fünf Zahlen je Zeile unter
`points` folgen der Spaltenfolge der Tabelle.

```sh
python3 -B -m unittest joint.solo_continuity_test
python3 -B -m joint.solo_continuity observe4
```

SHA-256 der Zeile SOLO_CONTINUITY einschließlich LF
`7f7d919144fde015349f222785c718ffa10842dbae79fd2b1aea8f81ce0924d1`.
