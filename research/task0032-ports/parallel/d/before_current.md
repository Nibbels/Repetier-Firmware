# Letzter E-Puls vor dem Nachschub auf 1f6acee1

**Ein erstes Startbit ab −771 CPU-Takten verträgt sich mit einem
Ausschluss des letzten alten E-Pulses an der TX-Stelle `0xec26`,
wenn die ursprüngliche Auswahl dieses Pulses bis +401 erfolgt.**
Beide Zeiten beziehen sich auf das Ende der Entnahme-STS bei
`0x28480` im unveränderten Verlauf. +401 ist eine Bedingung.
Eine aktuelle Fahrt mit dieser Auswahl ist hier nicht belegt.

## Neu berechnete Eigenzeiten

Der [Prüfer](before_current.py) beginnt beim stehenden Ende des
letzten normalen G1. Der Aufruf von `updateAdvanceSteps` hat die
Rücksprungadressen `0xe8d0` und `0x2d0a6`. Der Pfad setzt die
drei freien Advance-Prüfungen voraus, `finishMove` mit gesetztem
Queue-Argument, Restbelegung null, beide Scans aus und die kurze
Timer1-Rückgabe 1.000. Timer1 sperrt sich selbst. Alle übrigen
beteiligten Vektoren laufen bis RETI ohne Verschachtelung.

| Von | Bis | Eigene Takte mindestens |
|---|---|---:|
| Vorhalt-CLI `0x31262` | Erste Auswahl `0x312b6` | 71 |
| Erste Auswahl | Entnahme-CLI `0x28454` | 36 |
| Entnahme-CLI | Belegung null | 25 |
| Belegung null | RETI einschließlich | 235 |
| Frischer Timer1 ab Sprungziel | `0xec26` | 207 |

Auf dem Rückweg sind zwischen der ersten Auswahl und der Entnahme
17 Stellen offen. Der alte Aufruf erreicht `0xec26` danach nie.
Für den neuen Aufruf gelten im vollständigen Graphen die kürzesten
Kosten aller Verzweigungen. Vektoreintritt und Sprung zählen hier
vorsichtshalber mit null. Für RX beträgt der Eintritt samt Sprung
im wachen Modell acht. Alle vier Pfade lesen UDR0 nach 33 und
enden nach 66, 66, 79 oder 82 Takten. Die einzigen direkten
LDS-Zugriffe auf UCSR0A und UDR0 stehen im RX-Dienst. Vorausgesetzt
sind korrekte Zeiger ohne fremde Zugriffe. Damit wirkt das geänderte
Empfangsflag erstmals bei einer anderen RX-Auswahl.

## Bedingte Übertragung

Die letzte Vorhalt-CLI beginnt spätestens bei −132. Das erste
geänderte Byte endet ab −131 bei 640 Takten pro Zeichen. Es
kann den bis zur ersten Auswahl geschützten E-Auftrag nicht
mehr ändern. Mit Start ab −664 bleibt auch die Entnahmezeit
unverändert, weil die Entnahme-CLI spätestens bei −25 beginnt.

Wenn sich die Entnahmezeit verschiebt, hat der neue Empfang eine
der offenen Stellen im alten Timer1 belegt. Selbst wenn alle sonst
eingeschobenen Dienste entfallen, kommt der erste kritische TX
frühestens bei −131 + 66 + 25 + 235 + 207 = **+402**. Bei gleicher
Entnahmezeit genügen 235 + 207 = **+442** als Untergrenze.
Ein bis +401 fest fälliger, weiter freigegebener COMPA hat Vorrang
vor TX. Bis zum kritischen TX muss der letzte Puls also erledigt sein.
Auch ohne gemessenen Auswahlzeitpunkt reicht ein festes A-Flag
binnen **502** Takten ab `0x312b6`, denn ab dort sind es mindestens
36 + 25 + 235 + 207 = 503 Takte bis TX.

Die nächste Tabelle verlangt die tatsächliche ursprüngliche
A-Auswahl spätestens bei +401. Um sie zu verschieben, muss RX1
vorher gewinnen. Gleichstand gewinnt A. Um die Entnahme zu
verschieben, muss RX1 spätestens an der Entnahme-CLI gewinnen.
Byte zwei endet frühestens bei +509.

| Änderung | RX1 gewählt bis | Lesealter höchstens | RX-RETI bis | Lücke mindestens |
|---|---:|---:|---:|---:|
| Pulszeit | +400 | 564 | +482 | 27 |
| Entnahmezeit | −25 | 139 | +57 | 452 |

Die Aussage endet an der ersten Lücke. Bei unveränderten Zeiten
folgt aus der Tabelle keine allgemeine UART-Frist. Auch ein leerer
A-Dienst, ein späterer neuer Auftrag und andere Ursachen eines
Überlaufs brauchen ihre eigene Rechnung.

## Benötigte gemeinsame Eingaben

* A belegt am selben Programmbild und im selben Verlauf den
  genannten Schnitt, das Ende der Entnahme und die ursprüngliche
  A-Auswahl oder den Flagabstand. Gültige Register, Speicher,
  Stack, laufende Uhren, Freigaben und Prioritäten vorausgesetzt.
* B belegt an `0x312b6` genau einen ausführbaren Puls mit passender
  Richtung, Vorhalt und Restzeit null, festem Vergleich und aktivem
  COMPA. Keine Umprogrammierung, fremde Buchung, Störung oder
  Entleerung bis zur Bedienung. Die Folgerung für das alte
  E-Konto endet bei einer erneuten E-Anforderung.
* C belegt den unveränderten Vorlauf bis zur ersten Abweichung,
  ältere Rahmen und deren Lesungen, freien Empfänger, erlaubten
  Start und mindestens 640 Takte Abstand. Der erste neue Rahmen
  wirkt erst bei Abschluss. Ein verschobener Empfang darf das
  Druckprofil nur unter den genannten Betriebsbedingungen ändern.

## Nachprüfung

Ab `research/task0032-ports` erhält das Modul
`parallel.d.before_current` mit aktiven Assertions und NetworkX
3.4.2 den Quellordner `1f6acee1620b7bbcfa29eea233b76f39011e60a2`
und die [gebundenen Archive](current.py) Arduino #3002 und Native
#1438. Die [Tests](before_current_test.py) prüfen die strikten
Schnitte, die Dienstkosten und alle möglichen früheren RX-Auswahlen.

Der Lauf vergleicht 7.486 Timer1- und 48 RX-Befehlsadressen
einschließlich der Vektorsprünge auf beiden ELF-Dateien. Der
Arduino-Graph hat 38.223 bzw. 47 Zustände. Alle drei Gegenprüfungen
bestanden. SHA-256 der sortierten JSON-Zeile mit LF
`66a33797b9c0d991dfce827583e5f8690330d8d087abf6983881b7c075bdd00c`.
Diagnostischer Stand. Der
[Arduino-Lauf](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53157096159)
scheiterte nach den Builds in einer späteren
Prüfung. Keine Übernahme früherer V1-Zeitstempel und keine Freigabe.
