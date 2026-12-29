# X44 · Timer1 an der letzten Öffnung vor dem E-Test

Im Arduino-Bild #2995 sind bei TX bis 84 drei weitere Paare mit
`0xe7a8` abgedeckt. Bei TX bis 74 sind es die ersten beiden. Die
[Prüfung](zpath_retry.py) setzt beim [Nachlauf](verification.md) an.
`0x1331e` überlappt den [EEPROM-Nachweis](restore_idle.md).

| Vordergrund | Noch offene Phasen bei TX bis 84 vor der Prüfung | Danach |
|---|---:|---:|
| `0x1331e` | 10.196 | 0 |
| `0x22b16` | 10.196 | 0 |
| `0x32fe0` | 9 | 0 |

Mit den zusätzlich berücksichtigten Stellen `0xe436`, `0xf08a` und
`0x2b4f6` entfallen breit 20.821 Paar-Phasen bei TX bis 84 und 20.814
bei TX bis 74. Bei fortgesetzter Fahrt sind es 20.823 und 20.750.
Alle vier Zeilen gelten ohne zusätzliche COMPA-Frist. Diese Zahlen sind
einzelne Beiträge mit möglichen Überschneidungen.

## Warum der vorherige Timer1 die Uhr nicht beliebig lange blockiert

Betrachtet werden die [frühen Rückwege](../solo_tx_retry.md) über
`0x2d216`. Vor dem unterbrochenen Vordergrundbefehl lag bereits eine
Auswahl vor dessen Vorgänger. Zwischen den Auswahlen liegen höchstens
ein Dienst und ein Befehl. In keinem der sechs Fälle löscht der
wiederaufgenommene Befehl die Restzeit oder ändert die Timer. Der
Timer1-Vektor hat Vorrang. Ein schon bei der vorigen Auswahl sichtbares
Flag hätte den damaligen Timer1 ausgelöst und wäre quittiert worden.

Am Schritt testet der alte Timer1 eine Restzeit von null. Er kann sie
hier auch nicht selbst bei `0xe76a` gelöscht haben. Die regulären Tests
bei `0xecec` und `0xecf4` verlangen freie Stopp- und Pausenbedingungen.
Der frühere Test bei `0xe718` ruft dieselbe Funktion auf, der bei
`0xe728` liest dasselbe Pausenbyte. Bei `0xe888` oder `0xe8b6` muss der
bei `0xe87a` gelesene Direktzustand null sein. Dazwischen kann ihn kein
anderer Vektor auf null setzen. Die möglichen Schreibwerte bei
`0x2223a` sind 3, 8, 9 oder 10. Daher war auch das Byte bei `0xe720` null.

Ein unmittelbarer Vorgänger vom Typ Timer1 hätte beim zweiten Flagtest
eine positive Restzeit gespeichert, wenn schon eine weitere Gleichheit
anstand. Das folgt aus der Addition von eins und der unten geprüften
Sollwertgrenze. Nach dem Flagtest bleiben höchstens 64 gesperrte
Graphzustände. Die Wege ganz ohne diese Tests haben zusammen 174
gesperrte Zustände. Beide Teilgraphen sind azyklisch. Selbst fünf Takte
pro Zustand und zehn für den Eintritt liegen unter den 1.567 Takten
des längsten anderen Dienstes.

Bis TX bei `0xe7a8` folgen im alten Timer1 höchstens 236 Zustände und
zwei fremde Dienste. Damit liegt die Uhr bei der Auswahl von TX unter
6.000. Die Summe ist `4 + 1.567 + 5 + 10 + 236 × 5 + 2 × 1.567 = 5.900`.
Sie schließt vier Takte Unsicherheit ein. Eine spätere Rücksetzung
durch Vergleich kann den Zähler nur verkleinern.

## Obergrenze des Sollwerts am Vorgänger

Die Quellprüfung bindet die zwölf geprüften Dateien an die Fassung von
#2995. Sie prüft die Zahlenbereiche der folgenden Rückgaben. Die
Zuordnung der Rechenwege beruht auf einer Durchsicht dieser Quellfassung
mit den bisherigen Voraussetzungen für gültige Objekte, Arithmetik,
Register und Speicherbesitz.

- Bei der Queue liefern die beiden Tabellen von `ExactQueuedPeriod`
  16-Bit-Werte. Die kurze Division ab 489 liefert höchstens 65.536.
  Unter 489 beträgt die Grenze 32.000.000. Bei
  `reductionRestFloor` ist der größte Zähler 31.250 × 65.535. Die
  Division rundet auf, bei Nenner null liefert die Funktion null.
  `stepIntervalTicks` startet bei 10.000 und übernimmt nur Ergebnisse
  dieser Periodenrechnung. Einschließlich eines einzigen 16-Bit-Ankers
  in `performMove` oder `finishQueuedSegment` ergibt sich höchstens
  **2.048.034.285**. Auch der Rückgabetyp signed long deckt das ab.
- Die Direktfahrt begrenzt `armDirectStep` auf 32.000.000. Die
  vorbereitete Periode aus `PreparedDirectProfile` und die Scanperiode
  aus `CPUDivU2` bleiben jeweils unter oder bei 16.000.000. Für
  `guardedIntervalTicks` gelten derselbe Anfangswert von 10.000 und
  diese beiden Periodenpfade. Der 16-Bit-Anker kommt höchstens einmal
  hinzu. Die kleinste Periode 512 übersteigt den Abzug von 51.
- Für Z- und Guard-Wiederholungen genügen zwei 16-Bit-Werte. Die
  Zeitbasis beträgt mindestens −65.535 nach einem Puls und wächst bis
  zur Sättigung. Bei einer offenen Gleichheit wird der frisch gelesene
  Zähler zur 16-Bit-Periode addiert. Die Prüfung am Guard blendet
  negative Fristen aus. Die festen Rückgaben bis einschließlich des
  Aufwärmens liegen bei höchstens 100.000.
- Auf dem Fortsetzungsweg ist die Restzeit vor der Subtraktion
  ungleich null. Ihr Maximum liefert als Sollwert `0xfffffffe`.
  Die nachfolgende Addition von eins stellt selbst dann eine von null
  verschiedene Restzeit her.

## Geschriebener TOP und neuer Timer1

Der Prüfer kontrolliert für jede untersuchte Auswahl, dass selbst
6.000 plus alle bis dahin möglichen Dienste und eigenen Zeiten kleiner
als 32.768 bleibt. Der vorläufige TOP von 61.000 ist wirksam. Beim
Aufschub mit Z-Frist ist die Korrekturfrist für den aktiven Eintrag
null. Bei Aufteilung der Anforderung gilt daher TOP mindestens 32.768.
Ein bereits gesetztes Flag hätte schon `0x2d278` zum anderen
Wiederholungsweg gelenkt. Bis zum zweiten Test entsteht keine weitere
Gleichheit. Der aufgeteilte Weg scheidet damit erst ab einem neuen
Timer1 aus. Auch die Auswahlzeit dieses neuen Timer1 bleibt unverändert.

- Bei Restzeit null braucht die Z-Frist ohne Aufteilung höchstens 382
  Takte. Wie in der [Prüfung des Zähleralters](../solo_auto_scanentry.md)
  entfallen drei Sättigungstakte im Folgeeintritt. Es bleiben 379.
- Bei positiver Restzeit hat ein gesetztes Flag beim Z-Test die
  [Markierung](../solo_tx_null.md) erzwungen. Sie spart 42 Takte am
  Folgeeintritt. Von 381 bleiben 339. Der E-Aufschub kostet höchstens
  285. Ohne gesetztes Flag deckt bei der Z-Frist ohne Aufteilung der
  endgültige TOP den Sollwert vollständig ab.

Die bisherigen 386 Takte ab `0x2d216` enthielten ab dem Folgetimer
schon einen gemeinsamen Abschlag von vier Takten. Die neuen Abschläge
gegenüber dieser Rechnung sind daher drei bzw. 43 Takte. Die Aussage
endet an der ersten RX-Lücke. `releaseProof=False`.

## Gegenprüfung

Mit den [geprüften Eingaben](verification.md) aus
`research/task0032-ports` ausführen. Die Archivprüfung verwirft sechs
veränderte Operanden. Die Tests öffnen die drei Paare neu und vergleichen
die Präfixsuche mit allen 210 Reihenfolgen. Sie prüfen außerdem einen
verspäteten Eintritt und den ausgeschlossenen Sollwert `0xffffffff`.

```sh
python3 -B joint/zpath_retry.py "$W/source" "$W/observer" "$W/2995.zip" "$W/cache"
python3 -B -m unittest joint.zpath_retry_test
```
