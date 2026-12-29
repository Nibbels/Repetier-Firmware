# X44 · Welche Timer0-Zählerstände für RX ausreichen

**Ab zwei Zählschritten zum nächsten Vergleich sind alle Paare
bei `0xec24` abgedeckt, auch bei tatsächlichem Warten.** Bei 24
Schritten bleiben über alle untersuchten Stellen neun Paare in der
fortgesetzten Fahrt. Dafür braucht die Rechnung keine zusätzliche
Frist des nächsten Timer1. Maßgeblich ist der Zustand genau bei der
Auswahl des untersuchten TX im alten Timer1, auch bei wiederholtem TX.

Der [Prüfer](wait_counter.py) verwendet für jede Kombination aus
Rückkehrstelle und Vordergrund die [bestätigten Zeitkurven](progress.md)
auf Arduino #2995. Bei einem fehlenden Nachweis bleibt vorsichtshalber
die gesamte bisher offene Phasenmenge des Paars erhalten.
Die Tabelle gilt für TX bis 84 Takte ohne Z15 auf 10.196 gemeinsamen
Phasen bis zur ersten Empfangslücke. Die Zeilen sind Alternativen.

| Mindestwert von d | COMPA frühestens ab TX | Offene Paare bei Fahrt | Breit |
|---:|---:|---:|---:|
| 0 | 1 | 214 | 273 |
| 2 | 129 | 142 | 179 |
| 12 | 769 | 65 | 81 |
| 18 | 1.153 | 32 | 47 |
| 22 | 1.409 | 12 | 24 |
| 24 | 1.537 | 9 | 22 |
| 38 | 2.433 | 8 | 20 |

## Aus dem Zählerstand zur ersten Auswahl

Es gelten die bisherigen Bedingungen für den [Druckbetrieb](../solo_tx_print.md)
und die [autonome E-Uhr](../advance/spacing.md) bei I = 36.
Zusätzlich läuft Timer0 normal mit Teiler 64. OCF0A ist frei. Es gibt
weder eine noch wirksame alte Gleichheit noch ein Vorziehen durch
Änderungen an Zähler, Takt, OCR0A oder Freigabe. Die Bedingung muss
bis zum betrachteten ersten Treffer oder bis zum Ende des genutzten
Zeitfensters gelten. Ein durchgehend gesperrtes COMPA genügt für
jede der Zeilen. Eine spätere erneute Freigabe braucht einen eigenen
Nachweis.

Die Registerdifferenz ist `d = (OCR0A − TCNT0) mod 256`. Bei noch
E Takten bis zum nächsten Zählschritt wird das Flag im geprüften
Modell bei `64 × d + E` sichtbar. Ist E unbekannt, genügen die
Tabellenwerte mit E = 1. Für eine geforderte Untergrenze A ist
`ceil((A − 1) / 64)` der kleinste ausreichende ganzzahlige Abstand.
Am NOP `0xec24` verlangt die Kurve nur 86 Takte, hier reicht also
auch d = 1 mit E ab 22. Ein vorheriger Schritt bei I = 36 programmiert
selbst nur 37 Schritte bis zur Gleichheit. Die letzte Tabellenzeile
lässt sich aus diesem Schritt allein nicht folgern. Eine vorherige
Richtungsänderung kann dagegen 41 Schritte programmieren.

Der Prüfer vergleicht alle 16.384 Timer0-Phasen und alle 256 OCR0A-Werte
mit dem unveränderten Modell in `avr_peripherals.py`. Für zehn Abstände
wird zusätzlich die Sichtbarkeit unmittelbar vor und auf der Flanke
geprüft. Ein [Gegenbeispiel](wait_counter_test.py) mit zuvor umgesetztem
OCR0A hat d = 38 und freies Flag. Der alte Vergleich kann dennoch
nach 63 Takten sichtbar werden. Für unbekannte Vorgeschichte liefert
die Rechnung nur die ursprüngliche Untergrenze eins.

## Rest der letzten Zeile

An `0xe7f6` und `0xe802` bleibt bei Fahrt je die Heizfreigabe
`0xe438` offen. An `0xec26` und `0x28454` sind es jeweils die
Heizfreigabe und die beiden Widerrufe `0xf08c` und `0x2b4f8`.
Breit kommen zwölf [Fehlerübergänge](faults.md) hinzu. Bei nur 24
Zählschritten bleibt bei Fahrt zusätzlich `0xec26 × 0xe436`.
Die Zählerbedingungen sind hinreichend. Der Anteil solcher Zustände
im realen Druck ist unbekannt. Die Zahlen werden nicht mit den
Ergebnissen der [direkten Queue-Übernahme](zqueue_run.md) addiert.

Nach der [Wiederholung des Hauptberichts](progress.md#wiederholen)
im Verzeichnis `research/task0032-ports` ausführen.

```sh
python3 -B joint/wait_counter.py "$W/source" "$W/fortschritt.json"
python3 -B -m unittest joint.wait_counter_test
```

`conditional=True`, `releaseProof=False`.
