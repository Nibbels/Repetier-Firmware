# X44 · Timer1 an beiden Läufen von N56 und in den Paketen N91 bis N97

**Die vier Pfade von [HIGHX](wait_rxhighx.md) gelten in diesen sieben
Fenstern weiter.** Der [Prüfer](wait_rxrepeatx.py) bindet jeden der
[sieben Schnitte](wait_rxhighcut.md) separat an die Warteschlange.
Er vergleicht alle 65 Bytes der aktiven Linie und der beiden Nachfolger
mit der Tabelle nach X2340. Bei der aktiven Linie werden Restlänge und
Wiederholungszustand berücksichtigt.

| Paket | Erfasste Schritte | Linie am Schnitt | Grundschritt E |
|---|---|---|---|
| N91 | X2636–2641 | N56, erster Lauf | X2638 |
| N92 | X2674–2679 | N56, zweiter Lauf | X2675 |
| N93 | X2706–2711 | N57 | keiner |
| N94 | X2743–2748 | N58, danach N59 | X2744 |
| N95 | X2775–2780 | N60 | X2775 |
| N96 | X2812–2818 | N61 | X2812 |
| N97 | X2845–2850 | N62 | keiner |

## Wiederholung und Übergang

Eine zusätzliche gekoppelte Maschinenprobe führt X2636 bis X2683 auf
dem Arduino-Programm #2995 aus. Bei X2652 erhöht die Firmware das
Flagbyte von `0x20` auf `0x60`. Sie hält die Adresse 4536 und die
Belegung 29, setzt die Restlänge auf 30 und startet die E-Phase bei
null. Der erste neue Grundschritt liegt auf X2653. Nach X2673 stimmt
der aktive Eintrag mit dem zweiten Schnitt überein. Bei X2682 springt
der Kopf auf N57, die Belegung sinkt auf 28. Der erste Grundschritt
dieser Linie liegt auf X2683.

Die Probe untersucht den von Timer1 veränderten Zustand bei ruhendem
Produzenten. Im tatsächlichen Schnitt nach X2673 beträgt die Belegung
bereits 30. Für N92 dient der dort beobachtete Zustand als Eingang.
Beide Wechsel liegen außerhalb der RX-Fenster und erhalten hier keine
Zeitschranke. Insbesondere zählt X2652 nicht als gewöhnlicher
Linienwechsel.

## Eigene Takte von Timer1

Die Rate bleibt 7.673, der Vorhalt 17 und das Intervall ab Anker
2.086 Takte vor der Sicherungsanhebung. Die 516 Maschinenproben in
den Fenstern prüfen jede durchlaufene Kante gegen die Graphen aus
HIGHX. `minFull` verwendet den kürzesten gewichteten Weg vom Einstieg
bis zur Rückkehr zuzüglich 8 Takten für den Eintritt und 5 für RETI.
Die Kosten unterbrechender Dienste sind separat zu rechnen.

Der Prüfer kontrolliert für jede bedingte Verzweigung und jeden
Überspringbefehl das Kantengewicht anhand der Folgadresse. Ein
Sprungziel unmittelbar hinter dem bedingten Sprung könnte auf
derselben Kante 1 oder 2 Takte kosten. Ein Ansatz von 2 Takten
für diese Kante würde die Rechnung abbrechen. Alle vier Graphen
bestehen die Prüfung einschließlich der Wege zur TCNT0-Probe.

| Pfad | Untergrenze | Obergrenze |
|---|---:|---:|
| Ohne Buchung | 1.181 | 1.382 |
| Linienwechsel X2743 | 3.275 | 4.071 |
| Grundschritt bei OCR0A-Abstand 0 oder 1 | 1.293 | 1.502 |
| Grundschritt bei größerem Abstand | 1.311 | 1.520 |

In N94 kann die TCNT0-Probe von X2744 frühestens 527 eigene Takte
nach Beginn dieses Dienstes liegen. Zusammen mit X2743 ergeben sich
mindestens 3.802 eigene Takte.

Es gelten die Voraussetzungen der positiven G1-Fahrt aus HIGHX,
einschließlich ausgeglichener Z-Korrektur und gesundem E-Betrieb.
Der [synthetische COMPA-Einschub](wait_rxlead.md) prüft den
Zustandswechsel. Die Fristen von COMPA und RX bleiben der gemeinsamen
Rechnung vorbehalten. Keine Hardwarefreigabe.

## Reproduktion

Die [Tests](wait_rxrepeatx_test.py) prüfen unter anderem ein
vertauschtes Wiederholungsbit und die Grenzen der Fenster. Die
Eingaben sind die Ergebniszeilen mit LF und das Speicherbild nach
X2340 wie bei HIGHX. Alternativ ersetzen die sechs Simulationseingaben
von NEXTCUT das Speicherbild.

```sh
python3 -B -m unittest joint.wait_rxrepeatx_test
python3 -B joint/wait_rxrepeatx.py "$W/source" "$W/2995.zip" "$W/Csrc" \
  "$HIGHX" "$HIGHCUT" "$SNAPSHOT" | sha256sum
```

SHA-256 von `WAIT_RXREPEATX` mit LF
`4f4fb518621964acd24fd0af6cf1a61513d577abd5de4375ec726941ae0bc85a`.
