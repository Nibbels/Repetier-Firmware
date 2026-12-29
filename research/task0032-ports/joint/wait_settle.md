# X44 · Die alte E-Uhr ist schon vor der letzten X-Flanke aus

**Alle drei [verbleibenden Fälle](wait_release.md) brauchen eine
Richtungswahl nach der Freigabe des Vorhalts.** Bei zwei offenen
Schritten am Vergleich 16 darf auf die Richtungswahl bereits ein
Rückpuls gefolgt sein. Dieser Weg braucht ursprünglich drei
Rückschritte und eine besonders frühe Richtungswahl.

Null ist in der Tabelle der Eintritt in die Heizfunktion. D bezeichnet
die Auswahl für die Richtungswahl auf rückwärts, P die Auswahl für
einen Rückpuls. Die Folge beginnt nach der Freigabe des Vorhalts und
endet unmittelbar vor dem betrachteten Z-Vergleich.

| Z-Vergleich | Rückschritte bei Freigabe | Am Vergleich | Folge | D spätestens | Mindestabstand D bis zum Treffer |
|---|---:|---:|---|---:|---:|
| 15 bei −5.962 | 3 | 3 | D | −7.048 | 1.086 |
| 16 bei −2.961 | 2 | 2 | D | −4.488 | 1.527 |
| 16 bei −2.961 | 3 | 2 | DP | −7.048 | 4.087 |
| 16 bei −2.961 | 3 | 3 | D | −4.488 | 1.527 |

Der [Prüfer](wait_settle.py) liefert notwendige Bedingungen unter
den Voraussetzungen des [stehenden X-Endes](wait_end.md) und der
[letzten X-Periode](wait_forward.md). Es gelten die [E-Dienstfristen](../advance/interval.md)
bei festem I = 36, Advance und ununterbrochenem Besitzer, ausschließlich
vorwärts gebuchte Grundmenge einschließlich ECMP, anfangs ausgeglichene
Bilanz, kein Reset und kein Entleeren. Zwischen der letzten inneren
Vorhaltänderung und der Freigabe bleiben Grundmenge und Vorhalt
konstant. Bis zum betrachteten Empfang folgt kein neuer Auftrag.
Für die Tabelle gelten zusätzlich die [kurzen Wartewege](wait_span.md)
mit den dort geprüften Heiz- und Timerbedingungen. Der frühere
Timer1 kann die nötigen Zeiten weiter einschränken.

## Wo die Uhr bereits stillsteht

T ist der Beginn des SBI für die letzte steigende X-Flanke. Vom
vorletzten SBI bis T sind mindestens 47.338 Takte verfügbar. Die letzte
innere Vorhaltveröffentlichung ist spätestens 19.551 Takte nach
dem vorletzten SBI abgeschlossen. Der Schnitt an dieser Veröffentlichung
liegt unter der Interruptsperre nach der Aktualisierung der E-Uhr und
vor der erneuten Interruptfreigabe. Die Rechnung verwendet davon bis T
mindestens **27.787 Takte**.

Schon **vor T** ist COMPA gesperrt, die alte Anforderung abgearbeitet
oder als einzelner, nicht ausführbarer Gegenschritt gehalten. Dieses
Ergebnis gilt für die hier untersuchten Salden von zwei oder drei
Rückschritten bei Freigabe. Es bleibt bis zum Setzen des Vorhalts auf
null bestehen, somit auch an den Öffnungen zwischen dem letzten SBI
und der Sperre für die Freigabe.

Mit dem [unveränderten Zeitanker](../solo_booking_scope.md#warum-ein-zwischenvergleich-keine-zeit-zurückholt)
kann T bereits der letzte **Nominalvergleich** für X sein.
Der Anker liegt nach dem vorletzten SBI. Bis zum Nominalvergleich
bleibt mindestens die volle Sollperiode erhalten, auch über reine
Zwischenvergleiche zur Z-Korrektur. Dann gilt das Ergebnis bereits
für die Öffnungen vor dem SBI im letzten produktiven Timer1.
Ein bloßer Mindestabstand zweier Flanken allein erlaubt diese
Vorverlegung nicht.

## Warum noch genügend Zeit zum Abschalten bleibt

Wie bei der [Vorhaltfreigabe](wait_release.md) seien q die gebuchte
Grundmenge abzüglich der vorzeichenbehafteten physischen Schritte,
h der Vorhalt und P = q + h der offene Saldo. Bei Freigabe ist
q ≤ −2, davor h ≤ 2. Während des letzten konstanten Abschnitts kann
P sich nur null nähern. Ist P unmittelbar vor Freigabe negativ,
war es daher seit der letzten inneren Veröffentlichung negativ.
Ist es null, gilt h = 2. Dann garantiert bereits die Rundungsregel
von `trackLead` einen nichtpositiven Saldo bei dieser Veröffentlichung.
Folglich gibt es in diesem Abschnitt nur mögliche Rückpulse und q
kann nur zunehmen. Das negative q setzt einen früheren physischen
Vorwärtsschritt voraus. Ohne Reset bleibt das Restwort bei jeder
vollständigen Übergabe null.

Der erste Schnitt liegt bei T − 6.923. Läuft dort COMPA, verschiebt
ihn die Rechnung bis unmittelbar vor dessen Auswahl, höchstens
262 Takte zurück. Am so gewählten Schnitt S ist kein E-Dienst
angeschnitten. Zwischen der Veröffentlichung und S bleiben noch
mindestens **27.787 − 6.923 − 262 = 20.602 Takte**. Nach S reichen
6.923 Takte für einen eventuell noch offenen leeren oder haltenden
Dienst. Das sind 42 × 64 Takte bis zum Flag, 4.234 für die Bedienung
einschließlich Rückkehr und ein Takt Reserve.

Ein Rückschritt ist bei P ≤ −2 oder bei P = −1 und bereits
rückwärtiger Richtung ausführbar. Ein Wechsel auf rückwärts setzt
hier mindestens zwei Rückschritte voraus. Auch nach dem Puls von
−2 auf −1 bleibt die Richtung passend. Deshalb beginnt jede
ununterbrochene Folge ausführbarer Rückschritte durch eine Buchung
aus P ≥ −1. Bei durchgehend ausführbarem Bedarf erreicht der echte
Pulsdienst auch den letzten Einzelpuls. Ein bereits gehaltener
Gegenschritt gehört nicht zur Folge.

Angenommen, bei S wäre noch ein Rückschritt ausführbar.

1. **Beginn vor der letzten inneren Veröffentlichung.** Für d ≥ 2
   verbleibende X-Flanken beim Beginn der Folge gilt die
   [Rückwärtsrechnung](wait_end.md) mit um 7.185 Takte gekürzter
   letzter Periode. Die Grenze für −q ist eins plus der alte
   Vorhalt, abzüglich der sicher ausgeführten Pulse. Zwischenzeitliche
   positive Grundbuchungen werden mit null angesetzt. Die Dienstfrist
   von 19.585 bis zum ersten und 6.666 bis zu jedem weiteren Puls
   gilt auch bei einem letzten Einzelpuls in schon passender Richtung.
   Bei d = 2 ergibt sich höchstens null, bei d = 3 höchstens eins.
   Bis d = 512 bleibt das Maximum eins. Dort genügen 530.523 Takte
   bereits für mindestens 34 Pulse, womit auch längere Folgen über
   den Vorhaltdeckel 34 erfasst sind. Das widerspricht q ≤ −2.
2. **Beginn bei der letzten inneren Veröffentlichung.** Am Anfang
   gilt −q ≤ 1 + 3 = 4 aus dem bisherigen Vorhalt bei d = 1.
   An der abgeschlossenen Veröffentlichung ist A für ausführbaren
   Bedarf bereits aktiv. Der alte Vergleich ist fällig oder folgt
   binnen 42 Ticks, ein frischer bei Restwort null binnen drei.
   Ein Wartedienst entfällt. Selbst mit einer Richtungswahl genügen
   damit 2 × (42 × 64 + 4.234) + 1 = **13.845** bis zum ersten und
   weitere 6.666 bis zum zweiten Puls einschließlich Rückkehr.
   Beide sind nach 20.511 Takten und damit **91 Takte vor der
   kürzesten verfügbaren Frist** abgeschlossen. Folglich ist q bei S
   mindestens −2. Wäre bei q = −2 noch ein Rückschritt ausführbar,
   käme dieser binnen weiterer 6.666 Takte vor T. Dann bliebe
   höchstens ein Rückschritt bei Freigabe.

Beide Möglichkeiten scheiden aus. Ab S bleiben also nur P = 0 oder
P = −1 bei vorwärtiger Richtung. Eine noch aktive Uhr wird vor T
abgeschaltet. Kein neuer Schritt kann vor der Freigabe entstehen.

## Die neue Freigabe

Es bleiben die Zustände (q, h, Richtung) = (−2, 1, vorwärts),
(−2, 2, vorwärts oder rückwärts) und (−3, 2, vorwärts).
Die Freigabe auf h = 0 aktiviert A mit schon vorher leerem Restwort.
Für den Fall (−2, 2, rückwärts) käme ohne vorigen Dienst nur der
[ausgeschlossene frische Start](wait_span.md) infrage. Nach einem
Puls wäre nur noch ein Schritt offen. In allen übrigen Fällen muss
deshalb zuerst D erfolgt sein. Die drei offenen Startfälle ergeben
damit die vier Zeilen der Tabelle.

Die direkten D-Grenzen stammen aus der [Rückrechnung der Zählerprobe](wait_release.md).
Bei DP darf P spätestens bei −4.280 liegen. Sein Flag ist auf dem
64er-Raster spätestens bei −4.288 fällig. Für die vorherige
Richtungswahl folgen −4.288 − 42 × 64 + 64 − 136 = **−7.048**.
Das braucht keinen vorherigen Z-Warteweg bei Vergleich 15.

## Nachprüfung

Mit aktiven Assertions und den [Referenzeingaben](../solo_auto.md#wiederholen)
ab `research/task0032-ports` verwenden.

```sh
python3 -B -m unittest joint.wait_settle_test
python3 -B joint/wait_settle.py "$W/source" "$W/2995.zip" "$W/1431.zip" "$W/3000.zip" "$W/1436.zip"
```

Die [Tests](wait_settle_test.py) prüfen alle Anschnitte bis 262,
den Grenzfall ohne Reserve, kurze G1-Aufteilungen, die Ausführbarkeit
und die späteste Richtung durch Vorwärtsrechnung. Der Vierbildlauf
prüft je Programm 30 E-Folgen einschließlich der Einzelpulse und
1.024 Übergänge über den alten Dienst, die Vorhaltfreigabe und
sämtliche neuen E-Dienste bis zum Abschalten. Beim freigegebenen
Start werden alle 256 Differenzen durch Variation des Zählerstandes
bei unverändertem altem Ziel abgedeckt. Die Übergänge verwenden
getrennte Aufrufe ohne gemeinsame Peripheriezeit. Die Berichte
und 284 abgerufene Befehlsadressen stimmen überein. SHA-256 der
sortierten JSON-Zeile mit LF ist
`09a583058de7f17f709dc7df0eda825c11b29844be5d5237d65dba218c8c7f9e`.

`conditional=True`, `runHistory=False`, `physicalAcceptance=False`,
`releaseProof=False`.
