# Solo X44 · Zweite Rechnung für die E-Grenze

**Auf 80 mm reichen die eigenen X-Takte bei regulärer ECMP bis M221 200 %.** Die [Eingangsprüfung](solo_e_inputs.md) setzt mit ihrer einfacheren Zählung 197 % an. Bei voller ECMP steigt die entsprechende Grenze von 104 auf 105 %. Diese vier Werte gelten bei M220 von 25 bis 500 % unter den bisherigen Betriebs- und IRQ-Bedingungen. Die gesonderte Rechnung mit Zeitanker bleibt unverändert.

Der [Prüfer](solo_e_crosscheck.py) nutzt denselben Timer1-Graphen von Arduino #2995 und dieselben Zweigbedingungen wie die [Dichteprüfung](solo_e_density.md). Er sucht den kürzesten vollständigen Weg mit X-Flanke bis vor RETI. Ein zusätzliches Bit im Suchzustand hält fest, ob der Weg bereits bei 0x2d65e war. Die [Befehlszeiten](edge_floor.py) berücksichtigen den Drei-Byte-Programmzähler des ATmega2560 mit je fünf Takten für CALL und RET. Eintritt, RETI und andere Interrupts tragen null zur Untergrenze bei.

| X-Slot einer Linie mit E | Bisher | Vollständiger Weg |
|---|---:|---:|
| Letzter Slot zugelassen | 970 | 986 |
| Innen, Restzahl positiv | 1.024 | 1.040 |

Der Abzug je Linienende bleibt 54 Takte. Für N X-Schritte und höchstens e E-Grundbuchungen gilt nun T = 1.040 N / e − 54. An den Rändern eines Fensters sind 2 × 1.040 Takte gutzuschreiben. Auf 12.191 X bei M221 200 % kommen höchstens 1.792 Grundbuchungen. T beträgt 7.021,13 Takte. Bei 419.431 ECMP-Einheiten in 2⁻²³ erfordert der E-Dienst T > 6.666 × (1 + 419.431 × 2⁻²³), rund 6.999,30 Takte. Bei 201 % ergeben sich bereits im neutralen Durchlauf 1.801 Grundbuchungen und nur 6.985,78 Takte. Das Verfahren lässt hier keine Entscheidung mehr zu. Für die kurzen und gemischten Linien bleibt die Grenze bei 114 %.

Die Kontrollrechnung reproduziert alle 24 bisherigen Tabelleneinträge und prüft je eine Million Buchungszahlen für die drei Saldozeilen. Zusätzlich vergleicht sie 513 Bewegungen bei 268 M221-Werten und 71 ganzzahligen DigitFlow-Mengenfaktoren mit den Mengen- und Vorhaltgrenzen. Pro Fall prüft sie sechs Rundungsreste einschließlich beider binary32-Ränder. Der Versuch mit der unveränderten Klasse `ExtrusionCompensation` prüft die Restidentität und die Obergrenze für 10.800.000 vorzeichenbehaftete Fenster. Diese Stichproben ergänzen die algebraische Herleitung.

```sh
python3 -B "$R/solo_e_crosscheck.py" "$CURRENT" "$ZIP"
```

Eingaben wie für die Eingangsprüfung mit NumPy, NetworkX 3.4.2 und C++11. Der Nachweis betrifft die E-Nachführung unter den genannten Bedingungen. Er belegt weder eine erreichte Geschwindigkeit noch die Eignung eines so hohen Materialflusses für die Hardware. `releaseProof=False`.
