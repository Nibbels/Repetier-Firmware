# X44 · Rückkehr nach B27370

**Bei C + 2.245.911 steht die Firmware am äußeren Schleifenkopf
nach X457.** Beide E-Impulse der Freigabe an X351 sind abgerechnet.
Der [Prüfer](wait_rxcruisecut.py) bindet den beobachteten Zustand im
Arduino-Bild #2995 an dieselbe Fahrt wie die
[frühere Rückkehr](wait_rxwakecut.md). C ist 120.474.342.

* Das Speicherbild samt 32 Registern, die Adresse `0x36304`, der
  Stapelstand, die fehlende Unterbrechung und die bisherigen Zähler
  stimmen überein. Alle 728 bisherigen Lesungen einschließlich
  ASCII-Vorlauf sind registriert. Die Temperaturverwaltung hat ihre
  Aufrufkette verlassen. Ein gelöschtes Tick-Bit allein genügt dafür
  [nicht](wait_rxgrant.md).
* B27436 ist der letzte fällige COMPB, sein Zähler steht auf 66.
  Seit B27370 sind Temperatur- und Feature-Bit abgearbeitet. Der
  Druckzähler steht auf null, E0 ist ausgewählt und hat 190 °C Ist
  und 210 °C Soll. Das nächste Feature ist bei +2.777.818 fällig,
  der nächste Temperaturtick bei +3.576.538. Diese Termine setzen
  die Fortsetzung des [Rasters](wait_rxcruisegrid.md) voraus.
* Der Zeiger zeigt auf Platz 20, der Ring enthält 25 Einträge.
  N15 hat noch 945 von 1.402 Schritten. Der E-Fehler ist 976,
  der Saldo null, die Richtung positiv und COMPA gesperrt. Die
  gespeicherte Austrittsrate ist 987. Die separat abgelegte
  Reservierung bei `0x0792` ist 987², die Zielrate 14.939 und die
  ursprüngliche Schrittsumme 1.402. Das Energiefeld enthält
  458 × 457.140, die Wurzel 14.469 und das Intervall 1.107.
  Die Skala bleibt neutral. Die Z-Differenz ist null.

Das ist eine zusätzliche Voraussetzung für den Anschluss der
Empfangsrechnung. Der Zeitpunkt folgt weder aus der Zahl der
gelesenen Bytes noch allein aus dem Timer0-Raster. Vergleichbare
Abläufe brauchen die jeweiligen Zustandsbedingungen vor dem ersten
betrachteten Byteende. Keine Übertragung auf beliebige Hostzeiten.

Mit aktiven Assertions und denselben sechs Eingaben wie bei der
[Referenzfahrt](wait_rxphase.md) erzeugt der Prüfer die markierte
Zeile `WAIT_RXCRUISECUT`. SHA-256 einschließlich LF
`201201c58ced979795de6481c4225fafee3a0a9774f0c2f6ca30926c110d7541`.
Die Regressionen stehen in [wait_rxcruisecut_test.py](wait_rxcruisecut_test.py).
