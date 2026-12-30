# X44 · Rückkehr nach X1402 vor N58

**Bei C + 4.398.221 ist N16 aktiv und die E-Ausgabe der
Aktivierung beendet.** Im Arduino-Bild #2995 ist C gleich
120.474.342. Der [Prüfer](wait_rxjoincut.py) verlängert die
[Fahrt nach X1263](wait_rxbrakecut.md) und prüft am Schleifenkopf
`0x36304` den Fingerabdruck von Speicher und Registern, die
Stapelposition, 45 Kommandos und 1.014 Lesungen. Es ist kein
Interrupt offen. Die RX-FIFO ist leer.

## Bewegungszustand

Die beiden X-Stände in der Firmware und das simulierte bewegte
X stehen auf 30. N15 hat null Restschritte. Der Zeiger steht auf
Platz 21, der Ring enthält 37 Einträge. N16 und N17 stimmen mit
den beiden [geprüften Einträgen](wait_rxjoin.md) überein. Alle
31 Schritte von N16 stehen noch aus.

| Am Schnitt | Wert |
|---|---:|
| Eintrittsrate | 987 |
| Vorbereitete Energie | 1.431.309 |
| Vorbereitete Rate | 1.196 |
| Vorbereitetes Intervall | 14.659 |
| OCR1A | 15.281 |
| Letztes Timer1-Flag | +4.389.064 |
| Nächstes Timer1-Flag | +4.404.346 |

Der Prüfer liest die Timer-Epoche direkt aus dem laufenden Modell.
Ab dem letzten Flag gelten OCR1A + 1 Takte. Das nächste Flag folgt
6.125 Takte nach dem Schnitt. Der Abstand ab dem X-Anker hat einen
anderen Ursprung.

Die drei letzten COMPA-Dienste endeten bei +4.391.233,
+4.393.870 und +4.396.395. Zwei positive E0-Impulse sind beendet.
Der physische Schrittzähler im Modell steht bei sechs. Der Vorhalt
beträgt zwei, der offene Saldo und der E-Fehler sind null.
Die Sperrmaske ist null und TIMSK0 steht auf fünf. COMPA ist damit
am Schnitt aus. **Der erste Schritt von N16 darf erneut buchen.**

## Vordergrund nach B27957

B27961 ist der letzte fällige COMPB. Der Zähler steht auf 200.
Das Feature-Bit von B27957 ist abgearbeitet. Temperaturbit und
Druckzähler sind null. Bis vor B28152 folgen im
[Timer0-Raster](wait_rxbrakegrid.md) höchstens 190 Dienste. Damit
bleibt der Zähler unter 391. E0 ist ausgewählt und hat 190 °C Ist
bei 210 °C Soll. Das Schichtminimum ist negativ und `unused_` null.

Somit gilt die [enge Vordergrundkurve](wait_rxcruisefg.md) ab dem
Schnitt bis höchstens C + 5.178.073 mit 170, 171, 173, 175, 177,
179 und 203 eigenen Takten. Bei beliebigem Anschnitt kommen sechs
hinzu. Vorausgesetzt bleiben der reguläre G1-Ablauf mit belegtem Ring
und gültigen Objekten, unveränderte Konfiguration, keine neue
Sollvorgabe, Pause, Bedienaktion, Direktfahrt, Störung, Abschaltung
oder COMPA-Freigabe im Vordergrund. Die Timerantworten und alle
Interruptkosten sind separat anzusetzen.

## Beobachtungen zu N58

In den vier gebundenen Spuren enden die 22 Bytes von N58 bei
+4.409.339 bis +4.422.779. Die erste neue COMPA-Folge ist bei
+4.407.853 abgeschlossen. Die zweite beginnt innerhalb des Pakets
bei +4.419.034 und endet bei +4.421.739. Die größte beobachtete
Lesezeit ist 516 Takte beim Byteende +4.420.219. Diese Termine
nach dem Schnitt dienen zum Vergleich. Die gemeinsame RX-Frist
für alle zulässigen Abläufe bleibt getrennt zu prüfen. Keine
Hardwarefreigabe.

## Wiederholung

Mit aktiven Assertions und denselben sechs Eingaben wie bei der
[Referenzfahrt](wait_rxphase.md) ab `research/task0032-ports`.
Die zweite Zeile prüft optional die vier vorhandenen Spuren.

```sh
python3 -B -m unittest joint.wait_rxjoincut_test joint.wait_rxbrakecut_test joint.wait_rxjoin_test joint.wait_rxcruisefg_test
python3 -B -m joint.wait_rxjoincut_test "$W/observe4"
python3 -B joint/wait_rxjoincut.py "$FW2992" "$ZIP2992" "$BOOT" "$OBJDUMP" "$APP2995" "$ZIP2995" | grep '^WAIT_RXJOINCUT ' | sha256sum
```

Der Lauf reproduziert zunächst `WAIT_RXBRAKECUT`. Die Speicherbilder
bleiben privat. SHA-256 der Zeile `WAIT_RXJOINCUT` samt LF
`da3736bb11c3db74274e205bcfae8a8255279462853e92a7105a043e99897dee`.
