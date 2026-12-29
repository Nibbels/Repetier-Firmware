# X44 · Gemeinsame E-Fristen für die erste RX-Folge

Bei den [kurzen Rückwegen](wait_window.md) reichen **21 Timer0-Schritte
für alle 214 Paare bei fortgesetzter Fahrt**. Dazu werden die
[übrigen Vordergrundstellen](wait_short.md) mit denselben kurzen
Rückwegen erneut geprüft. Bei freier Timer3-Probe an drei weiteren
Heizstellen und ausreichendem Abstand zum nächsten Timer1 am aktiven
Schritt reichen 19 Schritte. Die [Registerbedingungen](wait_counter.md)
gelten jeweils bei TX. Sie müssen für den tatsächlichen Betrieb noch
belegt werden.

Für TX bis 84 bei Arduino #2995 gilt die Tabelle bis zur ersten
Empfangslücke auf den 10.196 gemeinsamen Phasen. A bezeichnet die
früheste erlaubte Auswahl von COMPA ab TX, T die früheste Auswahl
des nächsten Timer1. Die Angaben sind hinreichende Grenzen in
CPU-Takten. Eine Zeile gilt jeweils als Ganzes.

| Bedingungen | T bei Schritt und Heizfreigabe | T beim Z-Warten | A Fahrt | A breit | Timer0-Schritte |
|---|---:|---:|---:|---:|---:|
| Kurze Rückwege | 1 | 1.179 | 1.320 | 1.341 | 21 |
| Zusätzlich freie Proben und T beim Schritt | 1.071 / 1.092 | 1.179 | 1.179 | 1.179 | 19 |
| Zusätzlich späterer Timer1 beim Z-Warten | 1.071 / 1.092 | 1.496 | 1.095 | 1.100 | 18 |

Die breiten Spalten umfassen **268 von 273** Paaren. Die
[fünf Fehler beim tatsächlichen Warten](wait_fault.md) bleiben
ausgenommen, auch wenn sie unter weiteren Bedingungen separat
abgedeckt sind. Die sieben anderen Fehler setzen ihre eigenen
Rückwegbedingungen einschließlich A ab 1.100 voraus.

* Für alle Zeilen gelten die [Bedingungen am Z-Test](wait_grant.md)
  mit tatsächlichem Warten, alter Rückkehr bis 618, der zur Spalte T
  passenden Z-Frist und freien Timer3-Proben an den beiden Heizstellen.
  Hinzu kommen die kurzen Wege ohne Z-Uhr bei `0xe7f6` und `0xe802`
  und ohne Aufwärmzweig bei `0x28454`.
* Die beiden weiteren Zeilen verlangen freie Timer3-Proben auch
  bei `0xe7f6`, `0xe802` und `0x28454` jeweils mit `0xe438`.
  Den Zeitpunkt prüfen wir nur am CLI-Einstieg. Bis zu den Proben
  gibt es nach TX keine Öffnung. Die Zählerbedingung TOV3 frei und
  TCNT3 bis 65.531 genügt unter den bisherigen Timer3-Bedingungen.
  Für den aktiven Schritt gilt T **nur** bei `0x2d216 × 0xe438`,
  der erste Wert bei Fahrt und der zweite im breiten Modell.
* Bei [direkter Übernahme](zqueue_run.md) entfallen beide Z-Stellen.
  Für die zweite und dritte Zeile reichen dann A ab 1.095 bzw. 1.100,
  und alle 273 breiten Paare sind bedingt abgedeckt.

Der [Prüfer](wait_scope.py) nimmt pro Paar die kleinste durch
mindestens einen Weg belegte Grenze und danach über alle Paare das
Maximum. Für die Kombination der freien Probe mit kurzem Rückweg
wiederholt er beide Suchverfahren. Es gibt keinen pauschalen
Zeitabzug für den Folgeeintritt. Die [Gegenproben](wait_scope_test.py)
kontrollieren unter anderem, dass die T-Frist des aktiven Schritts
nicht auf den benachbarten IN-Einstieg übertragen wird.
`conditional=True`, `releaseProof=False`.
