# X44 · Gemeinsame RX-Fristen nach dem Timer3-Umlauf

**N81 bis N83 halten die drei Lesefristen ein.** Das ergibt
1.518 V2-Bytes ab N15 pro Fahrt unter den geprüften Bedingungen
auf Arduino #2995. In diesen Fenstern treten in den vier
Referenzfahrten nur einzelne Lesungen auf. Die Rechnung lässt
auch Folgen bis zur dritten Lesung zu. Zeiten in CPU-Takten.

| RX | Erste Lesung | Zweite | Dritte | Größtes gemessenes Bytealter | Abstand zum nächsten ausgeschlossenen X nach der Frist |
|---|---:|---:|---:|---:|---:|
| N81 | 1025 | 1283 | 1422 | 276 | 1923 |
| N82 | 1025 | 1283 | 1422 | 278 | 408 |
| N83 | 1165 | 1423 | 1562 | 274 | 413 |

Der [Prüfer](wait_rxdebtspan.py) verwendet die
[Zustände nach X2270, X2311 und X2340](wait_rxnextcut.md)
und prüft die Projektionswerte wie in der
[Gegenprüfung bis N80](wait_rxpostreview.md). Zwischen den
Paketen liegt der [Umlauf von Timer3](wait_rxlatelease.md).
Die zusätzliche Arbeit für B28672 ist im
[Kalender](wait_rxlategrid.md) enthalten. Der früheste hier
verwendete Zustand folgt auf die Rückkehr bei +7.355.838. Alle
drei Fenster liegen damit innerhalb der zweiten
[Vordergrundgrenze](wait_rxlatefg.md). C ist 120.474.342.

* In N81 erreichen weder die Vorhaltänderung noch die
  Verrechnung bei X2277 die COMPA-Freigabe. Die
  [Maschinenpfade](wait_rxdebt.md) erlauben den negativen
  E-Saldo. N82 enthält keine Buchung.
* Für N83 gilt der spätere Schnitt. Das Feature-Wort ist
  bereits gesetzt, die Temperaturverwaltung bleibt beendet.
  Vom letzten positiven Puls ist die Abschaltung offen.
  Bei einer Fälligkeit von +7.591.962 reichen 900 Takte bis
  zur Auswahl und 145 bis zur Rückkehr bei +7.593.007.
  Auch weitere 1.886 Takte erreichen O7815 bei +7.602.842
  nicht. Neben der Abschaltung kann somit höchstens ein B
  mit bis zu 345 Takten eingreifen.

Alle Fälle lassen einen alten und einen frischen Timer1 zu.
Die getrennten Grenzen für jede Folge gelten ab dem ersten
Byteende. Die Speicherbedingungen in den Paketpausen, andere
Hostzeiten und das Verhalten am Gerät bleiben gesondert zu prüfen.

Auf das Verzeichnis der vier Pausenläufe folgen fünf Ergebniszeilen
gemäß `PINS` und die sechs Simulationseingaben oder das lokale
Zustandsverzeichnis wie bei POSTREVIEW. SHA-256 von
`WAIT_RXDEBTSPAN` mit LF
`e39eefe7dfcfdb9072fbc4683b4d0459345ff1c4074bbcdb4b862ef4fd88cdaa`.
Die [Tests](wait_rxdebtspan_test.py) prüfen auch ein aktives A,
ein abweichendes Feature und Gleichheit am Überlauf.
