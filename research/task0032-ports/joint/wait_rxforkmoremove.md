# X44 · 28 weitere Empfangsfenster mit konstanter Rate

Der [Prüfer](wait_rxforkmoremove.py) ordnet 87 mögliche Timer1-Aufrufe
den bereits vermessenen [Pfaden](wait_rxforkmovezero.md) von Arduino #2995
zu. Er prüft deren Kosten erneut am Maschinenprogramm und vergleicht die
Kurven mit FORKMOVEZERO. Das Ergebnis gilt für die gebundenen
Eingangszustände aus FORKFGBOOT und die Zeitannahmen von
[FORKMOVETIME](wait_rxforkmovetime.md). Die gemeinsame UART-Rechnung
und die Freigabe für einen Hardwareversuch bleiben gesonderte Schritte.

| Pause | Pakete | Timer1 | Positive E-Buchungen | Kleinster Abstand zum ersten ausgeschlossenen Timer1 |
|---|---|---:|---:|---:|
| 200 ms | N259–261, N263–273 | 52 | 9 | N268, 248 Takte |
| 275 ms | N260–273 | 35 | 5 | N268, 71 Takte |

## Bewegung und Advance

| Pause | Rate | Periode in Takten | Vorhalt | Pfade |
|---|---:|---:|---:|---|
| 200 ms | 5405 | 2961 | 13 | round, keep, roundJoin |
| 200 ms | 4306 | 3716 | 10 | round, keep, roundJoin |
| 275 ms | 2455 | 6518 | 5 | plain |
| 275 ms | 2533 | 6317 | 5 | plain, base |
| 275 ms | 2947 | 5430 | 6 | plain, base |
| 275 ms | 3503 | 4568 | 7 | plain, base |
| 275 ms | 3710 | 4313 | 8 | plain, base |

Der Prüfer bindet Rate, Energie, Horizont, Reserve, Schrittphase und
Position an den letzten Vordergrundzustand vor dem ersten Byteende.
Bei 200 ms behält die Rundungsregel für beide Faktoren 147 und 152
eine zusätzliche Stufe bei. Bei 275 ms entspricht der ganzzahlige
Anteil für den jeweils benutzten Faktor bereits dem Vorhalt. In X8199
und X8381 geht die Bewegung bei 200 ms zur nächsten Zeile über. Der
Prüfer kontrolliert auch die anschließende Reservezeile. Alle übrigen
Schritte bleiben in ihrer Zeile.

Jedes Fenster beginnt mit deaktiviertem A und enthält höchstens eine
Buchung. Die garantierte Öffnung vor der Rundung gilt für beide
OCR0A-Zweige. Die Pfadprüfung verbindet jeweils zwölf Ausführungen pro
Schritt mit den Register- und Speicherwerten des Folgeschritts. Die
1.044 Prüfungen enthalten auch die mögliche Nachlaufbedienung von A.
Bei 200 ms N269 und 275 ms N266 wartet bereits B. Die gemeinsame
Fristrechnung muss diese Eingänge berücksichtigen.

Bei 275 ms N268 steht der erste Timer1 3.434 Takte nach dem ersten
Byteende an. Zweimal 5.430 Takte Periode und mindestens 568 weitere
Takte je Schritt ergeben 15.430. Die Lesefrist endet bei 15.359.
Für alle 28 Fenster sind 86 Rückkehren gegen die Schranken geprüft.
Der letzte Timer1 in N273 bei 275 ms kann in den restlichen 558 Takten
bis zur Frist nicht mehr zurückkehren. Die Kosten folgen dort direkt
aus der Kurve.

## Z-Korrektur

An der Schwelle X8229 wechselt die interpolierte Höhe von −5 auf −4.
Der Prüfer verfolgt Auftrag, Ziel und Position ab X8228 an jeder
Timer1-Rückkehr bis zur physischen Änderung. Bei 200 ms löst B33750
den Auftrag aus. Die Korrektur folgt in X8260 vor N263. Bei 275 ms
löst B33937 den Auftrag aus. Der Eingang von N264 enthält ihn bereits.
Der Timer1 für X8255 wird 29.734 Takte nach dem Ende der Lesefrist
fällig. Erst bei seiner Rückkehr ist das gelöschte Auftragsbit in den
gebundenen Beobachtungen sichtbar. Der genaue Löschzeitpunkt zwischen
den Rückkehren bleibt offen. Diese Zuordnung gilt für den aufgezeichneten
Ablauf des Vordergrunds.

## Wiederholung

```sh
python -B -m joint.wait_rxforkmoremove source 2995.zip Csrc snapfg30c \
  mot30-forkmovezero.out mot28-forkx.out cal28-forkgrid.out > mot30-forkmoremove.out
python -B -m unittest joint.wait_rxforkmoremove_test
```

Der vollständige Bericht WAIT_RXFORKMOREMOVE hat SHA-256
`931788c59aaebf4405c455fa7f55788771f1861cdcbc16b074b82610e1025f42`.
