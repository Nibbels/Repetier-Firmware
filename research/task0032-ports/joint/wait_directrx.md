# X44 · Welche Interrupts die Bestätigung tatsächlich aufhalten

**Auch bei N20 und N21 reichen die 608 Takte je TX im weiteren
Zeitbudget `mixed`.** Unter den [Bedingungen für den Parser](wait_ackgap.md)
und mit regulären Timer1-Eintritten ist die alte Antwort vor jeder
der sechs Veröffentlichungen N16 bis N21 aus dem Software-Ring
entnommen. Dafür genügt die Obergrenze von 640 Takten ab dem
UDR-Schreiben bis zur nächsten Sendebereitschaft. Die genauere
Schieberegel mit 566 Vordergrundtakten kann hier entfallen.

## Ein Vordergrundpunkt kostet mindestens einen anderen Dienst

Der [Prüfer](wait_directrx.py) nimmt wie bisher an, dass mindestens
ein altes Byte bis zur nächsten Veröffentlichung im Ring liegen
bleibt. TX bleibt freigegeben. Die [Projektion](wait_column.md)
lässt die ersten 640 eigenen Takte jedes produktiven Aufrufs weg.
Jeder Schreib-TX verdeckt höchstens ein geschlossenes Intervall
von 608 weiteren Vordergrundtakten einschließlich seines Auswahlpunkts.
Darin sind die 32 Takte zwischen dem Schreiben und RETI bereits
abgezogen. Ein unterbrochener Vordergrund steht während aller
eingeschobenen Dienste auf demselben eigenen Zeitwert.

An jedem noch unbedeckten Auswahlpunkt ist UDR frei. Drei Fälle
genügen für die Zählung.

1. Gewinnt COMPA, COMPB, Überlauf oder RX, zählt der Dienst selbst.
2. Gewinnt Timer1 und führt darin ein TX aus, hat dessen Intervall
   den Vordergrundpunkt schon erfasst. Der Fall widerspricht der
   Auswahl eines unbedeckten Punkts.
3. Gewinnt Timer1 ohne TX, muss an seiner ersten Öffnung ein anderer
   Dienst vor TX gewinnen. Der Timer1 selbst ist gesperrt. Es zählt
   der dort ausgewählte Dienst.

Zwei verschiedene Vordergrundpunkte können nicht denselben Dienst
beanspruchen. Der Timer1 zählt demnach weiterhin **voll zur Laufzeit**,
aber bei der Zahl der unbedeckten Punkte reichen die vier anderen
Interruptarten. Das gilt auch bei verschachtelter Bedienung.

## Welche Timer1-Eintritte geprüft sind

Die vier Programme haben dieselben 190 Graphzustände bis zur ersten
Auswahl an `0xe7a4`. Voraussetzung sind drei reguläre Übergänge.

| Prüfung | Übergang |
|---|---|
| Keine abgelaufene Heizfreigabe | `0xe602 → 0xe608` |
| Kein terminaler Abbruch | `0xe610 → 0xe61e` |
| Keine mechanische Sperre | `0xe638 → 0xe63a` |

Der gefilterte Abschnitt ist schleifenfrei und hat nur diesen einen
Ausgang. Auf SEI folgt zunächst ein NOP. Bis zur Auswahl gibt es
keinen Schreibzugriff auf die UART-Register oder die Ringindizes.
Dafür gelten die geprüften Speicherbesitzer, ein intakter Stack,
korrekte Register und die zugelassenen Vektoren der
[Zeitrechnung](wait_column.md). Wird der zweite oder dritte
Übergang einzeln freigegeben, erreicht der Graph auch RETI ohne
Öffnung. Die Folgerung für den gesunden Betrieb lässt sich also
nicht pauschal auf solche Rückwege übertragen.

## Erneute Prüfung der Aufteilungen

Für einen vollständigen Aufruf mit höchstens sechs Entnahmen
verlangt die Rechnung schon bei genau sechs TX folgende Mindestzahl
unbedeckter Stellen. Die kleineren Anzahlen werden jeweils separat
geprüft. Der bisherige Zeitfixpunkt bleibt unverändert.

| G1 | Stellen bei sechs TX | Zeitgrenze | Alle höheren Dienste | Davon ohne Timer1 |
|---|---:|---:|---:|---:|
| N16 | 313 | 110.280 | 296 | 258 |
| N17 | 317 | 110.291 | 296 | 258 |
| N18 | 326 | 110.304 | 296 | 258 |
| N19 | 332 | 110.316 | 296 | 258 |
| N20 | 283 | 110.221 | 296 | 258 |
| N21 | 290 | 110.231 | 296 | 258 |

Die dynamische Rechnung verwendet dieselben 363 ausgeführten
Ausschnitte und erfasst alle 2.097.152 Aufteilungen jedes 22-Byte-G1.
Für jede Aufteilung sind mindestens sieben Entnahmen nötig oder
der alte Ring ist schon leer. Die Gegenrechnung erlaubt innerhalb
desselben Budgets eine Zahl von Timer1 ohne garantierte Öffnung
**je Teilaufruf**. Bei bis zu 16 bleibt das Ergebnis erhalten.
Bei 17 für N20 bzw. 24 für N21 genügen in der Rechnung sechs
Entnahmen bei einer Aufteilung in 5, 6, 6 und 5 Bytes. Das ist
eine Grenze der Abschätzung. Ein solcher Fehlerablauf wurde
nicht als Druckfahrt erzeugt.

Aus höchstens sieben Bytes vor der ersten betrachteten Pumpe werden
bei Antworten von jeweils sieben Bytes höchstens sieben nach jeder
Veröffentlichung. Bis zur [Heizfreigabe](wait_column.md) muss
weitere Ausgabe ausgeschlossen sein. Dazu gehören zusätzliche
Statusmeldungen und Wiederholungswege. Die Anfangsbelegung, die
Dienstbudgets jedes Aufrufs und der tatsächlich durchlaufene
Reglerweg bleiben Voraussetzungen. Bereits in die UART übernommene
Zeichen können noch unterwegs sein.

## Wiederholen

Mit den [gebundenen Eingaben](../solo_auto.md#wiederholen), NetworkX
3.4.2 und aktiven Assertions ab `research/task0032-ports`.

```sh
python3 -B -m unittest joint.wait_directrx_test joint.wait_ackgap_test joint.wait_column_test
python3 -B joint/wait_directrx.py "$W/source" "$W/2995.zip" "$W/1431.zip" "$W/3000.zip" "$W/1436.zip"
```

Die vier Bilder stimmen an 1.197 Adressen der Parserausführungen
und den 8.679 Adressen des Graphvergleichs überein. SHA-256 der
sortierten JSON-Zeile mit LF
`98f8de34749598fb636b7cde309238775efbc2560d44c8c33e32a2a9dab8a8bd`.

`conditional=True`, `runHistory=False`, `physicalAcceptance=False`, `releaseProof=False`.
