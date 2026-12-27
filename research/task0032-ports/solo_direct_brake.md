# Bremsreferenz und Direktbewegung auf RF2000-X44

Der [Prüfer](solo_direct_brake.py) benötigt den Quellstand `92c853c816a87ebafe1fb12def40e025cdf3eb31`, das Arduino-Archiv #2994 und g++ mit C++11 und UBSan.

```sh
python3 -B solo_direct_brake.py "$CHECKOUT" "$CI2994"
```

Der historische Workflow-Job `current-brake-reference` übersetzt zwei Programme mit lokalen Headern. Der Prüfer führt dieselben Testkörper in getrennten Verzeichnissen zuerst mit den Werkzeugheadern und dann mit den Headern des Solo-Sketches aus. `StopTailEnergy.h` stimmt im Inhalt überein, `PreparedDirectProfile.h` weicht ab. Die Testausgaben einschließlich der Summen stimmen jeweils überein.

| Testkörper | Fälle | Gruppen | Weitere Prüfung |
| --- | ---: | ---: | --- |
| `current-stop-brake-replay.cpp` | 211.336 Pläne | 18.966.169 | 30.111 nicht ausführbare Pläne, Bremswege XY 506 und Z 519 Schritte |
| `current-prepared-direct-replay.cpp` | 33.479 zulässige Profile | 10.189.261 | 8.859.361 erste Bremsgruppen |

Die Gruppenreferenz allein prüft die Einzelentscheidung im aktuellen `StepExecutor` nur indirekt. Deshalb vergleicht der [Zusatztest](solo_direct_brake.cpp) die aus #2994 übernommenen Funktionen `armDirectStep` und `queuedEnergyPeriod` mit der Referenz für einen Schritt. Er prüft für alle Maximalraten von 1 bis 31.250 ausgewählte Direkt- und Bedienfeldbewegungen sowie längere Verläufe für sechs Raten. Die Energiegrenzen werden zusätzlich mit 64-Bit-Rechnung kontrolliert.

Bei 94.614 Profilen wiederholt der Test jede der 1.161.392 Schrittgrenzen dreimal. Er lässt die Bewegung weiterlaufen oder meldet den Stopp schon bei der ersten bzw. erst bei der zweiten Abfrage. Bis zur Abfrage bleiben Energie, Wurzel und Schrittzähler unverändert. Bei beiden Stoppzeitpunkten ergeben sich jeweils 1.035.528 erste Bremsschritte und 125.864 Rückgaben ohne weiteren Schritt. An 771.101 Grenzen unterscheidet sich die Energie beim Bremsen von der regulären Fortsetzung. Die weiteren Grenzen entstehen durch Fortschreiben der regulären Bewegung.

Der Host gibt Zustände und Abfragezeitpunkte vor und prüft die ganzzahlige Wurzel mit einer Ersatzfunktion. Der Test umfasst weder den AVR-Zeitablauf noch die Pulsabgabe oder die Abkürzung bei konstanter Geschwindigkeit außerhalb von `armDirectStep`.

Für H4 bleibt ein weiterer Nutzer relevant. Im historischen Job `current-direct-energy` liest der Generator beide lokalen Header, legt sie im Kandidatenverzeichnis ab und startet damit das Replay. Anschließend kopiert der Workflow sie in einen gesonderten Quellbaum und ruft dort Tests für Pause, Treiber und bewachte Fahrt auf. Diese Abhängigkeit ist statisch geprüft. Der historische Workflow wurde nicht ausgeführt. Eine Löschfreigabe folgt daraus nicht.
