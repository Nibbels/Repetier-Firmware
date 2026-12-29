# X44 · Der erste wartende TX mit vorherigem Extruderdienst

Unter den [Eintrittsbedingungen für wartenden TX](txready.md)
ist die erste Empfangsfolge bei fortgesetzter Fahrt für alle 10.196
gemeinsamen Timerphasen abgedeckt. Im breiten Modell bleibt genau
`0x2d216 × 0x27812`. Auch dieses Paar besteht, wenn beim Lesen an
`0x2dc5e` das gespeicherte Z-Alter mindestens −2.487 Takte beträgt.
Der Test bezieht sich nur auf den ersten TX im betrachteten Timer1.
Er setzt die bisherige reguläre Timerführung mit erhaltenen Flags,
intakten Objekten und ohne fremde Neuprogrammierung voraus.

## Eine Heizsynchronisierung über die TX-Grenze hinweg

Bei `0x2d216 × 0xe438` hat der Extruderdienst (A) schon vor TX gewonnen.
Der [Prüfer](booking.py) verfolgt den Vergleich ab diesem früheren A.
Beim [vollen autonomen Intervall](../advance/spacing.md) mit I = 36
bleiben nach RETI mindestens 2.321 Takte bis zum nächsten Flag, bei
Richtungswahl 2.577, bei vollem Warteschritt mindestens 2.322.
Eine Abschaltung ohne erneuten Start erlaubt kein früheres A.
Ein verkürzter Rest, ein Reset oder eine neue Freigabe wären eigene Fälle.

Bis zum TX vergehen nach diesem RETI höchstens 177 eigene Takte und zwei
weitere Dienste. Wenn ein PWM-Dienst (B) und ein Überlauf (O) darunter
sind, gehört B zur Zeile 0 des [PWM-Rasters](../solo_tx_grid.md).
Andernfalls genügt höchstens ein RX zusätzlich zum teuersten B.
Der [gemeinsame Timer3-Überlauf](../solo_tx_heat_shared.md) bindet auch
einen früheren B. Bis zur Auswertung der unterbrochenen Heizfreigabe
kann der Vordergrund keine weitere Freigabe veröffentlicht haben.
Selbst mit dem früheren A, beiden Diensten, dem ganzen RX-Fenster und
dem längsten nachlaufenden Dienst bleibt diese Zeit unter 8.192 Takten.

| Früherer B | Nach A bis TX höchstens | Neues A ab TX frühestens | Heizfreigabe F1 höchstens | Benötigt breit | Benötigt bei Fahrt |
|---|---:|---:|---:|---:|---:|
| Keine Synchronisierung oder kein B | 177 + 695 + 82 = 954 | 1.367 | 537 bzw. 520 | 1.343 | 1.326 |
| Mit Synchronisierung | 177 + 850 + 82 = 1.109 | 1.212 | 392 | 1.114 | 1.114 |

Die Tabelle gilt für TX bis 84, ohne Beschränkung für den nächsten
Timer1 über die bisherigen Eintrittsbedingungen hinaus. Für TX bis 74
sinken die benötigten Grenzen um zehn. Beide Zeilen werden getrennt
mit allen 210 Reihenfolgen nachgerechnet, mit Gegenproben einen Takt
unter der jeweiligen Schwelle. Allein die gemeinsame Schranke 1.212
mit dem vollen Heizpreis würde in diesem Modell nicht genügen.

## Das letzte Fehlerpaar

Beim Abschalten ab `0x27812` stehen für den Rest des alten Timer1
höchstens 1.279 − 33 − 795 − 84 = 367 Takte zur Verfügung. Beim
Aufschub wegen eines schon gesetzten Vergleichsflags folgen auch
beide späteren Flagtests dem gesetzten Zweig. Selbst der lange Weg
kostet dann insgesamt höchstens 364. Für einen E-Aufschub genügen 285.
Bis zum Z-Alter von −2.487 einschließlich bleibt die andere
[Z-Wiederholung](../solo_tx_retry_age.md) mit 512 − Alter unter 3.000
und damit auf dem kurzen Weg. Für kleinere Alterswerte bleibt die
bisherige Grenze von 386 offen. Ein tatsächlich negativer Zeitstempel
ist nach einem Z-Schritt möglich. Der Prüfer setzt ihn nicht auf null.

## Erweiterung um schon anstehende Dienste

[Die Prüfung der Vorgeschichte](carry.py) erlaubt am ersten NOP bei
`0xe7a4` neben TX jeweils eine der folgenden Situationen.

- A steht an. B und O dürfen bereits seit höchstens 1.591 Takten
  anstehen. Höchstens ein RX wartet seit höchstens 119 Takten.
- Nur ein RX steht zusätzlich zu TX an, seit höchstens 119 Takten.
  B und O werden frühestens nach 84 Takten fällig. Bis zur zweiten
  Öffnung nach höchstens 83 Takten kann nur A den TX verdrängen.
- TX gewinnt sofort.

Alle vorherigen Flagzeiten müssen zum durchgehenden Raster passen.
Bereits zusammengefallene oder verschleppte Ereignisse außerhalb
dieser Zeitgrenzen sind ausgeschlossen. Die bisherigen Bedingungen
bei der späteren TX-Auswahl bleiben erforderlich. Insbesondere gibt
es dann keinen älteren Rückstand, und das nächste Byte endet während TX.

Mit genau null bis sieben früheren Diensten liegen die Öffnungen ab
dem ersten NOP spätestens bei 0, 851, 1.085, 1.368, 2.263, 2.356,
2.440 und 2.417 Takten. Die letzte Zahl gilt nur bei voller Belegung
durch sieben Dienste. Dann sind B und O beide nötig. Im geschlossenen
Intervall von −1.591 bis +2.440 liegen beide nur mit B genau 64
Takte nach O. Der fünfte RX kann frühestens bei 4 × 640 − 119 = 2.441
liegen, das nächste A frühestens bei 2.470. Somit gewinnt TX spätestens
an der achten Öffnung. Ein Takt mehr Vorgeschichte würde im jeweiligen
Test die verwendete Schranke aufheben. Das ist keine Aussage über einen
Byteverlust. `releaseProof=False`.
