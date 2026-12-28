# Solo X44 · Dauer eines einzelnen COMPB in double

**604 Takte genügen für einen Aufruf von Vektor 22**, wenn die beiden
folgenden Bedingungen an den tatsächlichen Lesestellen gelten. Die Grenze
umfasst Hardwareeintritt, Vektorsprung und RETI mit 5 + 3 + 5 Takten.
Die Wartezeit bis zur Auswahl und der danach fortgesetzte Befehl kommen
bei Bedarf gesondert hinzu.

* Die Werte aus TIFR3 bei 0xd1c4 und TIMSK3 bei 0xd1c6 erfüllen
  `(TIFR3 & TIMSK3 & 6) == 0`. Der erste Test erkennt keine abgelaufene
  aktive Heizfreigabe.
* Erreicht der Aufruf 0xd322, liegt der dort gelesene ADC-Zähler zwischen
  0 und 30. Nach dem Inkrement bleibt er unter 32. Ein Aufruf ohne
  neuen Messwert ist ebenfalls eingeschlossen.

**322 Takte** genügen unter drei weiteren Bedingungen. Der Wert
`compensationCountdown` bei 0xd1da ist ungleich 1. Der Heizungszähler
`h` bei 0xd20a ist ungleich null und `((h + 2) & 4) == 0`. Dann entfallen
Kompensationsereignis, PWM-Rahmenbeginn und Tastenscan. Lüfterregelung,
Abschaltflanken und periodische Zähler bleiben in beiden Rechnungen offen.

## Wie die Grenze entsteht

Der [Prüfer](solo_split_pwm.py) verfolgt ausgehend von 0xd17e den
Programmzähler und die Rücksprungadressen bis zum RETI bei 0xd566. Er
bewertet Sprünge und übersprungene Befehle je Kante. Das lokale
[Versuchsabbild](solo_split.md), die Werkzeugkette und die Annahmen zu
intaktem Stack, Speicher und gesperrtem Interrupt gelten wie bei der
[Pfadanalyse](solo_split_paths.md).

| Fall | Höchstens Takte |
|---|---:|
| Kurzer Fall mit den drei Zusatzbedingungen | 322 |
| Rahmenbeginn mit h = 0, auch mit Kompensation | 554 |
| h ungleich 0, kein Laden eines von null verschiedenen unteren Tastencodebytes | 604 |
| h ungleich 0, ein solches Byte wird geladen | 601 |
| Kontrollrechnung für h ungleich 0 ohne Zusammenhang der Tastentests | 628 |

Bei Rahmenbeginn schreibt 0xd274 den Wert 2. Die erneute Abfrage bei
0xd432 kann daher keinen Tastenscan auslösen. In den übrigen Fällen
können Tastenscan und Kompensation zusammenfallen.

Der Tastenscan besitzt zwölf Stellen, die ein von null verschiedenes
Byte nach r16 laden. Bis zum Vergleich bei 0xd662 kann es danach
keinen Wechsel auf null geben. Auch der Aufruf von `millis()` erhält es.
Damit muss 0xd666 den Zweig für einen Tastencode ungleich null nehmen.
Fehlen alle zwölf Ladestellen, ist bei Erreichen von 0xd490 der
Tastenzähler in r24 null. Der Sprung bei 0xd492 ist dann zwingend.
Die Gegenrechnung mit 628 Takten kombiniert zwei unvereinbare Zweige.

Aufruf mit denselben Pfaden wie für `solo_split_paths.py` und aktivierten
Assertions. Die erwartete Schlusszeile lautet
`SPLIT_PWM 322 604 releaseProof=False`. Die Rechnung beweist keine
Häufigkeiten dieser Zustände. Insbesondere braucht ein abgeschlossener
ADC-Block eine eigene Schranke.
