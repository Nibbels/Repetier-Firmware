# X44 · Keine E-Ausgabe im Empfangsfenster von N45

**Auf Arduino #2995 kann COMPA unter den folgenden Bedingungen bei
keinem der 22 Bytes von N45 in die Rechnung eingreifen.** Die
E-Ausgabe endet vor dem ersten Byteende. Die dritte Buchung ist
selbst 1.919 Takte nach dem letzten Byteende noch ausgeschlossen.

Es gelten die [Mengengrenzen bis N45](wait_rxsecondgap.md),
die [Bedingungen für E und Advance](wait_rxfirste.md) und die
normale Fahrt von N15 mit freiem XMIN, ohne zusätzlichen Auftrag,
Abbruch, E-Sperre, Drain oder fremde Freigabe. Der betrachtete
Verlauf erfordert weiterhin korrekte Befehle und gültige
Ausführungszustände. Die Rechnung darf beim ersten möglichen
Empfangsfehler abgeschnitten werden.

| Ereignis | Takte ab C |
|---|---:|
| COMPA nach zwei Pulsen gesperrt, spätestens | 2.321.960 |
| Erstes Byteende N45 | 2.323.713 |
| Letztes Byteende N45 | 2.337.153 |
| Horizont der Empfangsfolge | 2.339.072 |
| Beginn des Dienstes für X702, frühestens | 2.367.167 |

C ist 120.474.342. Die Eingangslage stammt aus den vier geprüften
Sendefolgen. Der [Prüfer](wait_rxthirdfloor.py) verwendet für die
Bewegung nur die [Untergrenze für das Flag X488](wait_rxsecondservice.md)
von +2.221.647 und die Anzahl noch erforderlicher X-Schritte.

Die Berechnung der Anstiegsperiode ändert sich bei X488. Ab hier
reicht die kürzeste Ausführungszeit im **vollständigen** Graphen
von Timer1 mit 22.101 Zuständen. Jeder der Schritte X488 bis X701
enthält den X-Puls bei `0x2d65e`. Dieser Knoten ist eindeutig und
hat keinen Rückweg zu sich selbst. Jeder Aufruf erzeugt höchstens
einen solchen Puls. Ein Dienst ohne Puls kann die Strecke nur
verlängern. Bei zusammenfallenden Sprungzielen verwendet der Prüfer
den kürzeren Weg.

Vom Eintritt des Vektorziels bis zum Pulsbefehl sind mindestens 381
Takte erforderlich, von dort bis vor RETI weitere 286. Mit acht
Takten für Eintritt und Sprung und fünf für RETI ergeben sich
**680 Takte pro Schritt**. Timer1 kann sich nicht selbst überholen.
Selbst bei sofortiger erneuter Auswahl nach jedem RETI ist deshalb
der nächste buchende Aufruf erst ab 2.221.647 + 214 × 680 möglich.
Die Buchung darf darin vor dem X-Puls liegen.

Damit entfällt COMPA für diese Paketlage. Die obere Zeitgrenze für
Timer1 am Geschwindigkeitsmaximum, der Temperaturdienst und die
gemeinsame Lesefrist von N45 bleiben eigene Nachweise. Keine
Hardwarefreigabe.

Mit aktiven Assertions und drei unveränderten Ergebniszeilen samt LF.

```sh
python3 -B -m unittest joint.wait_rxthirdfloor_test
python3 -B joint/wait_rxthirdfloor.py "$W/source" "$W/2995.zip" "$W/Csrc" "$W/observe4" "$SECONDGAP" "$SECONDSERVICE" "$FIRSTE" | sha256sum
```

SHA-256 der Ergebniszeile samt LF
`4f377455952ece2c01410c69d84faf275c37acce30bbf57a605dfb9493607626`.
