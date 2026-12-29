# X44 · Direkte Abschaltung und die fünf Fehler beim Z-Warten

**Die fünf verbleibenden Adressen können mit einer gemeinsamen
Frist geprüft werden.** Die Tabelle gilt ab TX-Auswahl bei
250.000 Baud auf Arduino #2995. Sie verlangt den [Warteweg](wait_run.md)
mit alter Rückkehr bis 618, erstem RX-Abschluss während TX, warmen
Diensten, A ab 1.179 und den jeweiligen T- und Z-Bedingungen.
Die 10.196 gemeinsamen Phasen reichen bis zur ersten Empfangslücke.

| Zusätzliche Annahmen bei TX bis 84 | Timer1 ab | TCNT1 bis | B + TCNT1 bis | Byte 3 ab |
|---|---:|---:|---:|---:|
| Alle Abschaltgründe und Heizleistungen | 1.499 | 1.497 | 4.499 | 1.870 |
| Bei HeatWait belegte Queue, M116, TX bis 74 und passende Bettfrist | 1.532 | 1.464 | 4.466 | 1.482 |
| Abbau des Ausgleichs, freie Fristen und eingeschränkte Abschaltgründe | 1.403 | 1.593 | 4.595 | 1.353 |

B bezeichnet die vorzeichenbehaftete Zeitbasis. Es gelten die
[CTC- und Flagbedingungen](wait_deadline.md). Die erste und zweite
Zeile brauchen einen zusätzlichen Abstand auf dem Draht. In der
dritten Zeile reicht bei lückenloser Übertragung ein erster
RX-Abschluss ab Takt 73, sofern der konkrete TX so lange läuft.
Ein festes Sendeverhalten wird damit nicht vorausgesetzt oder erzwungen.

## Volle Abschaltung

Die [Einstellungsrechnung](wait_settings.md) liefert auch die Regel
für Bewegung und Druckgrenze. Für M = TX + alter Rest + F1 muss
die zweite RX-Auswahl vor Timer1, COMPB und Überlauf liegen.
COMPB und Überlauf sind ab Takt 1.532 möglich. Für die vierte
RX-Rückkehr genügt die jeweilige Obergrenze aus sechs Befehlen,
dem echten Folge-Timer1, 740 Takten für COMPB und Überlauf und
vier RX-Diensten. Die Fälle ohne volle Abschaltung enden vorab
auf ihrem eigenen kurzen Weg.

| Stelle | F1 bis | M bis | T ab | Byte 3 ab |
|---|---:|---:|---:|---:|
| Einstellungen `0x1168a` | 712 | 1.414 | 1.499 | 1.448 |
| Bewegung `0x246d0` | 589 | 1.291 | 1.379 | 1.325 |
| Druckgrenze `0x33072` | 597 | 1.299 | 1.383 | 1.333 |

Bei `0x27810` und `0x27812` mit F1 bis 795 kann COMPB bereits vor
der zweiten Auswahl eintreten. Der [Prüfer](wait_direct.py)
wiederholt für diese beiden den [vollständigen Vergleich](wait_terminal.md)
einschließlich der achten Auswahl. Bei T ab 1.499 reicht Byte drei
ab 1.869 bzw. 1.870. Einen Takt darunter bleiben jeweils 199 Phasen.
An der direkten CLI bleiben bei T = 1.497 und Byte drei ab 1.870
noch 464 Phasen. Die [Bedingungen für den M116-Zweig](wait_cut.md)
verkürzen F1 bei TX bis 74 auf höchstens 756. Alle anderen
Abschaltgründe der zweiten Zeile bleiben mit bis zu 719 bei TX bis
84 berücksichtigt.

## Lückenloser Empfang unter weiteren Bedingungen

Die dritte Zeile verlangt an allen fünf Stellen den
[Abbau mit 584 Takten](wait_settings.md), gültige Heizfristen
und I = 36. An den beiden gemeinsamen Stopps sind Transport
und Diagnosespeicher zugelassen, HeatWait bleibt ausgenommen.
Dort und bei den Einstellungen gelten ruhende Messung und
E-Richtungsbyte null bei allen jeweiligen Tests. Bei Bewegung und
Druckgrenze bleiben beliebige E-Richtungen und die vollen
Messkosten zulässig. Die Heizfristen gelten nur an den erreichten
Widerrufen. Dafür reichen bei TX die freien Vergleichsflags und
je 11 bis 12.500 Timer3-Schritte. Der längste Weg zu einer Probe
bei direkter CLI kostet höchstens 84 + 625 + 235 + 296 = 1.240.
Am IN davor können ein Befehl und ein RX hinzukommen, zusammen
höchstens 1.323. Das entspricht höchstens sechs Timer3-Schritten.

Für Einstellungen sind es 644 Takte F1, für den gemeinsamen
Stopp 651. Mit TX bis 84 ergibt der letztere
84 + 584 + 651 + 33 = 1.352 bis zum Lesen. Beim IN kann RX
schon vor CLI gewinnen. Der Prüfer berechnet zuerst die Kosten
in Abhängigkeit von den tatsächlichen Aufrufern und vergleicht
sie mit allen 48 Kombinationen der Teilkosten. Für die direkte
CLI gleicht er zusätzlich die Prüfung mit sieben und acht
Auswahlpunkten ab. Die gesonderten Zeilen mit E-Intervall ab
40 gehen in keine der drei gemeinsamen Aussagen ein.

[Gegenproben](wait_direct_test.py) für Grenzwerte und unzulässige
Übertragung auf HeatWait. Die Aussagen sind bedingt. Sie belegen
keine vollständige Druckhistorie. `releaseProof=False`.
