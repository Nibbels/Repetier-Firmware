# X44 · Vorlauf zum TX vor dem Z-Test

Hat seit dem ersten NOP ein autonomes COMPA (A) stattgefunden,
liegt sein nächstes Flag bei TX an `0xec24` **frühestens 176 Takte**
in der Zukunft. An `0xec26` sind es mindestens 91. Das gilt bei
warmem Vorlauf auch für einen späteren TX im selben Timer1, mit
COMPB (B), Überlauf (O) und einer tatsächlichen Korrekturflanke.

Der [Prüfer](wait_prefix.py) rechnet ab der Auswahl von Timer1 auf
Arduino #2995. Er verwendet den [regulären Bewegungspfad](step_any.md)
mit den dortigen Speicher- und Zeitbedingungen bis zur ersten RX-Lücke.
Die Ausgabe `afterA` setzt ein A zwischen dem ersten NOP und dem
betrachteten TX voraus. Ohne dieses A gilt nur die Zeitgrenze
`fromFirst` ab NOP. Der Nachweis der [Frist nach dem Warten](wait_deadline.md)
und die übrigen Bedingungen nach TX bleiben gesondert erforderlich.

## Eintritt und Korrektur

Bis zu beiden Tests des Direktfahrzustands stimmt der vollständige
Vorgängergraph mit dem [Eintritt zu STEP](step_grant_entry.md) überein.
Damit gelten Restzeit und Terminalbyte null sowie höchstens 196 Takte
von der Vektorauswahl bis `0xe7a4`. Ohne Aufruf bei `0xe604` sind es
170. Die acht Takte für Eintritt und Sprung zählen mit.

Vom ersten NOP bis `0xec14` vergehen höchstens 68 eigene Takte, auch
mit der zusätzlichen Öffnung bei `0xe7ba`. Der gesperrte Abschnitt
bis `0xec1e` kostet höchstens 621 Takte. Ohne den Schrittbefehl
`0x311e8` bleiben 504. Jeder Weg über diesen Befehl schreibt auch
den Zeitstempel ab `0x31248`. Von `0xec1e` bis TX kommen drei oder
vier eigene Takte hinzu.

| TX | Flanke | Eigene Takte ab NOP | Mit allen Diensten | Ab A-RETI | Nächstes A frühestens | Phasen bei freien B/O-Flags |
|---|---|---:|---:|---:|---:|---:|
| `0xec24` | erlaubt | 692 | 2.376 | 2.145 | 176 | 688 |
| `0xec24` | ausgeschlossen | 575 | 2.259 | 2.028 | 293 | 1.156 |
| `0xec26` | erlaubt | 693 | 2.461 | 2.230 | 91 | 348 |
| `0xec26` | ausgeschlossen | 576 | 2.344 | 2.113 | 208 | 816 |

Bis TX gibt es neun bzw. zehn mögliche frühere Auswahlen. Für die
warme Rechnung dürfen die B- und O-Flags am ersten NOP schon bis zu
1.523 Takte alt sein. Die Grenze verlangt kein Alter der RX-Bytes.
Bis zur ersten Wiederholung von A, B oder O kosten diese drei Dienste
höchstens 231, 837 und 85 Takte. Hinzu kommen [ein Timer3 bis 111](later.md)
und für die übrigen Plätze je höchstens 84. Schon die längste Zeile
erfüllt `1.523 + 2.461 < 4.096`. Eine zweite Auswahl von B oder O
passt also nicht mehr hinein. Seit dem ersten A-RETI bleiben höchstens
`2.461 − 231 = 2.230` Takte, weil die obere Rechnung einen ganzen
Dienstplatz für A reserviert hat. Auch ein zweites A ist ausgeschlossen.

Es gelten die [Bedingungen der autonomen E-Uhr](../advance/spacing.md)
bei I = 36 einschließlich gültiger vollständiger Folgeprogrammierung
und Flaglöschung beim früheren A. Das nächste Flag folgt frühestens
2.321 Takte nach RETI. Der Graph bis TX enthält keine der vier
Stellen für den Wiederanlauf. **Bis zur beanspruchten Frist nach TX**
sind ein Wiederanlauf mit anderem oder altem Ziel, ein kürzerer Rest,
Intervallwechsel und fremde Neuprogrammierung ebenfalls auszuschließen.

Die letzte Spalte zählt unter den 10.196 gemeinsamen Phasen diejenigen,
in denen bei anfangs freien B- und O-Flags bis TX auch kein neuer
B- oder O-Treffer möglich war. Für den Abstand p zum nächsten O
beträgt das Alter des letzten O `16.384 − p`, das Alter des letzten
B ist `4.096 − (1 + (p + 63) mod 4.096)`. Beide Alter müssen größer
als die ganze Dauer einschließlich aller Dienste sein.

## Engere Zeiten ohne B und O

Die folgenden Zeilen setzen voraus, dass vom ersten NOP bis TX weder
B noch O bedient wurde. Die Phasenbedingung oben ist eine hinreichende
Möglichkeit dafür. Bei jedem Wertepaar steht `0xec24` zuerst.

| Ältestes RX am NOP | Timer3 | Flanke | Ab NOP | Ab beliebigem A-RETI | Ab A-RETI bei A ab `0xec14` |
|---|---|---|---:|---:|---:|
| 201 | möglich | erlaubt | 1.438 / 1.439 | 1.207 / 1.208 | 901 / 984 |
| 201 | möglich | ausgeschlossen | 1.243 / 1.322 | 1.012 / 1.091 | 784 / 867 |
| 201 | keiner | erlaubt | 1.327 / 1.328 | 1.096 / 1.097 | 872 / 873 |
| 201 | keiner | ausgeschlossen | 1.132 / 1.133 | 901 / 902 | 755 / 756 |
| 968 | keiner | erlaubt | 1.409 / 1.410 | 1.178 / 1.179 | 872 / 955 |
| 968 | keiner | ausgeschlossen | 1.214 / 1.215 | 983 / 984 | 755 / 838 |

Ein früherer TX benötigt eine tatsächliche Schreibung. Bei n solchen
Diensten kosten diese im [Ring ohne Nachfüllen](txready.md) zusammen
höchstens `78 × n + 6`. Für n > 0 muss das letzte Byte bis zur
Auswahl des Ziel-TX ins Schieberegister gelangt sein. Dafür braucht
es mindestens `42 + (n − 1) × 640` Takte. Bei r vorigen RX muss bis
zum Ende des Ziel-TX einschließlich des anfänglichen Rückstands Platz
für r Abstände zu je mindestens 640 Takten sein. Das Zielbyte endet
in diesem TX von höchstens 84 Takten. Die Prüfung zählt alle so
zulässigen Dienstanzahlen. Nach einem A bei `0xec14` oder später
bleiben nur die dicht aufeinanderfolgenden Öffnungen ab `0xec1e`.
Selbst vier Dienste zu 111 und vier eigene Takte reichen dort nicht
für zwei frühere TX vor dem betrachteten TX.

## Anwendung auf den Zähler

Bei durchlaufendem TCNT1 ohne Fremdzugriff lässt sich zum Zählerstand
am ersten NOP die Spalte „Ab NOP“ addieren. Ein früheres Rücksetzen
kann die Obergrenze nur senken. Für einen Stand bis 201 genügt etwa
eine freie [Auswahl unmittelbar vor dem IN](step_third_clock.md) bei
`0xe436` mit regulärer Flagbildung. Es zählen vier Takte Unsicherheit,
einer für das IN und 196 bis zum NOP. Ohne den Aufruf bei `0xe604`
genügen dort 175. Eine freie Auswahl setzt voraus, dass der frühere
Treffer dort bereits hätte gewinnen können. Ein alter verdeckter
Treffer ist dadurch nicht abgedeckt.

* Bei TCNT1 und RX-Alter jeweils bis 201 am NOP und ohne B, O und
  Timer3 bleibt TCNT1 bei TX bis 1.529. Mit A ab `0xec14` beträgt
  das Alter seit dessen RETI höchstens 873, ohne Flanke genügt jedes
  A seit dem ersten NOP mit Alter höchstens 902. Beides liegt unter
  den Altersgrenzen 913 bzw. 934 für 1.408 bzw. 1.387 Takte Abstand.
* Ohne Flanke darf auch Timer3 hinzukommen, wenn A ab `0xec14`
  gewählt wurde. Dann genügen 1.523 für TCNT1 und 867 für das Alter.
* Bei TCNT1 bis 175 am NOP und bis zu 968 Takten RX-Rückstand ohne
  B, O und Timer3 bleibt TCNT1 bis 1.585. Bei `0xec26` mit Flanke
  sind die 955 Takte Alter aus dieser Zeile allein zu viel.

Die [Gegenproben](wait_prefix_test.py) setzen die vier Sonderdienste
auf alle verfügbaren Plätze, zählen die Phasen vom letzten Überlauf
aus und prüfen beide Seiten der TX- und RX-Grenzen. Aus
`research/task0032-ports` mit den [Referenzeingaben](../solo_auto.md#wiederholen)
und aktiven Assertions ausführen.

```sh
python3 -B -m unittest joint.wait_prefix_test
python3 -B joint/wait_prefix.py "$W/source" "$W/2995.zip"
```

Die Bedingungen beschreiben zulässige Vorgeschichten. Ihre tatsächliche
Häufigkeit ist offen. `conditional=True`, `releaseProof=False`.
