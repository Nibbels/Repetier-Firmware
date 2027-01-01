# Reines E · Nennzeit, offener Saldo und wiederholte Ablehnung

**Bei G1 E10 F1500 reicht schon die physische E-Uhr nicht für die
Summe der geplanten Perioden.** Zugleich begrenzt der reale Ablauf
von Timer1 die Zahl offener Schritte. Ohne ECMP, bei anfangs passender
Richtung und Restwort null bleibt höchstens einer offen. Diese
Einzelzeile erreicht die Kapazitätsgrenze auch mit regulärem ECMP
nicht. Eine dort vorbereitete Ablehnung kann den Dienst nicht auf
Dauer blockieren.

RF2000-X44 `c48c392c0f0d8cd2fa074e57079126c48d5ed70c`, Arduino
#3000 und Native #1436, 16 MHz, Advance aktiv, 280 E-Schritte/mm,
I = 36, Fluss 100 %. Vorbereiteter betriebsbereiter Planer, E ohne
Rundungsrest ab null, ein aus Ruhe beginnender dekodierter G1 mit
positivem oder negativem Ziel. Der verknüpfte Planer liefert Vorhalt
null, a = 1.680.000, Eintritts- und Austrittsrate null. Es gelten
die [Betriebsbedingungen](density.md) einschließlich vollständiger
Zeitführung für Timer1, ungestörter Uhren und durchgehenden Besitzes.
Die ganze Zeile bleibt für sich, ohne Pause, Fehler oder Rücksetzung.

## Zwei verschiedene Untergrenzen

Zeitnull ist der Termin der Aktivierung. Takte bis zum letzten
STEP bzw. zum letzten Dekrement des Restwegs. Die Nennzeit summiert die
geplanten Perioden vor zusätzlicher Arbeit und Verzögerung.

| Absoluter Weg | N | vMax | Nennzeit | N Pulse mindestens | N Buchungen bis zum letzten Dekrement mindestens | Bei Nennende noch fehlende Pulse mindestens |
|---|---:|---:|---:|---:|---:|---:|
| 10 mm | 2.800 | 6.947 | 6.517.382 | 7.165.377 | 7.502.630 | 254 |
| 100 mm | 28.000 | 6.944 | 64.606.152 | 71.677.377 | 74.461.800 | 2.763 |

**Die letzte Spalte zählt gegen den gesamten Auftrag.** Sie umfasst
auch noch gar nicht gebuchte Schritte. Sie ist keine Untergrenze
für den aktuell offenen E-Saldo. Die Untersuchung bestimmt keine
mechanische Fördermenge.

* An Grenze j ergibt die Energie bei fester Vorgabe die Rate
  r(j) = min(vMax, ⌊√(2 a min(j,N−j))⌋). Die Periode ist
  ⌈32.000.000 / (r(j−1) + r(j))⌉, hier mindestens 2.304 Takte.
* In beiden Richtungen erreicht COMPA bei intaktem Dienst die
  steigende E-Flanke bei Takt 117 und die Zählerprobe bei 186
  auf der Uhr von `solo_handoff.Cpu.vector` mit sieben Takten
  Eintritt. Im [Zweiuhrmodell](density_mix.py) mit fünf Takten
  ab Auswahl sind es 115 und 184. Die Differenz von 69 Takten
  und die folgende Tickgrenze bleiben gleich. Die gesunden
  Pulswege unterscheiden sich nur bei der
  Vorzeichenbehandlung, mit gleichen Kosten. Das Ziel ist Probe
  plus 37 Timer0-Ticks. Das [Flag im Folgetick](../../solo_auto_cooldown.md)
  erlaubt die nächste Auswahl frühestens bei Tick 38. Bis zur
  nächsten Pulsprobe vergehen mindestens zwei weitere ganze Ticks.
  Eine Zwischenabschaltung kann erst beim nächsten Vergleich
  erfolgen und verkürzt diesen Abstand nicht. Zwei aufeinanderfolgende
  Pulsproben liegen daher mindestens 40 Zählerstände
  auseinander. Die konstante Lage der Flanke vor der Probe erlaubt
  für N Pulse die Untergrenze **2.560 (N−1) − 63**. Die unbekannte
  Teilphase kostet einmal 63 CPU-Takte.
* Bei reinem E liest Timer1 den Anker erst bei `0x2d972`, 32 eigene
  Takte ab Beginn des Dekrements bei `0x2d94a`. Vorausgesetzt wird
  vom Anker bis zum nächsten nominalen Timer1-Ereignis die ganze
  neue Periode einschließlich eventueller Zwischentermine, mit
  höchstens vier Takten Unsicherheit. Ab diesem Ereignis zählen
  [mindestens 118 bis zur ersten Öffnung](density_linked.py)
  und weitere 206 bzw. 208 ab `0x2d1f8` bis zum Store bei
  `0x2d450`. Bei aktiver E-Achse, gesunden Zulassungen, ohne XYZ
  und mit Advance ist dieser Weg bis zum Store je Vorzeichen
  fest. Die ECMP-Abfrage folgt erst danach. Zwischen zwei
  Dekrementen liegen mindestens die Periode und **352** weitere
  Takte. Für das erste Dekrement zählt nur die erste Periode.

## Wie viel kann gebucht und noch offen sein?

Von `0x2d94a` bis zur nächsten Pflichtöffnung bei `0xe7a4` bleiben
mindestens 32 + 2.304 − 4 + 118 = **2.450** Takte. Nach einem Puls
braucht das nächste Flag höchstens 38 × 64 + 4 = 2.436 Takte.
Ein Neustart ohne gespeicherten Rest ist früher fällig. Bei
gesetztem OCIE0A und anstehendem OCF0A gewinnt COMPA an dieser
[Öffnung](drain_gate.md). Bei passender Richtung nach einem Puls
oder frischem Start ohne Rest folgt somit mindestens ein Puls
je Buchungsabstand. Die aufgelaufenen
Zusatzschritte bleiben in der Bilanz.

Bei unbekannter oder entgegengesetzter Richtung darf die erste
Grundbuchung gehalten werden. Spätestens mit der zweiten ist ohne
vorherigen Puls die Uhr aktiv. Die drei folgenden Perioden übersteigen
jeweils 42 × 64 + 4. Selbst mit übernommenem altem Ziel genügen
sie für Wartedienst, DIR und ersten Puls vor Buchung fünf. Danach
passt die Richtung und der gespeicherte Rest bleibt null.
Bei anfänglich passender Richtung, abgeschalteter Uhr und Rest
null genügt schon das erste Intervall zwischen zwei Buchungen.

Ab ausgeglichenem Beginn folgt mit ρ = 419.431 / 2²³ die Schranke
**|q| = |p| ≤ 4 + ⌈Nρ⌉**, somit 145 bzw. 1.405. Bei passendem
frischen Start ersetzt eins die vier. Ohne ECMP entfällt der
Aufrundungsterm. Weil beide Grenzen vor jeder Buchung die
Zweischrittreserve wahren, schließt die Induktion eine Zurückweisung
wegen E-Kapazität hier aus. Die Rechnung ist keine Schranke für
beliebige gleichgerichtete Wiederholungen mit ECMP.

## Falls bereits eine hohe Schuld besteht

Ein eigener Grenztest setzt nach der Planung und 16 Buchungen
eine alte Schuld **künstlich** ein. Bei reinem E mit h = 0 verweigert
die Firmware die nächste Buchung nur an folgenden Werten.

| Angeforderte Richtung | q beim Aufschub | Bis zur nächsten Zulassung nötige Pulse |
|---|---|---|
| Vorwärts | 16.383 oder 16.384 | 1 bzw. 2 |
| Rückwärts | −32.766 oder −32.767 | 1 bzw. 2 |

Am positiven Rand sind schon mindestens 58,51 mm gebucht und
offen, am negativen mindestens 117,02 mm. Eine erneute Zulassung
entleert diesen Rückstand nicht. Ohne weitere Aufträge wären
für 16.383 bzw. 32.766 Pulse allein ab der ersten Flanke mindestens
41.937.857 bzw. 83.878.337 Takte nötig.

Während der Ablehnung bleiben Restweg, E-Fehler, Rate, ECMP-Rest
und Saldo unverändert. Timer1 fordert 512 Takte an. Für die folgende
Anzahlrechnung braucht man keine Mindestdauer von 512. Ab CLI
`0x2d216` bis einschließlich RET `0x2d2a6` kostet der gesperrte
[Kapazitätsweg](../../joint/step_capacity.md) hier 112 bzw. 114
Takte. Hinzu kommen fünf für RETI und im nächsten Timer1 mindestens
118 bis zur Pflichtöffnung. Nach jeder Zwischenöffnung kosten
allein die zwölf PUSH, MOVW, SEI und NOP vor CLI weitere 27.

Nach k Ablehnungen liegen bis zur nächsten Öffnung mindestens
235 k + 27 (k−1) Takte. Für k = 11 sind es 2.855, mehr als
42 × 64 + 4. Eine aktive, gültige E-Uhr bedient also spätestens
dort den nächsten Vergleich oder hat ihn bereits bedient.
Selbst mit Wartedienst, DIR und zwei Pulsen sind **höchstens 44
Ablehnungen in Folge** möglich, bei passender DIR und gespeichertem
Rest null höchstens 22. Nach einer vorangegangenen Pulsbedienung
genügen je Vergleich zehn Ablehnungen, insgesamt 20. Das setzt
regelmäßige Auswahlmöglichkeiten wie oben, keine fremden Aufträge
bis zur erneuten Zulassung und weiter eintretende Timer1-Aufrufe
voraus. Eine Zeitgrenze für deren Wiederkehr ist damit nicht bewiesen.

## Nachprüfung

[capacity.py](capacity.py) als Modul `parallel.b.capacity` mit
denselben drei Eingaben wie [density_linked.py](density_linked.py).
Dessen separate Graphprüfung für die 118 Takte wird vorausgesetzt.
Die Probe prüft je Vorzeichen die tatsächliche Planung, Aktivierung,
ersten 16 Buchungen, Pulswege und vorbereitete Gegenrichtung mit
altem Wartewert. An beiden Aufnahmerändern vergleicht sie die
Timer1-Vektoren bei Ablehnung und nach ein bzw. zwei COMPA-Pulsen.
Die Dienste werden von Hand eingesetzt. Zwischen den Aufrufen
läuft keine simulierte Peripheriezeit. Die Untergrenzen beruhen
auf den genannten Taktbedingungen. Die reale IRQ-Folge, der Transport
und eine tatsächliche Fahrt bis zur Kapazitätsgrenze bleiben offen.
