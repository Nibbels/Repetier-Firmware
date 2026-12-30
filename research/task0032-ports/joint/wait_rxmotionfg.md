# X44 · Vordergrund beim Wechsel zur aktiven Bewegung

**Bei zwei verdrängten Öffnungen kann die bisherige Rechnung mit
Nullzeiger zu kurz greifen.** Für Arduino #2995 liefert das Modell
bei ausgeglichenem E-Saldo und Vorhalt null mit beliebiger
Heizanforderung 502 eigene Vordergrundtakte bis zur dritten Öffnung.
Mit durchgehendem Nullzeiger genügten 396. Die Differenz von 106
Takten ist eine Änderung der Obergrenze. Sie belegt keine tatsächliche
Verzögerung oder ausgefallene Lesung.

## Grenzen der Rechnung

Der [Prüfer](wait_rxmotionfg.py) übernimmt die Kontrollpfade und
Registerbedingungen aus [wait_rxfront](wait_rxfront.md). Der aktive
Zeiger darf an jeder Fortsetzung null sein oder auf einen gültigen
Eintrag zeigen. Das schließt eine Aktivierung oder Entnahme durch
Timer1 zwischen den Öffnungen ein. Die Rechnung verlangt keinen
bestimmten Z-Korrekturwert. Sie berechnet ausschließlich den
Vordergrund. Zeiten der Interrupts einschließlich einer möglichen
E-Ausgabe kommen gesondert hinzu.

Es gelten der [Referenzhost](wait_activedirect.md) während der G1
nach G28 und M104 S210, der reguläre Dispatcher und gesunde Betrieb
ohne Bedienaktion, Pause, Scan, neue direkte Aufträge, Abbruch,
Verlust einer Heizfreigabe oder neue COMPA-Freigabe im Vordergrund.
Diese Einschränkungen gelten auch für bereits angeschnittene Wege.
Die letzte geprüfte Timer3-Quittierung liegt vor C. Das betrachtete
Fenster muss vor dem nächsten Umlauf bei 127.771.904 enden.
Temperaturverwaltung, Heizfreigabe und Druckschutz bleiben enthalten.

| Voraussetzung | F(1) | F(2) | F(3) | F(4) | F(5) | F(6) | F(7) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Ohne zusätzliche Bedingung an M400 | 449 | 451 | 502 | 503 | 507 | 509 | 511 |
| E-Saldo und Vorhalt null oder belegter Ring bei der M400-Prüfung | 392 | 394 | 502 | 503 | 507 | 509 | 511 |
| Wie zuvor und Bettanforderung null | 377 | 378 | 502 | 503 | 507 | 509 | 511 |

Für die zweite und dritte Zeile wird jede der beiden Alternativen
gesondert durchgerechnet. Bei belegtem Ring überspringt M400 ab
`0x9fea` die Leerung der E-Ausgabe. Das lässt auch einen bestehenden
E-Saldo zu. Für die Bedingung an das Bett gelten die
[geprüften Sollwertschreiber](wait_activedirect.md). Wer nur den
Nullzeiger vor der Aktivierung nutzt, kann bei Bettanforderung null
weiterhin die engere [Kurve ab 368](wait_rxfront.md) verwenden.

Ab RETI gelten bei j verdrängten Öffnungen die F(j+1) der Tabelle
einschließlich Pflichtbefehl. Für einen beliebigen Anschnitt addiert
`bound(j,mode)` sechs Takte. Bei mehr als sechs Verdrängungen ist
eine neue Rechnung erforderlich.

## DMS und Folgesperren

Der verknüpfte Graph enthält die 31 neu bewerteten DMS-Adressen
jeweils in zwei Aufrufkontexten. Der zweite erreicht den gesamten
Messdienst ausschließlich über den Sprung bei `0x1f610` zum Eintritt
`0x9034`. Der Prüfer vergleicht dafür sämtliche Zustände, Nachfolger
und Unteraufrufe des gemeinsamen Graphen.

Die [DMS-Rechnung](../solo_tx_sense.py) reproduziert zuerst für alle
31 Adressen die unverfeinerten sieben Zeitgrenzen. Anschließend nutzt
sie nur die geprüften Argumente, Ereignisfolgen und Widerrufe des
Messdienstes. Alle bisherigen DMS-Einschränkungen für einen Nullzeiger
entfallen vor der erneuten Rückwärtsrechnung. An den fünf Sperren
`0x91e0`, `0x92aa`, `0x9338`, `0x93aa` und `0x9d1e` genügen für
eine Öffnung 286, 297, 323, 377 und 244 Takte. Ab drei Öffnungen
bestimmt die mögliche Verkettung ab `0x9d1e` die Obergrenze.
Eine Zuordnung dieser Stelle zu einem konkreten Timer1-Aufruf
erfordert zusätzlich den gemeinsamen Ablauf.

## Wiederholung

Ab `research/task0032-ports` mit aktiven Assertions und denselben
Eingaben wie [wait_rxfront](wait_rxfront.md).

```sh
python3 -B -m unittest joint.wait_rxmotionfg_test
python3 -B joint/wait_rxmotionfg.py "$W/source" "$W/2995.zip" "$W/observe4" | sha256sum
```

SHA-256 der Ergebniszeile einschließlich LF
`1c5447b760c9c38c5bba6204f94a13899da65cca79b8f8705ff4f94e7e3d40b7`.
Keine Hardwarefreigabe.
