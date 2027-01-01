# ECMP-Wechsel während einer laufenden X-Linie

**Eine Neuberechnung zwischen zwei produktiven Timer1-Aufrufen
genügt.** Beide Varianten beginnen dieselbe X-Linie mit ECMP 419.430.
Nach der ersten Grundbuchung senkt der echte periodische Aufruf den
Faktor auf null, wenn der Planer schon E auf der Folgelage gesehen
hat. Allein der geplante Z-Hub ändert ihn nicht.

## Prüfablauf

Gleiche Geometrie wie in der [Konturprobe](contour.md). Im Tal bei
X65 Y40 liegt Z nominal und am Motor bei 2.880, vorige Schicht 2.560,
erste 320, Relief 128. Fluss 100 %, Advance 20 ms, E-Richtung
vorwärts, kein offener Auftrag, kein Vorhalt. Drei absolute G1 mit
dekodierten Feldern werden dem echten Dispatcher übergeben.

| G1 | Ziel | Zeitpunkt |
|---|---|---|
| 100 | X65,25 E0,125 F150 | vor dem ersten Aufwärmeintrag |
| 101 | Z2,50 E0,125 F300 | nach dessen Entnahme |
| 102 | X65,50 E0,25 F150 | früh nach der vierten Entnahme oder spät nach der X-Linie |

Der vorbereitete Ausgangspunkt bekommt einmal den fälligen
Kompensationsmerker. Danach setzt ihn nur noch der gelinkte
[Timer0 COMPB](https://github.com/Nibbels/Repetier-Firmware/blob/c48c392c0f0d8cd2fa074e57079126c48d5ed70c/Repetier/HAL.cpp#L1189-L1199).
Nach jedem G1 läuft der vollständige
[periodische Dienst](https://github.com/Nibbels/Repetier-Firmware/blob/c48c392c0f0d8cd2fa074e57079126c48d5ed70c/Repetier/Commands.cpp#L200-L232)
mit Processing, zwischen Kommandos bei fälligen Merkern mit NotBusy.
Der Trace prüft die Entnahme und den Aufruf von 0x7442 über 0x9ec8.
Ein Besuch ohne fällige Kompensation lässt ECMP unverändert.

## Zeitfenster

Zeitnull ist der erste Timer1-Vergleich für den Aufwärmvorlauf.
Einheiten sind CPU-Takte bei 16 MHz. Die Projektion summiert die
programmierten OCR1A-Werte plus eins einschließlich der Zwischenvergleiche
mit positiver Restzeit. Für COMPB ist eine ununterbrochene Folge
mit 4.096 Takten Abstand gewählt, erste Fälligkeit bei 4.096.

| Takt | Ereignis | ECMP früh / spät |
|---:|---|---:|
| 0, 100.001, 200.002 | drei Aufwärmeinträge | 419.430 / 419.430 |
| 253.952 | COMPB 62, Z ist geplant | 419.430 / 419.430 |
| 300.003 | letzter Aufwärmeintrag, danach ggf. G1 102 | 419.430 / 419.430 |
| 400.004 | Aktivierung der identischen X-Linie | 419.430 / 419.430 |
| 484.216 | erster produktiver Timer1-Aufruf | 419.430 / 419.430 |
| 512.000 | COMPB 125, danach Neuberechnung | 0 / 419.430 |
| 526.323 | zweiter produktiver Timer1-Aufruf | 0 / 419.430 |

* Nach erster und vierter Entnahme stehen bis zum nächsten Vergleich
  je 32.769 Takte zur Verfügung. Die Dispatcher kosten 17.507 bzw.
  19.627, Processing je 1.924. Einschließlich 722 für Timer1, bis zu
  neun PWM-Aufrufen à 400 und im zweiten Fenster eines weiteren
  Scanbesuchs von 1.842 bleiben mindestens 5.054 Takte frei.
* Nach COMPB 62 bleiben 11.588 Takte bis zum nächsten Timer1-Vergleich,
  nach COMPB 125 noch 14.323. Der Helfer benötigt höchstens 7.201
  in diesen beiden Fenstern. Vier PWM-Aufrufe zu je 400 passen dazu.
* Der erste X-Aufruf hinterlässt sieben offene Schritte einschließlich
  sechs Schritten Vorhalt. Für die Bedienung bis zur Abschaltung vor
  COMPB 125 sind 27.784 Takte verfügbar. Der Beispielbedarf von
  23.858 umfasst Timer1 mit 1.746, die erste Scharfschaltung mit 192,
  sieben Abstände à 38 Timer0-Ticks, acht COMPA-Aufrufe à 262 und
  sieben PWM-Aufrufe à 400.

## Bilanz und Grenze

| G1 102 | Grundbuchungen mit Zuschlag | Rest in Q23 | Netto nach E-Dienst |
|---|---:|---:|---:|
| früh | 1 von 35 | 419.430 | 35 |
| spät | 35 von 35 | 6.291.442 | 36 |

Nach 38 X-Flanken steht X bei 9.943 Schritten. Der letzte
Timer1-Aufruf gibt den Vorhalt frei. Noch vor der E-Bedienung gilt
früh netto 41, spät 42, jeweils p = −6 und h = 0. Die Differenz
ist damit bereits vor dem Rücklauf nachgewiesen. Die gesonderte
Bedienung der sechs Rückpulse führt in beiden Fällen auf p = h = 0.
Die nächste Z-Aktivierung darf zeitlich mit diesem Dienst überlappen.

**Die Zeitfenster sind bedingt.** Die Probe ordnet Ereignisse nach
den nominalen Vergleichsterminen und führt die Aufrufe getrennt aus.
Sie belegt Platz für die entscheidenden Besuche im skizzierten
Ausschnitt unter den angegebenen Lasten. Sie simuliert keine
Instruktionsunterbrechungen, laufenden Hardwarezähler, UART, den
gesamten Hauptschleifenaufwand oder reale Heizungsdienste. Bei
zusätzlicher Last zählt für A und D die Anzahl der Grundbuchungen
bis zur tatsächlichen Veröffentlichung. Die sechs weiteren
Kompensationstermine ändern den jeweiligen Faktor im Tal nicht mehr.
Einige Helfer würden dabei vom nächsten Timer1 unterbrochen.
Deren vollständige Abarbeitung vor der nächsten X-Flanke ist keine
Voraussetzung für die Bilanz.

[contour_period.py](contour_period.py) als Python-Modul
`parallel.b.contour_period` mit denselben drei Eingaben wie die
[Konturprobe](contour.md), auf Arduino #3000 und Native #1436.
