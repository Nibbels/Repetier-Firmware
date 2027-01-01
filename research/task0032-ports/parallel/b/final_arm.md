# Letzte Freigabe am stehenden V1-Ende

**Für D** sind nach einem frischen Einschalten mit Restwort null
an der ersten Auswahlstelle noch höchstens 159 CPU-Takte bis zum
A-Flag möglich. Bei p = −1 und DIR rückwärts führt der Dienst
direkt zum Puls. Bei p = −2 und DIR vorwärts wählt er nur DIR.
Der zweite Fall braucht danach noch zwei Pulsdienste.

Bezug ist [Ds Schnittstelle vor dem Leerstand](https://github.com/Nibbels/Repetier-Firmware/blob/4e62e00f33ebac00e1fc662654fbbc160a13ee5a/research/task0032-ports/parallel/d/before.md#übertragung-und-grenzen).
Für einen Puls sind die dort benötigten 502 Takte bis zum Flag
eingehalten. Ds übrige Zeitanteile und Auswahlstellen müssen zum
jeweils verwendeten Programm passen. Das Argument mit genau einem
Puls trägt die zweite Zeile der folgenden Tabelle nicht.

## Wann ist die Freigabe frisch?

Es gelten die [Bedingungen der Schlussrampe](restart_tail.md) für
die drei Vorgängergeometrien, die [Dienstzeiten](revised_credit.md)
und I = 36 bis 40. Früherer positiver E-Puls ohne späteres
Rücksetzen der Uhr, kein drain und keine zusätzlichen Buchungen.
Der frühere Puls folgt hier aus negativer Bilanz q bei anfänglich
ausgeglichener positiver Folge. Die bloße Übergabeschranke für q
ohne Vorgeschichte sagt über das Restwort weniger aus.

Ab vollständig veröffentlichter Vorhaltänderung bei d = 1
(einschließlich etwaiger Aktivierung) bis zur letzten Achsflanke
werden mindestens 26.508 Takte vorausgesetzt. Bei mindestens
47.338 Takten Flankenabstand genügt also die Veröffentlichung
binnen 20.830. An diesem Schnitt ist h = 1, q aus −3, −2 und −1.
Die Richtung bei −1 ist bereits rückwärts.

* Bei DIR rückwärts bleiben höchstens zwei Pulse und die leere
  Folgeauswahl. Bis zum ersten reichen F − B = 12.663 bei bekannter
  Richtung, dann je B ≤ 6.922. Das ergibt **26.507 Takte**. Bei
  p = 0 oder einem gehaltenen Gegenauftrag mit DIR vorwärts
  genügt schon das Abschalten einer eventuell noch aktiven Uhr.
* Bei q = −3 und DIR vorwärts muss dieser Zustand schon seit der
  Aktualisierung bei d = 4 bestehen. Seither ist h ≤ 2. Ein
  Vorwärtspuls könnte q nur bis −2 senken. Ein Rückpuls ergäbe
  DIR rückwärts, die bei q ≤ −3 nicht mehr vorwärts gewählt werden
  kann. Bei d = 4 bis 2 ist der ganzzahlige Vorhalt eins. Für
  q = −3 bleibt h in diesem Abschnitt je nach Hysterese bei zwei
  oder eins. Bei eins wäre der Rückauftrag durchgehend ausführbar.
  Die noch verfügbaren 34.653 Takte ab der Achsflanke d = 3
  erzwingen dann die andere DIR. Bei zwei ist der Rückschritt
  gehalten. Eine alte Uhr schaltet bis d = 1 ab. Das Restwort
  ist seit dem früheren Puls null.
* Im verbleibenden Fall startet d = 1 somit frisch. Mit höchstens
  193 bis zum ersten Flag, R = 4.234 und einem Folgeabstand für
  die Richtung genügen einschließlich eines Randtaktes 11.350 bis
  zum ersten Puls. Zweiter Puls und leerer Dienst ergeben insgesamt
  25.194. Damit ist vor d = 0 in beiden Fällen die Uhr aus.

| Unmittelbar vor d = 0 | Erste Auswahl nach h = 0 | Erste COMPA | Danach |
|---|---|---|---|
| p = 0, DIR − | p = −1, DIR − | 231 Takte, Puls − | p = 0, leerer Vergleich ausstehend |
| p = −1, DIR + | p = −2, DIR + | 183 Takte, DIR − | p = −2, zwei Pulse ausstehend |

## Auswahlstelle und Timer

[Prüfer](final_arm.py), RF2000-X44, Diagnose auf den
[beiden gebundenen Bildern](revised.py) von `28e18589`. Die
fehlgeschlagenen Workflows #3001 und #1437 erlauben keine Abnahme.
Der Prüfer plant N57 von X33,17 nach X33,69 mit E36/64 auf E37/64
und Rest −0,5. Er erreicht beide Eingänge nach 79 von 80 Schritten
mit der jeweils beschriebenen seriellen Vorbedienung. Für die
letzte Ausführung setzt er TCNT0 auf 255, das alte Flag und alle
256 Abstände Δ von OCR0A zu TCNT0 modulo 256. Die Untersuchung
beginnt an der Zählerprobe im gesperrten Aufruf. Sie schließt
den Überlauf der Zählervariablen ein. Das Peripheriemodell
verlangt die [Vergleichssemantik](../../joint/wait_span.md) und
intakte Uhren.

Auf `sei` bei `0x312b2` folgt zunächst `pop r15`. Erst am Beginn
von `pop r14` bei `0x312b6` darf ausgewählt werden. Im älteren
Bild liegt diese Stelle bei `0x3131c`. Mit fünf Eintrittstakten
im [Zweiuhrmodell](density_mix.py) gelten die Zeiten der Tabelle.
Die isolierte Hilfsroutine rechnet sieben und zieht für den
Vergleich hier zwei wieder ab.

| Δ | Ziel ab Probe | Bis Auswahlstelle | Höchstens bis zum Flag ab Auswahlstelle |
|---|---:|---:|---:|
| 0 | 0 Ticks | 16 | 49 |
| 1 | 1 Tick | 16 | 113 |
| 2 bis 255 | 2 Ticks | 34 | 159 |

Das alte Flag wird vor der Probe gelöscht. Beim Ersetzen folgt
eine zweite Löschung binnen eines Ticks. Ab Probenbeginn zählen
höchstens 1 + 64 × (min(Δ,2) + 1) bis zum neuen Flag. Ein bereits
gesetztes Flag kann die Auswahl vorziehen. Die Tabelle gibt
keine obere Grenze für die Zeit bis zur tatsächlichen Auswahl an.

Ab `research/task0032-ports` mit aktiven Assertions das Modul
`parallel.b.final_arm` mit der Quellwurzel und den beiden ZIPs
wie in [revised_check](revised_check.md) starten.
