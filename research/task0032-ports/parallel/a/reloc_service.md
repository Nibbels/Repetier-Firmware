# X44 Solo · Vom Temperaturtick zu beiden Heizfreigaben

**Für alle 402 positiven Paare ist bei der Erneuerung genügend Zeit.**
Der [Prüfer](reloc_service.py) verbindet die [sechs V1-Abläufe auf
Arduino #3006 und Native #1442](reloc_native_pair.md) mit den
[Altersgrenzen](https://github.com/Nibbels/Repetier-Firmware/blob/738dcc25aa179352d2b1314fdd0e21e94273aa0c/research/task0032-ports/parallel/d/heat_age.md)
und dem
[Start](https://github.com/Nibbels/Repetier-Firmware/blob/738dcc25aa179352d2b1314fdd0e21e94273aa0c/research/task0032-ports/parallel/d/heat_age_boot.md)
von D. Die Zeiten sind CPU-Takte im Modell bei 16 MHz. Die Uhr für
jeden Durchgang beginnt am sichtbaren COMPB-Flag für B₃₉₁, B₇₈₂
und so weiter. Ein Tickabstand umfasst 1.601.536 Takte.

Von 793 Temperaturticks entfallen 390 auf den Kaltlauf, 402 auf
positive Heizleistungen und einer auf eine spätere Nullanforderung
bei `aligned`. Die sechs ausdrücklichen Abschaltpaare nach M400 und
M114 gehören zu eigenen Befehlen. In allen sechs Abläufen ist die
Anzahl der durch den Timer vorgegebenen Durchgänge gleich der Zahl
der zugeordneten Paare. Das meldende B endet spätestens bei +608.

## Was beobachtet wurde

Die Tabelle zeigt die spätesten Zeitpunkte ab Tickflag bei positiver
Leistung. Jede Dreiergruppe enthält den Aufruf von `setHeaterDuty`,
das Schreiben des OCR3-Werts und das Schreiben von TIMSK3. Diese
Ereignisse begrenzen die vorherige Reservierung und Umrechnung,
die Prüfung des Alters beim Verbrauch und die erneuerte Freigabe.
Der genaue Lesetakt wurde nicht aufgezeichnet.

| Profil | Tickzahl | Paare positiv | Eintritt Regler | Hotend | Bett | Alter der vorherigen Hotend-Beobachtung höchstens, ms |
|---|---:|---:|---:|---|---|---:|
| steady | 127 | 62 | 85.271 | 108.493 / 108.841 / 108.909 | 126.402 / 126.756 / 126.829 | 126 |
| fault | 127 | 62 | 88.352 | 109.127 / 109.475 / 109.543 | 129.053 / 129.407 / 129.480 | 126 |
| aligned | 134 | 68 | 79.559 | 102.049 / 102.397 / 102.465 | 125.117 / 125.471 / 125.544 | 129 |
| pause | 134 | 69 | 105.588 | 125.524 / 125.872 / 125.940 | 146.065 / 146.419 / 146.492 | 126 |
| ack | 135 | 70 | 76.132 | 102.188 / 102.536 / 102.604 | 122.176 / 122.530 / 122.603 | 129 |
| gap | 136 | 71 | 119.270 | 144.805 / 145.153 / 145.221 | 162.823 / 163.177 / 163.250 | 131 |

Das längste Fenster beginnt bei `gap` mit B₄₄₅₇₄ bei 192.900.608.
Selbst für Ds weite Bedingung von höchstens 64 B je Charge reicht die Zeit bis
zur Reservierung von +819.199 aus. Vom Eintritt bis zum OCR-Schreiben
vergehen höchstens 69.083 der zulässigen 547.590 Takte. Das Schreiben
von TIMSK3 erfolgt vor +1.597.184. Für die tatsächlichen OCR3-Werte
bis zum nächsten TIMSK3 desselben Kanals oder dessen Abschaltung
bleiben mindestens 1.451.598 Takte vor der Vier-Tick-Schutzgrenze.
Bis zur letzten Abschaltung einschließlich des jeweiligen LOW-Pegels
bleiben mindestens 1.818.648 Takte zur letzten Schutzgrenze.

[Die Altersrechnung](reloc_age.md) verwendet die älteste mögliche
Probe. In zwölf Fällen am Hotend und 23 am Bett kam zwischen
Reglereintritt und Aufruf von `setHeaterDuty` eine weitere hinzu.
Für die positiven Freigaben sind es höchstens 2.123 und 2.223
Timer3-Ticks bei zulässigen 6.250. Ab Veröffentlichung sind es bei
beiden Kanälen höchstens 27 ms bei zulässigen 100. Jeder neue
Durchgang sieht schon zu Beginn eine jüngere Veröffentlichung als
beim vorigen TIMSK3-Schreiben des Kanals.

## Start und Überlauf von Timer3

Zeitnull für diese Tabelle ist das Ende des Löschens von TOV3 vor
dem Start von Timer3, absolut 10.324.336. Bei allen sechs Abläufen
liegen Start und Löschen von OCF0B bei +3 und +19.

| Startmarke | In allen sechs Abläufen | Bedingung von D |
|---|---:|---:|
| Erstes wirksames B-Flag | 5.264 | ≤ 17.213 |
| B₆₄ abgeschlossen | 263.816 | ≤ 280.860 |
| B₁₂₈ abgeschlossen | 526.144 | Erste gültig gestempelte Position 0 vorhanden |
| B₂₅₅ abgeschlossen | 1.046.008 | ≤ 1.062.833 |
| B₃₉₁-Flag | 1.602.704 | ≤ 1.614.653 |

Die ersten vier Veröffentlichungen in B₃₂, B₆₄, B₉₆ und B₁₂₈
gehören zu den Positionen 0, 1, 2 und 0. Die erste liefert erst den
Anfangsstempel der Folgecharge. Die erste Tickmeldung liegt damit
weit hinter dem ersten verfügbaren Stempel beider Heizkanäle.
Der Start der warmen Messung und die Ersteinrichtung folgen den
Bedingungen von D. Die Spuren enthalten keinen eigenen Zeitstempel
für die Dummywandlung.

Bis zum Beginn der Reglerbeobachtung gibt es in jeder Fahrt 65
Durchgänge des Temperaturdienstes mit jeweils zwei TIMSK3-Schreibzugriffen
auf null. Beim ersten folgen sie bei +9.919 und +16.132, beim
spätesten bei +17.907. Für diesen Zeitabschnitt werden die
Schreibzugriffe als äußere Grenzen der beiden normalen Kanalaufrufe
angesetzt. Der erste mögliche Eintritt ist das Ende des meldenden B.
Die Zuordnung erfordert den normalen Start mit G28 ohne fremde
Abschaltungen, Autokalibrierung, Rücksetzung oder Fehler. Hier fehlen
die direkten Beobachter für Reglereintritt und Kanalangebot.
Der Beginn der Heizphase, die vollständigen 402 positiven Paare und
die gezielten Abschaltbefehle liegen im direkt beobachteten Abschnitt.

Jeder der 73 Timer3-Überläufe liegt 1.280 Takte vor einem
veröffentlichenden B nach dem vorigen RETI. Wie bei der
[Überlaufprüfung](reloc_adc.md) bleiben die Masken bis zum Ende
dieses B unverändert. Bei den 37 Überläufen mit aktiven Heizungen
sind beide Fristen bis dahin gültig. Bei den ersten sechs Überläufen
je Fahrt ist TIMSK3 null. Die Synchronisierung verwirft dann die
Berechtigung älterer Proben und den bisherigen Chargenbeginn.
Die Folge ist an drei kalten Temperaturticks je Fahrt relevant.

| Tick | B nach Überlauf | Noch ohne verwendbaren Timer3-Stempel |
|---:|---:|---|
| 21 | 19 | Hotend und Bett |
| 42 | 38 | Hotend und Bett |
| 63 | 57 | Bett |

In diesen 30 Kanalaufrufen über alle Fahrten ist die Heizleistung
null. Der ADC-Wert mit Millisekundenstempel bleibt getrennt lesbar.
Keine positive Freigabe stützt sich auf einen solchen Timer3-Stempel.

## SenseOffset und veränderte Zeitlagen

Für die 787 Folgedurchgänge zieht die Rechnung die früheste noch
infrage kommende Veröffentlichung des vorigen Hotend-Durchgangs
heran. Als späteste Prüfung gilt das aktuelle Kanalangebot, im
Kaltlauf der erste zugeordnete TIMSK3-Schreibzugriff. Der ungünstigste
Abstand beträgt 131 ms bei zulässigen 150. Die erste Beobachtung
jeder Fahrt hat keinen belegten Vorgänger. Geprüft ist nur die
Altersbedingung. Die übrigen Bedingungen wie Heizanforderung und
Temperaturtoleranz können eine Beobachtung weiterhin widerrufen.

Der kleinste Abstand zwischen zwei B-Auswahlen ist 3.513. Selbst mit
1.118 Takten bis zum ADC-Neustart und 1.792 für die Wandlung ist
der nächste Wert rechtzeitig verfügbar. Jede 32. Auswahl veröffentlicht
tatsächlich eine Charge. Für N = 32 reichen nach D bis zur vorigen
Altersprüfung +385.024. Die späteste gemessene obere Grenze ist
+144.805.

Bei einer Übertragung auf andere Zeitlagen seien ab Eintritt die
hier beobachteten Obergrenzen von 68.729 bis zum Angebot, 69.083 bis
OCR, 69.156 bis TIMSK3 und 34.530 bis zur Prüfung des alten
Hotend-Werts weiterhin gesichert. Mit diesen getrennten Maxima ist
der Eintritt bei N = 32 bis +350.494 ausreichend. Bei N = 50
reichen +129.310 noch für die beobachteten +119.270. Bei N = 51
reichen die rechnerischen +117.022 dafür nicht mehr. Die einfachere
Altersbedingung ohne den vorigen Hotend-Wert lässt bei N = 64
noch +750.470 bis zum Eintritt. Daraus folgt weder eine tatsächliche
Überschreitung bei N = 51 noch eine allgemeine Vordergrundfrist.
Die Rechnung endet bei TIMSK3. Die spätere Fortschrittsbestätigung
auf Timer5 ist eine eigene Verpflichtung.

## Wiederholung

Nach [Bildabgleich](reloc_bound.py) mit CPython und aktiven Assertions
ab `research/task0032-ports`. `FW` zeigt auf f37aed6b, `PILOT_RAW`
und `NATIVE_RAW` auf die beiden Verzeichnisse der Aufnahmen. `D`
bezeichnet das Verzeichnis `parallel/d` aus 738dcc25. Das Modul
`heat_age.py` wird anhand seiner SHA-256 gebunden. Der Prüfer
vergleicht die beiden 21-Datei-Sätze und bindet alle 200 Sketchdateien.
Optional enthält `--events` die Kanalgrenzen für jede einzelne
Ticknummer, einschließlich der Zuordnung zur Zeitskala von B.

```sh
export PYTHONPATH="$PWD/parallel/a:$PWD${PYTHONPATH:+:$PYTHONPATH}"
python3 -B parallel/a/reloc_service.py "$FW" "$PILOT_RAW" "$NATIVE_RAW" "$D/heat_age.py" --events "$OUT/service.jsonl"
```

Sieben Gegenproben verändern Startzeit, Überlauf, ADC-Neustart,
Abstand der B-Auswahlen, Kaltmaske, Abschaltkanal und letzten
Pinzustand. Die Rohdaten bleiben außerhalb von Git.

| Ausgabe mit LF | SHA-256 |
|---|---|
| Acht Ergebniszeilen | `54c2a3cd0a89cb0b3c32b217fda09c2464c87f01093b86f543b576b0e05987a2` |
| 1.586 Kanalzeilen | `0fdd0c82a96f269e49ef87593a64972aa173f66bbb4be5d4d8d5d283afd2b366` |
