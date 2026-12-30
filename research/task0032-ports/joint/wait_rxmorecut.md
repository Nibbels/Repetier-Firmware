# X44 · Eintrittszustände N98 bis N106 beiderseits von B29130

Der [Prüfer](wait_rxmorecut.py) setzt die Referenzfahrt von
[HIGHCUT](wait_rxhighcut.md) fort. Alle Zeitangaben zählen ab
C = 120.474.342. Die Spalte RX nennt das nächste empfangene
Paket, die Spalte Slot die aktive Bewegungslinie.

| RX | Slot | X | Schnitt | Erstes Byteende | Timer1 | B | Overflow |
|---|---:|---:|---:|---:|---:|---:|---:|
| 98 | 63 | 2879 | 9133422 | 9136425 | 9134801 | 9134810 | 9142938 |
| 99 | 64 | 2915 | 9235867 | 9237352 | 9237260 | 9237210 | 9241242 |
| 100 | 65 | 2949 | 9333381 | 9336521 | 9334761 | 9335514 | 9339546 |
| 101 | 66 | 2982 | 9428074 | 9429205 | 9429527 | 9429722 | 9437850 |
| 102 | 67 | 3017 | 9526964 | 9531212 | 9528340 | 9528026 | 9536154 |
| 103 | 69 | 3051 | 9627236 | 9627509 | 9628357 | 9630426 | 9634458 |
| 104 | 70 | 3087 | 9729530 | 9729821 | 9730650 | 9732826 | 9732762 |
| 105 | 71 | 3120 | 9823576 | 9824370 | 9824697 | 9827034 | 9831066 |
| 106 | 72 | 3154 | 9919054 | 9920572 | 9920447 | 9921242 | 9929370 |

Alle neun Schnitte liegen an der ersten offenen Grenze nach
Timer1 und einem Vordergrundbefehl. Die jeweils letzte
COMPA-Abschaltung ist vollständig beendet. Timer1, COMPB und
Overflow sind noch nicht fällig. Die Empfangswarteschlange
ist leer. Der Prüfer bindet auch die Zahl der gelesenen Bytes,
den Stand der Befehlsausführung, das TX-Freigaberegister und
die letzten Vektorzeiten an die beobachteten Zustände.

## Bewegung und Warteschlange

Der Vergleich der vollständigen Einträge N63 bis N75 bei
8.421.651, 8.940.072 und 9.034.625 ergibt drei identische
Folgen von je 845 Bytes. N74 liegt im letzten physischen
Slot bei 0x164a, N75 im ersten bei 0x0c63. N74 enthält
bereits die Austrittsenergie 6.821², N75 die Rate 6.821.
Damit bleibt die Reichweite des konstanten Abschnitts begrenzt.

Bei jedem Schnitt vergleicht der Prüfer den aktiven Eintrag
einschließlich Restweg und die beiden direkten Nachfolger
bytegenau. [MOREX](wait_rxmorex.md) ordnet jedem Schnitt
sein Bewegungsfenster zu. Bis einschließlich N106 sind Rate
und E-Vorlauf an allen neun Eingängen 7.673 und 17. Die
Sollperiode beträgt 2.086 Takte. Das letzte Fenster endet
mit X3160 vor dem Übergang zu N74.

Die vier Pausenspuren liefern zwischen dem Schnitt vor N97
und dem Ende des N106-Fensters dieselben zehn Entnahmen
bei 0x28484 und neun Veröffentlichungen bei 0x1707a. Die
Belegung fällt zwischen den Paketen einmal auf 27. Vom
jeweiligen Schnitt bis zum letzten Byteende zuzüglich
1.919 Takten bleibt sie in N98 bis N100 bei mindestens 29
und in N101 bis N106 bei mindestens 28. Diese Zahlen sind
Beobachtungen der vier Läufe.

## Feature-Termin und Vordergrund

Das Fenster von N98 endet bei 9.151.784. Der nächste
Feature-Termin B29130 liegt laut [HIGHGRID](wait_rxhighgrid.md)
bei 9.183.962. Alle vier Läufe zeigen die Auswahl bei
9.184.083, die Speicherung bei 9.184.166 und die Rückkehr bei
9.184.413. Damit kostet die Ausführung 330 von höchstens 336
Takten. Auch die äußerste Grenze von 2.528 Takten ab dem
Flag liegt vor dem Schnitt von N99.

B29130 ist kein Temperaturtermin. Nach diesem Feature-Termin
belegt jeder weitere Schnitt den erwarteten COMPB-Zähler,
leeren Tick-Speicher, eine Druckprobe und die unveränderten
Timer3/5-Vergleichsregister. Die letzte geprüfte Frist endet
bei 9.935.931, vor B29325 bei 9.982.682. Die neun Fenster
liegen damit unter den Voraussetzungen von
[HIGHFG](wait_rxhighfg.md) in der engen Vordergrundkurve.
Die gemeinsame RX-Rechnung und der Nachweis über beliebige
Vorgeschichten bleiben gesonderte Aufgaben. Keine Freigabe
für den Betrieb am Gerät.

## Wiederholung

Auf die Ergebniszeilen POSTFG, HIGHFG, HIGHGRID und MOREX
mit LF folgen das Verzeichnis der vier Pausenspuren und
die sechs [Simulationseingaben](wait_rxphase.md). Der
Prüfer erzeugt HIGHCUT im selben Lauf erneut und prüft
dessen SHA-256. Die [Tests](wait_rxmorecut_test.py) prüfen
zusätzlich die Vektorzeiten, X-Flanken, E-Pulse, Belegung
und veränderte Einzelfelder. Assertions müssen aktiv sein.

```sh
python3 -B -m unittest joint.wait_rxmorecut_test
python3 -B joint/wait_rxmorecut.py "$POSTFG" "$HIGHFG" "$HIGHGRID" "$MOREX" "$RUN" \
  "$FW2992" "$ZIP2992" "$BOOT" "$OBJDUMP" "$APP2995" "$ZIP2995" | tail -1 > "$MORECUT"
python3 -B -m joint.wait_rxmorecut_test "$RUN" "$MORECUT"
```

SHA-256 von `WAIT_RXMORECUT` mit LF
`30feb73c0b6f4f21148558a731208a1d96cfa8638d12355d8bdea1bfb14923cd`.
