# Solo · Frühe Rückkehr aus Timer1

[solo_timer_bypass.py](solo_timer_bypass.py) erweitert die [Timer0-Rechnung mit laufendem Vorgänger](solo_timer_carry.md) auf eine letzte Notverriegelung und eine begrenzte Anzahl mechanisch gesperrter Timer1-Aufrufe auf RF2000-X44. Es gelten dieselben Eingaben, Register- und Besitzbedingungen, zusätzlich die [engere COMPA-Pfadprüfung](solo_tx_phase.md). Das Skript wiederholt die frühere Rechnung im selben Lauf.

```sh
python3 -B "$R/solo_timer_bypass.py" "$CURRENT" "$ARDUINO"
```

CURRENT ist der saubere Firmwarestand `1b16d032`, ARDUINO das vollständige Archiv #2995. Die Ausgabe enthält auch je eine Überschreitung der konservativen Rechengrenze als Gegenprobe.

## Zwei Rückwege

Die 280 ohne `0xe7a0` erreichbaren Zustände haben I gelöscht. Auf keinem dieser Wege gibt es eine neue COMPA-Freigabe. Bis RETI sind höchstens 296 Rumpftakte und zehn Takte für Eintritt und Sprung nötig. Der Prüfer verfolgt alle Rückwege bis RETI und unterscheidet zwei Schreibfolgen.

- Die Zustände 1 bis 6 an `0x0aa2` führen über `0xe612` bis `0xe618` zum Löschen von OCIE1A. Danach folgt unmittelbar der Rückweg. Die Löschwirkung gilt für die Folge `0xe612 → 0xe616 → 0xe618`. Ein Sprung aus dem regulären Timer1-Ende erreicht dieselbe Speicherstelle mit einem anderen Registerwert. Der frühe Fall darf den letzten, bereits mit 404 Takten bezahlten Timer1-Eintritt ersetzen. Bis zum betrachteten Fristende kommt kein weiterer Timer1.
- Der mechanische Rückweg schreibt 3.000 nach OCR1A und lässt die Freigabe bestehen. Jede solche Rückkehr im Fenster kostet zusätzlich bis zu 306 Takte und einen weiteren Wiedereintritt in den Vordergrund. Ein beim Schnitt bereits laufender Aufruf zählt mit.

Der Wortvergleich prüft die sechs direkten Schreibstellen für TIMSK1. Wie in der Grundrechnung sind intakte Zugriffe einschließlich indirekter Speicherzugriffe erforderlich. Die Initialisierung wird nicht erneut betreten, der reguläre Wiedereinschaltpfad des Timer1 ist beim terminalen Rückweg unerreichbar. Die Timer0-Uhr und die Freigaben für COMPB und Überlauf müssen bis zum jeweiligen Fristende weiterlaufen. Die Abschaltung vor einem absichtlichen Reset gehört nicht zum betrachteten Betrieb.

## Zusätzliche Kosten

Bei durchgehend wartendem, freigegebenem COMPA gehen nur Timer1 und bereits begonnene Dienste vor. Die ursprüngliche Grobsumme bis zur Auswahl beträgt 4.369 Takte. Für drei mechanische Rückwege kommen je 306 Takte hinzu. Ein möglicher letzter terminaler Eintritt passt in die schon enthaltenen 402 Takte. Vier weitere Vordergrundabschnitte kosten einschließlich des Fortsetzungsbefehls je höchstens 1.006 Takte. Mit 262 Takten für COMPA selbst folgen höchstens 9.573 Takte. Auch bei beibehaltenem Ziel reicht dieses Ergebnis einschließlich der bis zu neun Takte für die Freigabe vor der nächsten unveränderten Gleichheit. Diese gröbere Schranke dient ausschließlich der Rechnung zum zeitlichen Abstand der Auswahlen.

Für die autonomen COMPA-Dienste wird der verknüpfte Grenzwert 236 verwendet. Nach einer erkannten Heizfristüberschreitung kann im selben nicht verschachtelten Aufruf kein E-Puls mehr folgen. Für jede erneute Freigabe bleibt der Zuschlag von 262 Takten bestehen. Zwei aufeinanderfolgende COMPB kosten zusammen höchstens 1.402 + 690 Takte, da höchstens einer davon eine ADC-Veröffentlichung enthalten kann.

Es seien a die Zahl der autonomen COMPA-Auswahlen einschließlich eines Überhangs, b die verdrängenden COMPB, m die frischen Timer1-Aufrufe, die alle drei ersten Öffnungen passieren, und j die mechanischen Rückwege. Ein alter Timer1 vor der ersten Öffnung zählt wie ein neuer Eintritt. Bleibt ein älterer Timer1 ab der ersten Öffnung im Fenster aktiv, bleibt die unveränderte Teilwegschranke maßgeblich. Bei Rückkehr hat sein Endstück höchstens eine erneute COMPA-Freigabe. Damit reichen für die anderen Teilwege höchstens n = a + 1 + m + 2 COMPA-Auswahlen und 1 + n + b offene Timer1-Befehle.

Für jede betrachtete Vordergrundstelle ist m die tatsächliche Zahl der bis dahin abgeschlossenen frischen regulären Timer1-Aufrufe. Im Vordergrund zählt neben einem laufenden Befehl jede mögliche Rückkehr. Von n + b Diensten müssen mindestens 3m **innerhalb** der frischen Timer1-Aufrufe zurückkehren. Hinzu kommen höchstens ein alter Timer1, m reguläre Rückkehren, j mechanische und eine letzte terminale Rückkehr. Somit braucht der Vordergrund höchstens 1 + n + b − 3m + 1 + m + j + 1 ≤ a + b + 6 + j − m ≤ a + b + 6 + j offene Befehle. Die größte benutzte Pfadkurve bleibt innerhalb der bereits geprüften 23 Befehle. Die Herleitung gilt auch für das Präfix bis zum ersten denkbaren Überschreiten dieser Grenze.

## Ergebnisse und Zählbedingung

Alle Angaben in CPU-Takten. Die einmalige letzte Notverriegelung ist in jeder Zeile zulässig. Die zusätzliche Zahl j zählt nur mechanische Rückwege.

| Frist und Fenster | E-Intervall | j = 0 | j = 1 | j = 2 | j = 3 | j = 4 |
|---|---|---:|---:|---:|---:|---:|
| OCR0B ohne laufendes B, 4.032 | 31 bis 254 | 3.708 | 4.016 | 4.324 | – | – |
| OCR0B mit laufendem B, Rückblick auf 8.128 | 31 bis 254 | 2.819 | 3.129 | 3.436 | 3.746 | – |
| Überlauf bis Quittung, 16.384 | 31 bis 254 | 15.457 | 15.970 | 16.278 | 16.587 | – |
| Überlauf bis Quittung, 16.384 | 36 | 15.220 | 15.527 | 16.040 | 16.348 | 16.657 |

Für OCR0B mit laufendem B wird wie in der Grundrechnung vom Ergebnis ab dem vorherigen Flag ein Raster von 4.096 abgezogen. Es genügt, wenn in jedem 4.032-Takt-Fenster höchstens ein mechanischer Rückweg liegt und in jedem 16.384-Takt-Fenster höchstens zwei bei wechselndem I ab 31 oder drei bei I = 36. Das schließt bereits angeschnittene Rückwege ein. Die zweite Bedingung begrenzt auch das 8.128-Takt-Fenster.

**Die Häufigkeit mechanischer Rückwege ist eine Voraussetzung.** Aus OCR1A = 3.000 allein folgt sie nicht. Die [vollständigen Modellfahrten](solo_timer_entries.md) benötigen keinen solchen Rückweg. Die größeren Werte j zeigen die Grenzen dieser Abschätzung. Sie belegen keine reale Fristverletzung und erlauben keine Aussage über beliebig lange mechanische Sperren oder einen Reset. `releaseProof=False`.
