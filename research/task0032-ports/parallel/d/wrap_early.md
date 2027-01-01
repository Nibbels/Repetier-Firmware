# Timer0 bei frühen Timer1-Rückwegen auf 1f6acee1

**RF2000-X44, Arduino #3002 und Native #1438.** Für Timer0 lassen sich
die regulären Obergrenzen auf die mechanischen und terminalen
Timer1-Rückwege erweitern. Einheiten sind CPU-Takte bei 16 MHz.
Die zweite Zeile erlaubt ein kurzes positives Schlussstück, wenn es
aus einer längeren, korrekt aufgeteilten Wartezeit stammt.

| Voraussetzung | B bis OCR0B ohne laufenden B | B bis OCR0B mit laufendem B | Überlauf bis Quittung |
|---|---:|---:|---:|
| Alle autonomen Abstände 18 bis 254 | 3.955 | 3.576 | 15.334 |
| Wirksame Schrittintervalle ab 30, legale Teilung | 3.946 | 3.817 | 14.779 |
| Strikte Frist | 4.032 | 4.032 | 16.384 |

Bei 18 bis 254 bleiben mindestens 77 Takte bis zur nächsten
B-Gleichheit und 1.050 bis zum nächsten Überlauf. Bei der zweiten
Zeile bleiben mindestens 86 und 1.605. Für kurze Schlussstücke vor
Schrittintervallen unter 30 folgt daraus keine Aussage.

## Bedingungen und Bildbindung

Für die erste Zeile gelten die [Bedingungen zu Timer3 und COMPB](wrap18.md).
Für die zweite gilt die [Rechnung mit 1.402 und 690 Takten](wrap_current.md)
ohne die zusätzliche Verfeinerung von B. Beide setzen die gültige
Vorgeschichte, die sieben Vektoren, das reguläre Timer0-Raster,
fortlaufende Uhren, gültige Daten- und Stackzugriffe sowie die
Eigentümer aus [solo_timer_fences.md](../../solo_timer_fences.md)
voraus. Timer1 läuft im CTC-Modus ohne Vorteiler. Die Betrachtung
endet vor einem absichtlichen Abschalten der Uhren oder Reset.
Der fehlgeschlagene Linked-Schritt von #3002 bleibt offen. Es handelt
sich um bedingte Zeitschranken. Eine bestimmte Druckvorgeschichte,
ein physischer Rückzug, UART-Verlustfreiheit und P0-Freigabe
bleiben offen. `releaseProof=False`.

[wrap_early.py](wrap_early.py) erweitert den vollständigen
[Bildvergleich und Graphlauf](wrap18.py) um folgende Prüfungen.

- Alle 280 Timer1-Zustände vor der ersten Öffnung werden ohne einen
  Durchgang durch die Öffnung verfolgt. Kein solcher Pfad öffnet
  Interrupts oder erreicht die E-Freigabe. Jeder frühe RETI liegt
  entweder hinter dem Löschen von OCIE1A bei `0xe618` oder hinter dem
  Schreiben von TOP = 3.000 bei `0xe65e`. Ein solcher Aufruf kostet
  höchstens 296 + 10 = 306 Takte.
- Die direkten Timer1-Schreibstellen und die Folgen für CTC, TOP und
  die Sperren werden an den aktuellen Adressen kontrolliert.
  Der Wechsel zu Fehlerwert 7 oder 8 bei `0x116a0` bzw. `0x33018`
  und die Rückzugsfreigabe bei `0x3280c` liegen außerhalb aller sieben
  Vektorgraphen. Vom Wechsel bis zum Abschalten von OCIE0A bei
  `0x1ec6e` bleibt I gelöscht. Der erneute Start bei `0x2ee0c`
  liegt hinter der Prüfung des Fehlerbytes bei `0x2ed78`. Bei
  durchgehend wartendem, freigegebenem A bleibt damit höchstens eine
  terminale frühe Rückkehr. Der grobe Preis einschließlich eines
  weiteren Vordergrundabschnitts, A-Dienst und Freigabe ist
  4.369 + 1.006 + 262 + 9 = 5.646 < 16.320.
- Für 107.545 Vordergrundzustände einschließlich 60 vollständig
  gesperrter Aufrufkontexte entstehen zwei zusätzliche Kurven.
  F zählt den Vordergrund einschließlich EEPROM ohne Kosten für
  eine A-Freigabe. Für S kostet jeder Wechsel zusätzlich 1.048.576,
  jede A- oder Rückzugsfreigabe 65.536. Bis 23 offenen Befehlen
  beträgt das Maximum 1.048.576 + 1.041. Ein Weg mit Wechsel hat
  damit höchstens einen Wechsel und keine der beiden Freigaben.
  S ist die Kurve nach Abzug des Wechselpreises.

## Anzahl der Rückwege

Ab dem ersten mechanischen Aufruf kann kein A mehr starten. Ein
regulärer Timer1 müsste dann drei B an der ersten Öffnung einschieben.
Zwei B einschließlich der beiden Fortsetzungen brauchen höchstens
1.402 + 690 + 2 < 4.096 Takte. Für einen dritten reicht das Raster
selbst bei einem schon wartenden B nicht. Der letzte terminale Weg
schaltet Timer1 ab. Für wiederholte mechanische Aufrufe gilt damit
der [Abstand bei unverändertem TOP](../../solo_timer_fences.md).
Ab der ersten Auswahl kosten n Auswahlen mindestens
`(n − 2) × 3000` Takte. Der zweite Aufruf darf sofort folgen.

Bei b verbleibenden B vergleicht der Prüfer diese Mindestzeit mit
`(n − 1) × 306 + F(n + b) + 6 + B(b)` bis vor die n-te Auswahl.
B(0) ist null, sonst genügen 1.402 + (b − 1) × 690.
Bei b = 0 liegt die Grenze j bei zwei, bei b von 1 bis 4 bei drei.
Eine mögliche letzte terminale Auswahl zählt mit. Für eine beim
Schnitt bereits bestehende mechanische Sperre kommen das Endstück
bei 1 + b offenen Befehlen, F(1 + b + 1 + j + 1), j × 306 und
höchstens 404 für einen letzten Eintritt zu den gemeinsamen Kosten.

## Erste Sperre im Fenster bei 18 bis 254

Die [reguläre Aufteilung](wrap18.md) rechnet mit a autonomen A,
b verdrängenden B und m vollständigen neuen Timer1-Durchgängen.
Vor dem ersten Wechsel reichen `a + 6 + b − m` offene
Vordergrundbefehle einschließlich beider vorsorglicher A-Freigaben.
Ein erster 24. offener Befehl verlangt daher einen früheren Wechsel.
Dann schließen schon die ersten 23 Befehle beide Freigaben aus.
Damit reichen `kS = a + 3 + b − m + j` Befehle, wieder höchstens 23.
Jeder abgeschlossene Durchgang hat bereits mindestens zwei B
verbraucht. In die Grenze j gehen daher nur b − 2m B ein.

| Fenster | Ohne mechanischen Rückweg | Schon gesperrt | Erster Wechsel |
|---|---:|---:|---:|
| B ohne laufenden B | 3.952 | 3.628 | 3.955 |
| B mit laufendem B | 3.271 | 1.665 | 3.576 |
| Überlauf | 15.334 | 8.333 | 15.127 |

Beim ersten Wechsel wird der reguläre Vordergrund mitsamt letztem
Eintritt durch S(kS) + j × 306 ersetzt. Für den Überlauf ergeben
sich mit m = 0, 1, 2 die Werte 11.137, 13.562, 15.127. Bei m = 2
bleibt kein B übrig, somit j = 2 und kS = 20. Der reguläre Fall
dominiert hier. Für die zweite Intervallklasse prüft das Skript
die [getrennte Rechnung mit einem möglichen kurzen Abstand](../../solo_timer_chunks.md)
erneut auf den sechs aktuellen Kurven. Dort darf ein Durchgang mit
nur einem B auskommen.

## Wiederholung

Ab `research/task0032-ports`, Python ab 3.11 mit aktiven Assertions,
NetworkX 3.4.2 und SOURCE auf `1f6acee1620b7bbcfa29eea233b76f39011e60a2`.

```sh
python3 -B -m parallel.d.wrap_early "$SOURCE" 3002.zip 1438.zip
python3 -B -m unittest parallel.d.wrap_early_test parallel.d.wrap18_test
```

Der SHA-256-Abdruck der JSON-Darstellung von F, S, regulärem
Vordergrund, Fragment, Präfix und Endstück in dieser Reihenfolge ist
`8f898864a3e1eb39c01bc742f04fa8013547da682b88ad12a902222c75aab7dd`.
