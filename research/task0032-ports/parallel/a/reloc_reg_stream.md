# X44 · Timerkosten in Cs 16 zusätzlichen Sendefolgen

**9.640 Empfangsfenster ab S (9.654 Bytes) erhalten eine bedingte
Schranke unter 1.280 Takten bis zur ersten RX-Rückkehr ohne
wartendes Byte.** Die kleinste rechnerische Reserve beträgt 77
Takte. Das ist eine Ergänzung der [32.241 Fenster](reloc_stream.md)
aus sechs V1- und vier V2-Aufträgen. Die neuen Fenster enthalten
gemeinsame Vorgeschichten und einen Teil der bisherigen
aligned-Fahrt mehrfach. Nicht als verschiedene Fehlerwahrscheinlichkeiten
oder universelle Sendefrist zählen.

Der [Prüfer](reloc_reg_stream.py) bindet dieselben Originalarchive
#3006/#1442 und #3007/#1443, den vollständigen [Paarbefund](reloc_reg_head.md)
von C und die beiden pause-Aufnahmen. Alle Vektorauswahlen bis
143.799.000 (vor dem gemeinsamen Abzweig) sind auch mit pause
identisch. Damit ist der zuvor nachgewiesene Timer3-Start
10.324.339 an diese Vorgeschichte gebunden. Der erste Überlauf
liegt bei 27.101.440, jeweils in der Phase B-Flag + 2.816.
Alle erfassten B enden vorher, jedes 32. veröffentlicht.
Die B-Kosten und die sonstigen Timer0-Annahmen aus
[reloc_light](reloc_light.md) bleiben erhalten.

Die Rechnung zieht nur die im Fenster bereits ausgeführte
Timer0- und RX-Arbeit ab. Für die eigene Restarbeit U aus
Timer1, Vordergrund, TX und Wiederaufnahme gilt die **Bedingung**,
dass bei der betrachteten Auswahl höchstens diese Restarbeit
benötigt wird. Für mögliche höhere Prioritäten wird dagegen
die jeweils anwendbare Graphobergrenze gezahlt, nicht deren
gemessene Zeit. Jede Priorität höchstens einmal. Normaler RX
kostet 82 vom Eintritt bis RETI. Ein späteres Flag muss vor
der mit älteren Kosten berechneten Rückkehr wirksam sein,
um dieses Fenster zu verlängern. Bei einem Gleichstand wird
kein Vorrang für RX unterstellt.

| Umfang | Fenster | Zwei RX | Maximales U | Beobachtet bis RX-RETI | Bedingte Grenze |
|---|---:|---:|---:|---:|---:|
| Sechs Starts vor N55-Auswahl | 4.685 | 5 | 405 | 910 | 1.138 |
| Vier Starts bei N56 | 2.424 | 4 | 391 | 839 | 1.042 |
| Ein Start vor N57-Ende | 409 | 3 | 419 | 814 | 1.025 |
| Fünf Starts nach Leerstand | 2.122 | 2 | 302 | 776 | 1.203 |
| Gesamt | 9.640 | 14 | 419 | 910 | 1.203 |

Drei letzte Bytes in zwei bei N59-Ende beendeten Spuren
(S = 144.010.319 bzw. 145.966.040) liegen zu nah am Ende der
Beobachtung, um auch den vollen rechnerischen 1.280er-Horizont
ab Byteende zu prüfen. Ihre gemessenen Empfänge sind in Cs
Paarprüfung enthalten, hier aber ausdrücklich nicht in der
Schranke gezählt. Bis S liegende Eingaben sind vorher getrennt
geprüft.

## Erster RX vor dem nächsten Überlaufflag

Für S = 143.964.319 und Byteende x = 144.018.719 sind
U = 160, B32640 (Veröffentlichung), A435 und O8788 zu betrachten.
Auf der gemeinsamen Uhr relativ zu x:

| Ereignis | Takte |
|---|---:|
| RX-Auswahl | 160 |
| Überlauf-Flag | 161 |
| B-Flag | 225 |
| RX-RETI | 242 |
| B-Auswahl | 244 |
| COMPA-Flag | 289 |
| B-RETI | 734 |
| Nächste RX-Auswahl (für Ende +640) | 1.006 |

Stumpfes Addieren von 160 + 2 × 82 + 708 + 231 + 85 ergibt
1.348. Vor der ersten RX-Auswahl ist hier keine der drei
Timer0-Anforderungen fällig. Wenn die gesamte Restarbeit U
schon vor dem ersten solchen Flag ausgeführt werden kann,
erfolgt die RX-Auswahl bis U. Der RX-Vektor bleibt bis RETI
global gesperrt. Die erste Rückkehr liegt daher spätestens
bei 160 + 82 = 242 und noch vor dem zweiten Byteende +640.
Der spätere B/A/O-Aufwand zählt zum **nächsten** Empfangsfenster.
Gleichstand U = 161 reicht für diese Folgerung nicht.
Der alte Fall 156.863.820 aus aligned ist weiterhin durch
das erst bei +1.204 fällige COMPA aus der zweifachen RX-Rechnung
ausgeschlossen. Vier arithmetische Kontrollfälle einschließlich
Gleichstand und zu spätem RX.

Die 16 Verläufe sind damit in dieser Kostenrechnung abgedeckt.
Bei verschobenen Auswahlstellen müssen U, die Flags und
Folgezustände neu begründet werden. Keine Hardwarefreigabe.

## Wiederholung

C-Paarbericht mit den [Eingaben](reloc_reg_head.md#wiederholung)
und den zwei bereits geprüften pause-Rohdateien aus A
(siehe [reloc_six](reloc_six.md)). CPython 3.12, Assertions
und vorhandener gemeinsamer Forschungsstamm im Suchpfad.
Im Gegensatz zum Aufruf des C-Prüfers hier zuerst As Stamm
für die gemeinsamen Modellmodule wählen.

```sh
export PYTHONPATH="$A:$PORTS:$CPORTS:$CPORTS/parallel/c${PYTHONPATH:+:$PYTHONPATH}"
python3 -B "$A/reloc_reg_stream.py" "$Z/3006.zip" "$Z/1442.zip" "$Z/3007.zip" "$Z/1443.zip" "$CA" "$CN" "$OUT/c-pair.jsonl" "$APAUSE" "$NPAUSE"
```

SHA-256 der Ausgabe mit LF:
`571b5899062c35d5ce004ea8a8ed5f286c787fb5c42c1d7fb5097343fb56c1ca`.
