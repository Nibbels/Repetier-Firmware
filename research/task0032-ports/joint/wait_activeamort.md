# X44 · Timer1 bei unveränderter Auftragsmenge

**393 Timer1-Aufrufe kosten im regulären X-Fall zusammen höchstens
2.186.687 Takte**, einschließlich 231 Takten je zusätzlicher
COMPA-Freigabe. Die Anzahl der Aufrufe muss die jeweilige Anwendung
begrenzen. Andere verschachtelte Dienste und die regulären
COMPA-Ausführungen sind getrennt zu rechnen.

## Ohne Annahme über die Geometrie

Der [Prüfer](wait_activeamort.py) verwendet für Arduino #2995 den
[Graphen mit Aufrufkontext](timer_phase.py) und die G1-Schleifengrenzen
aus `irq-cpu.json`. Es gelten dessen Voraussetzungen zu gültigen
Objekten, Stack, ABI, atomaren Veröffentlichungen und Schleifenzählern.
Timer1 sperrt sich selbst. Alle gezählten Aufrufe kehren regulär zurück.

Der kürzeste Weg von `0xe5ba` bis zum einzigen RETI bei `0xe6a2`
kostet einschließlich acht Takten für Eintritt und Sprung sowie fünf
für RETI **149 Takte**. Die Kantenpreise berücksichtigen beide Richtungen
der Verzweigungen und die Breite übersprungener Befehle. Zusammenfallende
Sprungziele mit unterschiedlichem Preis gibt es hier nicht. Von den
22.101 Zuständen enthalten 13 den STS bei `0x2ee72`. Keiner liegt auf
einem Zyklus, höchstens drei liegen auf demselben Weg. Damit reichen
`FULL = 12.935 + 3 × 231 = 13.628` Takte pro Aufruf unter dem genannten
COMPA-Ansatz. Die obere Grenze verwendet zehn Takte für den Eintritt.

## Eigenzeit je regulärem Aufruf

Es gelten die [regulären Timer1-Bedingungen](wait_activecharge.md)
mit Terminal null, ohne Pause, direkte Bewegung, Stopp, Abschaltung
oder fällige Heizabschaltung. Kein Bewegungsfehler bei `0x246cc`.
Nur X als nominale Raumachse, E und Z-Korrektur bleiben erlaubt.
Ein aktiver Zeiger erfordert eine belegte Queue. Die zweite Abfrage
bei `0x313ce` setzt im regulären Graphen die erste bei `0xebe0`
voraus. Es gibt keinen direkten Schreiber dazwischen oder in den
anderen Diensten. Indirekte Zugriffe müssen ihre Objekte einhalten.

Der Prüfer trennt aktive und inaktive Zeiger und behält jeweils alle
Wege zum RETI. Der vorhandene `timer1_path_budget.Plan` rechnet die
neun Arten von Schleifenkanten mit den Zeugen des geprüften Bildes.
Jeder Zustand erhält den teuersten seiner verbliebenen Ausgänge.
Vier Marken teilen die Wege nach tatsächlich besuchten Funktionen auf.

| Weg | Eigenzeit bis | Verrechnet |
|---|---:|---:|
| Ohne Marke | 4.859 | 4.860 |
| Nur Abschluss bei `0x2cfa6` | 4.960 | 4.961 |
| Nur Skalendivision bei `0x2cd24` | 5.640 | 5.641 |
| Nur Ruheperiode bei `0x2cbaa` | 6.156 | 6.157 |
| Ruheperiode und Division | 6.937 | 6.938 |
| Initialisierung bei `0x2ceb2`, auch zusammen mit anderen Marken | 10.714 | 10.718 |

Die aktive Variante enthält 11.845 Zustände, die inaktive 5.267.
Beide Aufrufe bei `0x2d45a` und `0x2d4fa` liegen im selben gesperrten
Abschnitt ab CLI bei `0x2d32c`. Nach einem STS im ersten steht
TIMSK0-Bit 1 durch ORI bei `0x2ee70`. Bis zum zweiten Aufruf gibt es
in den 198 untersuchten Zuständen keine Öffnung und keine Löschung.
LDS und SBRS ab `0x2d4f4` überspringen ihn dann. Außerhalb dieser beiden
Aufrufkontexte bleibt auf jedem Weg höchstens ein STS. Somit genügen
**zwei STS** pro aktivem und einer pro inaktivem Aufruf. Auch ohne
Längen- und Energieannahmen reicht im regulären Fall `10.718 + 462`.

## Wann die Summe kleiner wird

Während des gesamten Intervalls keine Veröffentlichung, Wiederaufnahme,
vorzeitige Beendigung oder Umschreibung einer Bewegungszeile im Vordergrund.
Eine aktivierte Linie läuft regulär bis zum Ende ihrer X-Schritte.
Ein am Anfang schon aktives Segment darf beliebig weit fortgeschritten sein.
Bei 40 Queue-Plätzen erlaubt `FLAG_REPEAT_DONE` bis zu 80 Segmente.
Das [V2-Profil](wait_job.py) liefert im ersten binären G1 die Differenz
1.402 und anschließend 30 oder 31 X-Schritte. Die Anwendung muss
sicherstellen, dass auch die tatsächlich aktivierten vollständigen
Segmente mindestens 30 Schritte enthalten. Die Hostdaten allein schließen
eine Aufteilung in kürzere Segmente nicht aus.

* Pro Aufruf gibt es höchstens einen abgeschlossenen Schritt. Der Prüfer
  zählt die Marken `0x2d968` und `0x294b2` zusammen. Zwischen zwei
  Initialisierungen muss ein ganzes Segment abgearbeitet werden.
  Das gilt gesondert auch für zwei Abschlüsse. Warten auf die letzten
  E-Impulse und Wiederholungsversuche verbrauchen keine weiteren Schritte.
* Die Intervallskala bleibt während der Rechnung konstant. Die Dienste
  schreiben `0x0356/7` nicht. Nur die Initialisierung und der
  Skalenvergleich schreiben `0x0790/1`. Vor der Division wird der neue
  Wert gespeichert. Pro Segment reicht eine Division, einschließlich
  eines weiteren möglichen Segments am linken Rand.
* Für die engere Summe sei bei jeder erneuten Berechnung im laufenden
  Segment die vorige Wurzel positiv. Beide Wurzeln sind höchstens
  31.250. Ihre Summe läuft nicht über. Die Ruheperiode braucht die
  Summe null und bleibt damit auf Initialisierungen beschränkt.

Eine hinreichende Bedingung für die letzte Annahme sind gültige
Energieprofile mit exakten ganzzahligen Wurzeln, positiver Beschleunigung,
ohne Bremsanforderung und mit positiver Zielrate seit Aktivierung.
Bei gültiger Q10-Skala null oder 1.024 bis 20.480 genügt dafür
`vMax ≥ 20`. In `StepExecutor.cpp` ist die Grenze vor dem letzten
Schritt bei gewöhnlichem Horizont mindestens der doppelte
Beschleunigungswert oder unbeschränkt. Beim abgeflachten Horizont null
ist die Austrittsenergie positiv. Der abgeflachte fallende Fall startet
positiv und begrenzt zusätzlich auf mindestens die bisherige Energie,
wenn die ursprüngliche Grenze höher liegt. Der begrenzte Schritt zum
positiven Ziel bleibt daher bis zur letzten inneren Grenze positiv.
Auf der gewöhnlichen Bremsrampe fällt die Grenze je Schritt genau um
den doppelten Beschleunigungswert. Der letzte Schritt selbst darf bei
null enden. Eine Prüfung aller tatsächlich aktivierten Profile steht aus.

Für `n` ausgewählte Aufrufe unter insgesamt `total` unmittelbar
aufeinanderfolgenden Timer1-Aufrufen ist
`m = min(2 × slots, 1 + ⌊total / minimum⌋)` eine obere Grenze sowohl
der Initialisierungen als auch der Abschlüsse. Auch separat verbuchte
Aufrufe zählen zu `total`. Der [Prüfer](wait_activeamort.py) verwendet
`min(11.180 × n, 5.322 × n + 5.959 × m + 781 × (m + 1))`.
Die 5.959 sind die Aufschläge 5.858 und 101. Ein gemeinsamer Wechsel
darf beide erhalten. Für 357 ausgewählte Aufrufe unter 393 reichen
1.995.095 Takte.

## Nachprüfung

Ab `research/task0032-ports` mit aktiven Assertions, NetworkX 3.4.2
und Quellstand `1b16d032`. Bei vollständigem Quellbaum als erstem
Argument entfällt das dritte Argument.

```sh
python3 -B -m unittest joint.wait_activeamort_test joint.wait_activeack_test
python3 -B joint/wait_activeamort.py "$W/source" "$W/2995.zip" "$W/Csrc" | tail -1 | sha256sum
```

Der Prüfer verwirft zehn Operandänderungen. Die [Tests](wait_activeamort_test.py)
prüfen zusätzlich Zyklen, Preisüberschreitungen, Teilfolgen und kurze
Segmente. SHA-256 der letzten Zeile samt Kennung und LF
`4e3b5f9ded14d77259c26902790e15ac58aad7469c4aee1e1a2737105e036dcb`.
Kein Nachweis einer vollständigen Fahrt oder einer Hardwarefreigabe.
