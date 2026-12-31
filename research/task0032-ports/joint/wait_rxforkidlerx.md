# X44 · Die 154 Bytes von N238 bis N244 bei 500 ms Pause

**Die erste Lesung benötigt unter den angegebenen Bedingungen
höchstens 1.181 von 1.279 Takten.** Die zweite und dritte liegen
mit 1.511 und 1.594 unter der gemeinsamen Grenze von 1.919.
Der [Prüfer](wait_rxforkidlerx.py) zählt 459 Folgenanfänge und
Leseränge über die Paketgrenzen hinweg. Das größte beobachtete
Bytealter betrug 340 Takte. Für die Rechnung werden keine
beobachteten Lesungen, Timer1-Auswahlzeiten oder
Veröffentlichungszeiten nach dem Eingang benötigt.

Es gelten der [500-ms-Eingang](wait_rxforkcut.md) von Arduino
#2995, der [Timerkalender](wait_rxforkgrid.md), die regulären
[Timer1-Pfade im Leerlauf](wait_rxforkidle.md) und die
[Vordergrundgrenzen](wait_rxforkfgquiet.md) ohne ausstehende
Temperatur- und Feature-Arbeit. Der letzte alte Auftrag ist
erledigt. Die erste neue Veröffentlichung erfordert das ganze G1
von N238. Je Vordergrundanschnitt sind sechs Takte zusätzlich
enthalten. Zeitangaben ab C = 120.474.342.

## Was bis zur ersten Lesung zusammenkommen kann

Mit einem alten und einem frischen Timer1 kosten die Öffnungen
für null bis vier Verdrängungen höchstens 688, 689, 691, 737 und
738 eigene Takte. COMPA bleibt aus. 84 Takte Anfangslast und 495
für B ergeben bis zur Rückkehr von B höchstens 1.267 Takte.
Bei O kommen ein Verdrängungsplatz und 80 Takte hinzu. Damit gelten
1.348 Takte. Diese Fristen halten das Timer0-Raster und die
ADC-Abstände bereits unter der breiteren Annahme mit beiden
Timer1-Aufrufen ein. Einschließlich der 1.886 Takte bis zur
letzten Auswahl passt höchstens ein Dienst jeder Art.

Für die erste Lesung lassen sich die Varianten weiter trennen.

1. **Alter Leerlauf.** Ab seinem Flag f muss der bisherige
   Timer1 zurückgekehrt sein. Bis f + 3.000 können einschließlich
   Übertrag höchstens zwei B und ein O auftreten. Schon die
   beiden teuersten B im gesamten Fenster kosten zusammen nur
   495 + 345 Takte. Zählt man elf volle UART-Dienste (einen
   Anfangsrest und zehn Öffnungen), 635 eigene Takte, 176 für
   den Vordergrund, weitere sechs für die Übernahme sowie alle
   drei Timer0-Dienste, folgen höchstens 2.661 Takte bis RETI.
   Damit bleibt der TOP bei 3.000. Wartet das erste Byte bereits
   im alten Timer1, genügen nach RETI bis zur RX-Auswahl weitere
   179 eigene Takte. Die möglichen Timer0-Dienste sind bis
   f + 3.000 vollständig enthalten. 2.840 < 3.001 schließt
   einen neuen Timer1 vor dieser Auswahl aus.
2. **Alte Entnahme oder Fortsetzung.** Die grobe Zeit bis zur
   Rückkehr zuzüglich 1.246 Takten bleibt unter ihrer kleinsten
   neuen Periode von 32.769. Auch hier reicht der alte Timer1.
3. **Alter Wiederholungsversuch.** Bei einem bis drei sichtbaren
   Einträgen bleibt der vordere Platz erhalten. Hier darf ein
   frischer Timer1 hinzukommen. Die Öffnungen und die kurze
   Rückkehr dieses Pfads werden gemeinsam mit dem neuen Aufruf
   berechnet. Wenn bei Ankunft kein Timer1 aktiv ist, darf jeder
   frische Aufruf eingreifen.

Damit sinken die ersten drei Öffnungskosten auf 486, 487 und
489 Takte. B34496 und O9253 können die Bytes 2 bis 5 von N239
betreffen. Der höchste Preis beträgt 84 + 489 + 495 + 80 + 33 =
1.181. Für die Folgelesungen bleiben beide Timer1-Aufrufe und
je 82 Takte für die früheren RX-Dienste enthalten.

Die alternative Vordergrundkurve mit ruhendem E und ohne aktiven
Zeiger bei Rückkehr lässt auch die M400-Sperre im Kostenmodell.
Dann genügen für die drei Lesungen 1.220, 1.549 und 1.633 Takte.

## Fünf Leerlauftermine vor dem ersten Warteeintrag

Das letzte Byte von N238 endet bei +31.161.077. Beginnend mit
+31.148.403 bleiben fünf aufeinanderfolgende Vergleiche bei
Abstand 3.001 leer. Beim fünften Flag um +31.160.407 sind B
und O erledigt. Selbst mit der weiteren Vordergrundkurve muss
Timer1 spätestens bei +31.160.711 ausgewählt sein. Während er
läuft, kann der Vordergrund die Queue nicht veröffentlichen.
Das nächste Flag liegt bei +31.163.408. Darf es bereits den
ersten Warteeintrag entnehmen, folgt der zweite frühestens bei
+31.263.409. Bis zum Ende des Nachlaufs bei +31.247.476 bleiben
**15.933 Takte Abstand**. Die schwächere Grenze von 928 Takten
benötigt die zusätzliche Bedingung zum ersten G1 nicht.

## Wiederholung

```sh
python3 -B -m unittest joint.wait_rxforkidlerx_test
python3 -B -m joint.wait_rxforkidlerx observe4 idle30-path.out forkcut28.out cal28-forkgrid.out fg30-quiet.out clk21-braketx.out
```

SHA-256 von `WAIT_RXFORKIDLERX` samt LF
`ad87798b3276ea18cce36ba80192504abc344188edb93c2a07baf150b0610608`.
