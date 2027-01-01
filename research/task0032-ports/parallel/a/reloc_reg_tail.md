# X44 · Nachlauf der sieben RX-Randbytes am Watchdog-Aufruf

[Die 640er Phasenprüfung](reloc_reg_phase.md) endet am
Watchdog-CALL 0x3543c. In den sieben Phasen 404..410
befindet sich dort ein bereits empfangenes Byte im
USART-FIFO. Für genau diese Phasen wurden beide Programme
erneut vom ursprünglichen Boot bis zum R0-Abzweig und dann
weiter bis zur ersten vollständigen RX-Rückkehr ohne
anstehendes Byte ausgeführt. Nur der Beobachtungsschnitt
wurde im Kindprogramm verlängert, keine Änderung von
CPU/RAM, Interruptwahl, Paketzeiten oder Queue.

Der [Aufnahmeprüfer](reloc_reg_tail.py) schreibt zunächst
den unveränderten ursprünglichen Präfix, der
[Auswerter](reloc_reg_tail_check.py) verlangt dessen
Byteidentität mit der 640er Aufnahme und die vollständige
gepaarte 640er-Eingabe mit dem bekannten Rohdaten-Hash.
Alle sieben verlängerten Präfixe und Nachläufe stimmen
zwischen Arduino und Native exakt überein.

## Ergebnis

Letzter Timer1-RETI bei 144892497, exakt am CALL.
I-Bit gesetzt. Der normale Modellmechanismus für die
eine nach RETI auszuführende Instruktion wählt danach RX
bei 144892502 (CALL = 5); UDR bei 144892535, RETI bei
144892584 vor der ersten Instruktion der Watchdog-Funktion
0x2c794. Der nächste Timer1-Termin liegt am alten Schnitt
+3198, B +2991, Overflow +11119, COMPA/TX aus.

| Phase | Alter UDR | Alter RX-RETI | Ab altem Schnitt |
|---:|---:|---:|---:|
| 404 | 170 | 219 | 87 |
| 405 | 169 | 218 | 87 |
| 406 | 168 | 217 | 87 |
| 407 | 167 | 216 | 87 |
| 408 | 166 | 215 | 87 |
| 409 | 165 | 214 | 87 |
| 410 | 164 | 213 | 87 |

Kein Verlust, FIFO leer, Ring exakt um das erwartete Byte
erweitert, kein neues Byteende bis RX-RETI. Die sieben
ursprünglich offenen Randbytes sind tatsächlich abgearbeitet
und keine bloße bedingte Kostenrechnung. Insgesamt
30.625 UDR-Lesungen für die 640 Paar-Präfixe mit diesen sieben
verlängerten Rändern. Die Maxima der 30.618 ursprünglichen
Lesungen (566 bis UDR, 615 bis RETI) bleiben unverändert.
Der 1280er Zusatzhorizont der 29.345 inneren Fenster bleibt
wie zuvor; der Nachlauf ergänzt sieben tatsächlich
beendete RX-Gruppen, keinen universellen Graphpreis.
Auch hier endet der Nachweis vor den folgenden Bytes und
dem eigentlichen Watchdog-Feed. Die [331 eigene Takte](reloc_watchdog_cost.md)
der aufgerufenen Funktion sind eine getrennte bedingte
Rechnung und werden in den sieben beobachteten Fällen
vor RX nicht benötigt.

Der erste Prüferlauf brach durch eine fehlerhafte Zuordnung
der numerischen RX-Vektornummer als Text im neuen
Beobachter ab; der alte Präfix war dabei identisch. Der
korrigierte Prüfer läuft auf beiden Bildern vollständig
durch. Kein Firmwaredefekt.

## Wiederholung

Gleiche Umgebung und sieben Argumente wie reloc_reg_phase.py,
getrennt nach Arduino/Native. C-Module zuerst im PYTHONPATH.

```sh
pypy3 -B parallel/a/reloc_reg_tail.py "$BOOT" 2992.zip 1436.zip \
    "$OBJDUMP" 3006.zip 3006.zip "$TAIL_A"
pypy3 -B parallel/a/reloc_reg_tail.py "$BOOT" 2992.zip 1436.zip \
    "$OBJDUMP" 3006.zip 1442.zip "$TAIL_N"
python3 -B parallel/a/reloc_reg_tail_check.py "$PHASE_A" "$PHASE_N" \
    "$TAIL_A" "$TAIL_N"
```

Vorher vollständige 640er-Paarprüfung ausführen. Die
verketteten sieben neuen Nachläufe haben SHA-256
36521cc858ea6b5c9b9c16cd85a12770311b2c0d5bb632bac04808e19e8e7963.
Prüferausgabe:
483aedc3d85fb6a53b4a2402702b59b83310d6432c2eb31df07a2557e6b7ad05.

H2 weiterhin offen für weitere Reglereintritte, andere
Sendelagen und den eigentlichen weiteren Druckablauf.
