# X44 · Restzeit und langer Auftrag vor der Heizfreigabe

Bei TX an `0xe802` beträgt der Auftrag **bereits mindestens 3.000**.
Bei `0xe7f6` genügt dafür eine Restzeit von **mindestens 3.001**.
Für beide Stellen lässt eine Z-Zeitbasis bis 3.002 oder die
Nullrückgabe der Z-Fristberechnung die ersten 3.000 Takte bestehen.
Die Zeitbasis darf nach einer tatsächlich ausgegebenen Flanke im
selben Timer1 mit höchstens null angesetzt werden, sofern die
gespeicherte Zeit bis zur Fristberechnung erhalten bleibt.

Die Tabelle bezieht sich auf Arduino #2995, TX bis 84 und die
unterbrochene Heizfreigabe bei `0xe438`. A und T bezeichnen die
frühesten zugelassenen Auswahlen von Timer0-COMPA und Timer1 ab TX.
Die T-Werte sind Eingaben aus der getrennten Prüfung der Reihenfolgen.
Der [Prüfer](wait_resume.py) rechnet sie in hinreichende Zählerstände
um. Die beiden Werte je Zelle gehören zu `0xe7f6` und `0xe802`,
in dieser Reihenfolge.

| Modell | A ab | T ab | TCNT1 bei TX bis | Alternativ bei `0xe83c` bis | Bei `0xe83c` über `0x3108e` bis |
|---|---:|---:|---:|---:|---:|
| Fortgesetzte Fahrt | 1.537 | 1.106 / 1.100 | 1.890 / 1.896 | 2.057 | 2.242 |
| Breit | 1.537 | 1.127 / 1.121 | 1.869 / 1.875 | 2.036 | 2.221 |
| Fortgesetzte Fahrt | 1.409 | 1.190 / 1.184 | 1.806 / 1.812 | 1.973 | 2.158 |
| Breit | 1.409 | 1.295 / 1.289 | 1.701 / 1.707 | 1.868 | 2.053 |

Vorausgesetzt sind dieselben [CTC- und Zeitbedingungen](wait_deadline.md)
wie beim Warten über `0xecda`. Dazu gehören der vorläufige TOP 61.000,
ein durchlaufender Timer mit einem Schritt pro CPU-Takt, rechtzeitige
Übernahme des endgültigen TOP, freie abschließende Flagtests bei
`0xe858` und `0xe862`, kein verdeckter Treffer und keine fremden
Eingriffe. Die Addition von 128 muss ohne Überlauf bleiben. Die
Register-, Speicher- und Stackbedingungen des regulären Bewegungspfads
gelten auch für frühere Dienste.

## Grenzwerte für einen beliebigen Auftrag

Für den Zähler C bei TX sei `M = C + T + 4`. Die vier Takte decken
wie im [Zählernachweis](timer.md) die Unsicherheit ab. Für M bis
32.768 genügen folgende Bedingungen zusammen.

* **Restzeit W bei `0xe7f6` mindestens M + 1 oder Auftrag D bei
  `0xe802` mindestens M**, je nach TX-Stelle. Gemessen wird jeweils
  der wirksame Wert in r12 bis r15. Ab `0xe7f8` setzt der Restweg
  D auf W − 1. Die beiden unterbrechbaren Zugänge zu `0xe802` führen
  hingegen direkt vom vorzeichenlosen Vergleich mit 3.000 über
  `0xe8f6`. Bei D unter 65.280 übernehmen die Befehle ab `0xe808`
  den Wert D. Ab 65.280 verwenden sie 32.768. Beides liegt bei
  erfüllter Bedingung mindestens bei M.
* **Z-Zeitbasis B höchstens 6.002 − M oder Nullrückgabe**. Bei
  bekannter Stufe L darf die Grenze um L × 3.001 steigen. Die
  [verknüpfte Rechnung](wait_deadline.md) liefert im positiven Fall
  mindestens `(L + 2) × 3.001 − B`. Das Minimum mit dem bisherigen
  Auftrag erreicht so ebenfalls M. Die Auswahl des größeren Wertes
  aus diesem Minimum und der letzten Probe plus 128 erhält die Frist.

Die drei unterbrechbaren Kontexte beginnen mit CLI. Eine weitere
Auswahl vor der letzten Probe ist ausgeschlossen. Ab CLI beträgt
die kürzeste eigene Zeit bis zur Probe 106 bzw. 100 Takte.
Über den positiven Rückweg `0x3108e` sind es 291 bzw. 285.
Mit mindestens 61 Takten für TX erklären diese Zeiten die beiden
letzten Spalten. Die um sechs Takte kürzere Frist bei `0xe802`
gleicht genau die kürzere Ausführung aus.

Bis einschließlich RETI genügen ab CLI 505 bzw. 499 Takte. Selbst
TX + diese ganze Zeit + 128 bleibt unter jedem der T-Werte. Bei
erfüllter Z-Bedingung liegt die frühere Probe bei `0x31008` also
noch vor der berechneten Frist. Die Ausweichrechnung bei `0x31090`
entfällt. Dann genügen **498 bzw. 492** eigene Takte und bei D unter
65.280 sogar **494 bzw. 488**. Die Tabelle verwendet weiterhin die
ursprünglichen T-Anforderungen.

## Welcher Vorgänger sichert die Restzeit?

Beim [vorherigen aufgeteilten Auftrag](zpath_split.md) ab 65.280
genügt eine letzte Probe bis 61.002 und ein freier Abschlusstest.
Die Z-Korrektur kann die ersten 32.768 Takte nur verkürzen. Nach
der Anhebung auf mindestens die Probe plus 128 ist der tatsächliche
TOP somit höchstens 61.130. Die Subtraktion ab `0xed1e` schreibt
über `0xe92e` mindestens **4.150 Takte** Restzeit ab SRAM `0x04ff`.
Bei einer Probe bis 32.640 bleiben sogar mindestens 32.512.
Die Gutschrift verlangt, dass diese Restzeit bis zum Laden bei
`0xe6fe` erhalten bleibt. Ein Abbruch der Wartezeit vor `0xe7c4`
führt aus der betrachteten Klasse. Ein voriger Auftrag unter 65.280
kann dagegen eine sehr kleine Restzeit liefern. Bei D = 3.000 und
wirksamem TOP 2.999 bleibt nur ein Takt.

Für `0xe7f6` nach einer solchen Aufteilung lässt sich auch der
Zählerstand weiter fassen. Bis zum ersten NOP kosten Eintritt und
gesperrter Weg höchstens 374 Takte. Ab dort sind es höchstens
696 eigene Takte und zehn mögliche Auswahlen. Die
[warme Vorlaufrechnung](wait_prefix.md) mit anfangs höchstens
1.523 Takten B- und O-Flagalter ergibt zusammen höchstens 2.464.
Bei freier [Auswahl vor dem IN](step_third_clock.md) bei `0xe436`
mit regulärer Flagbildung folgt
`C ≤ 4 + 1 + 374 + 2.464 = 2.843`. Selbst für T = 1.295 bleibt
M damit bis 4.142. **4.143 Takte Restzeit und B bis 1.860 genügen.**
Der aufgeteilte Vorgänger erfüllt die erste Bedingung. Die zweite
folgt etwa aus der Korrekturflanke bei `0x311e8` im jetzigen
Restauftrag. Der Weg zu TX führt dann über den Zeitstempel bei
`0x31248`. Die Fortschreibung vor dieser Flanke spielt dafür
keine Rolle.

## COMPA vor TX

Für die [autonome E-Uhr](../advance/spacing.md) bei I = 36 gilt
ab dem letzten geeigneten A-RETI ein Abstand von mindestens 2.321.
Vorausgesetzt sind die vollständige Folgeprogrammierung und der
Ausschluss eines vorzeitigen Wiederanlaufs, Intervallwechsels oder
fremder Schreibzugriffe bis zur beanspruchten Frist.

* A bei `0xe7f4` bzw. `0xe8f6` lässt einen bzw. zwei eigene Takte
  bis TX. Das nächste A folgt frühestens bei 2.320 bzw. 2.319.
* A bei `0xe7f2` bzw. `0xe8f4` lässt eine weitere Öffnung zu.
  Selbst mit einem warmen COMPB von 837 Takten bleiben mindestens
  1.482 bzw. 1.481 Takte. Damit ist die Zeile für A ab 1.409 anwendbar.

Der Lauf wiederholt die verknüpfte Prüfung des Z-Termins,
prüft fünf einzeln veränderte Operanden und begrenzt die Rückwege
aller drei Kontexte. Die [Tests](wait_resume_test.py) prüfen beide
Seiten der Frist-, Aufteilungs- und Restzeitgrenzen. Ab
`research/task0032-ports` mit aktiven Assertions ausführen.

```sh
python3 -B -m unittest joint.wait_resume_test
python3 -B joint/wait_resume.py "$W/source" "$W/2995.zip"
```

Ob die jeweiligen Vorgeschichten im gesamten Druck eingehalten
werden, bleibt offen. `conditional=True`, `releaseProof=False`.
