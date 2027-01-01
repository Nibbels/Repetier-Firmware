# X44 Solo · Reglerarbeit vor der ersten Heiz-CLI

**Der Regler benötigt in den 402 heißen Durchgängen 6.690 bis
6.734 eigene CPU-Takte.** 6.704 gilt für den einzelnen beobachteten
N58-Fall. Bei der Übertragung auf die
[bedingte X-Rechnung von D](https://github.com/Nibbels/Repetier-Firmware/blob/c2775f75e1cf1b2a59b3c581f9e7024d47234277/research/task0032-ports/parallel/d/credit_x.md)
reicht bereits F ≥ 6.637 ohne früheres X, **wenn** die unten
genannten Sende- und Öffnungsbedingungen belegt sind. Die
[sechs Fahrten](reloc_bound.py) enthalten keinen solchen konkreten
TX-Schnitt vor der Heiz-CLI.

## Eigenzeit F in #3006 und #1442

R ist der Eintritt in `Extruder::manageTemperatures` bei 0x3516a.
Bis unmittelbar vor 0x2bcb0 zählt der [Prüfer](reloc_fg.py) die
Vordergrundarbeit, einschließlich der Wiederaufnahmebefehle. Er
teilt die Zeit nach dem jeweils laufenden Vektor auf. Unabhängig
davon zieht er die Vereinigung aller Interruptintervalle von der
verstrichenen Zeit ab. Beide Werte stimmen für jedes
[positive Paar](reloc_service.md) überein.

| F in Takten | 6.690 | 6.698 | 6.702 | 6.704 | 6.708 | 6.710 | 6.734 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Anzahl | 1 | 211 | 6 | 116 | 4 | 58 | 6 |

Die letzten 40 eigenen Takte sind für einen positiven Aufruf von
`HAL::setHeaterDuty` auf Kanal null direkt übertragbar. Von 0x2bc56
bis vor CLI sind es bei intaktem r1 dreizehn PUSH, zweimal IN, CPI,
nicht genommener BRCC, MOVW, zwei MOV, CPSE ohne Überspringen,
RJMP, LDI, CPSE mit Überspringen eines LDI und IN SREG.
Der Prüfer bindet die Maschinenbytes beider ELF. Davor hängen
Reglerzweige und Rechenzeiten von Messwert, Altersprüfung, vorherigem
PID-Zustand, Zeitdifferenz, Sättigung und Entkopplungsprüfung ab.
Aus den Quellbedingungen für eine positive Freigabe allein folgt
keine der beobachteten Untergrenzen für den gesamten Weg.

| Fahrt | Paare | Mit früherem X | Davon F + 680 ≥ 7.377 | F + alle früheren Timer1-Eigentakte ≥ 7.377 |
|---|---:|---:|---:|---:|
| steady | 62 | 28 | 28 | 53 |
| fault | 62 | 27 | 27 | 53 |
| aligned | 68 | 27 | 27 | 66 |
| pause | 69 | 28 | 27 | 60 |
| ack | 70 | 24 | 24 | 56 |
| gap | 71 | 29 | 29 | 62 |
| Summe | 402 | 163 | 162 | 350 |

Ein früherer Timer1 ist vor der Heiz-CLI vollständig zurückgekehrt.
Eine Rückkehr unmittelbar zur CLI bleibt unberechnet. In den
163 Fenstern liegen 991 X-Pulse mit SBI bei 0x37022 und CBI bei
0x37324. Jeder zugehörige Timer1 kostet in diesen Aufnahmen nach
Abzug verschachtelter Vektoren mindestens 1.021 Takte. Die Spalten
prüfen nur den Arbeitsanteil der Ungleichung. Ein X-Puls allein
belegt weder den Queue-Kontext noch die übrigen Voraussetzungen
des betrachteten TX-Schnitts.

* Bei `pause` beginnt Durchgang 31 bei 164.083.036, die Heiz-CLI liegt
  bei 164.092.663. Die 9.627 Takte bestehen aus 6.690 Vordergrund,
  2.260 für den früheren X-Aufruf, 597 für COMPB und 80 für den
  Überlauf. 6.690 + 680 verfehlt das Kriterium um sieben. Bereits
  der tatsächlich ausgeführte X-Aufruf genügt. Hier sind keine
  TX-Bytes vorgemerkt.
* Zwischen N58 und N59 liegt ausschließlich der
  [bereits bekannte Durchgang](reloc_grant.md) in `aligned`.
  Ab R = 156.066.079 sind es 6.704 eigene Takte, 2.492 in Timer1
  ohne X, 328 in RX, 1.171 in TX und 669 in COMPB. Alle vier
  restlichen Byteenden liegen bei +39 bis +1.959. Der dort gemessene
  Timer1-Anteil darf für eine andere Vorgeschichte nicht eingesetzt
  werden.

## Hinreichende Bedingungen bei anderer Vorgeschichte

Es gelten [Cs gesunder N58-Ablauf](https://github.com/Nibbels/Repetier-Firmware/blob/404ae8b6a2d17951b857734d9808f48faa2e1c85/research/task0032-ports/parallel/c/credit_bound.md)
und Ds Schnitt vor 0x2c07a im produktiven X-Weg. Dieser Timer1
unterbricht den Vordergrund unmittelbar vor 0x2bcb0. RX ist am
Schnitt leer, alle vorher fälligen Abschlüsse seit R sind regulär
vollständig bedient und COMPB ist im 4.096er-Raster bezahlt.
Keine zusätzlichen Hostpausen oder Wiederholungen ab N58.
Die erste TX-Auswahl für ok 58 braucht mindestens 2.146 Takte ab
Ende von N58. Mit g ≥ 67 liegen die höchstens 18 Enden bis N63
bei höchstens +11.252 ab R. Für 18 Enden bleibt als erste Phase
höchstens 372. Für höchstens zwei verbleibende Enden verlangt D
F + W ≥ 7.377. W zählt ausschließlich gesondert belegte Arbeit
zwischen R und dem Schnitt. RX, COMPB und der aktuell unterbrechende
Timer1 sind bereits in Ds Rechnung enthalten.

* Ohne weitere Arbeit genügen 7.377. Mit einem früheren vollständigen
  [Queue-X-Weg](https://github.com/Nibbels/Repetier-Firmware/blob/c2775f75e1cf1b2a59b3c581f9e7024d47234277/research/task0032-ports/parallel/d/x_prior.md)
  ab 680 sind es 6.697. Bei F = 6.690 erzwingt unter Ds
  Timerbedingungen P0 ≤ 5.679 eine frühere Auswahl. Der Typ dieses
  Aufrufs ist gesondert zu zeigen. Für einen vollständigen produktiven
  Aufruf auf der [aktiven E-Linie mit Advance](reloc_credit.md)
  gelten unter den dortigen Voraussetzungen sogar 801 eigene Takte
  als Untergrenze. Dann genügen 6.576.
* Seien bei R mindestens 84 Bytes hinter ACK58 veröffentlicht und
  höchstens zwei Bytes zusätzlich zum Ring in der Hardware. Bei
  bis zu 13 Bytes im Ring gilt g ≥ 69. Dann reichen schon 6.261
  eigene Takte. Bei 14 oder 15 Bytes gilt g ≥ 67. In diesem Fall
  kann die Arbeit von zehn vollständigen Schreib-TX mit jeweils
  mindestens 74 Takten ausreichen, auch ohne früheres X.

Dafür muss UDRIE bis zum Senden dieser Bytes aktiv bleiben. Es
gelten die [Öffnungsbedingungen](grant_bound.md) für denselben
Reglerweg ohne künstliche Sperren. Auf der in Vordergrundtakten
gemessenen Zeitachse bleiben zunächst 640 Takte frei. Für höchstens
neun Schreib-TX werden zusätzlich neun beliebig platzierte
geschlossene Intervalle der Breite 640 zugelassen. Bleiben mindestens
85 verschiedene mögliche Auswahlstellen unbedeckt, dürfen selbst
neun davon auf dieselben TX entfallen. Die übrigen 76 benötigen
verschiedene andere Auswahlen mit mindestens 61 Takten.

* Bei mindestens zehn Schreib-TX reichen 6.637 + 740 = 7.377.
* Andernfalls liegt der Schnitt frühestens bei 6.637 + 76 × 61
  = 11.273, also nach dem letzten möglichen Ende von N63. Diese
  zweite Rechnung steht für sich. Sie darf insbesondere nicht mit
  den in D bereits angesetzten RX- und B-Diensten addiert werden.

Für 384 der 402 Paare liegt die zusätzliche Aufzeichnung
`.open` vor. Die ersten drei heißen Durchgänge je Fahrt liegen
davor. Bei 4.157 bis 4.188 Stellen bleiben selbst nach optimaler
Abdeckung mindestens 132 unbedeckt. Unter Beibehaltung der übrigen
Positionen dürften daher bis zu 47 Stellen entfallen. Nur bei
`aligned` im N58-Durchgang sind tatsächlich 15 Bytes und aktives
UDRIE vorhanden. Bei anderer Vordergrundarbeit müssen F und die
offenen Stellen erneut begründet werden. Auch die 84 Bytes und
die Belegung bei R müssen aus derselben Vorgeschichte stammen.
Für N64 und spätere Freigaben ist die eigene Kreditprüfung nötig.

## Wiederholung

Ab `research/task0032-ports`, CPython mit aktiven Assertions und
den Voraussetzungen von [reloc_grant](reloc_grant.md).
`D` bezeichnet `parallel/d` auf c2775f75. A und N sind die beiden
Originalarchive. Der Prüfer bindet das Modul von D, beide X44-ELF
und beide Sätze von je 21 Spuren. Die optionale Einzelauflistung
bleibt außerhalb von Git.

```sh
export PYTHONPATH="$PWD/parallel/a:$PWD${PYTHONPATH:+:$PYTHONPATH}"
python3 -B parallel/a/reloc_fg.py "$PILOT_RAW" "$NATIVE_RAW" "$D/x_required.py" "$A" "$N" --events "$OUT/fg.json"
```

SHA-256 der elf Ergebniszeilen mit LF
`f6a4874db4c474586fcbc91054b6bc0ac68410eb6807dcbcade39c54a5c8983f`.
