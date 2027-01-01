# Erste Buchung, Vorhalt und erste COMPA nach dem V1-Halt

**Für D gilt bei unveränderter Geometrie und ohne ersten ECMP-Übertrag
eine strengere Trennung als „bis zur Aktivierung“.** Nach dem
[abgearbeiteten letzten Rückpuls](../../joint/solo_restart_idle.md)
sind p = h = 0, DIR rückwärts, die Restzeit im RAM null. Die erste
Grundbuchung ergibt p = 1 und h = 0. Erst der Vorhalt nach der zweiten
XY-Flanke erlaubt die Richtungswahl. Noch diese COMPA erzeugt keine
Flanke. Bei neuem ECMP-Übertrag kann dagegen bereits die Grundbuchung
im ersten produktiven Aufruf die Richtung freigeben.

## Drei unterschiedliche Fortsetzungen

Die N-Nummern folgen [pause und aligned](../../joint/solo_focus.md)
sowie [ack und gap](../../joint/solo_window.md). In gap zählt das erneut
angenommene N48. Die zunächst verworfene Folge startet keinen G1.
In ack liegen zwei Statusabfragen vor N56. Vor N59 liegt N58 M105.

| Fälle | G1 | Strecke in Schritten | E ohne ECMP | Eingangsrest E | Q16-Faktor g | Kleinste Rate für h = 1 | vMax bei 0 / 4 Plätzen |
|---|---|---:|---:|---:|---:|---:|---:|
| pause, aligned | N59 | X +79 | 4 | −1/8 | 72 | 911 | 2.176 / 6.875 |
| ack | N56 | Y −63 | 5 | +3/8 | 91 | 721 | 1.639 / 5.695 |
| gap | N48 | Y +62 | 4 | −4/8 | 92 | 713 | 1.607 / 5.619 |

Jeweils 1/64 mm logischer E-Zuwachs, Fluss 100 %, 280 Schritte/mm,
Advance 20 ms, XY 152,38 Schritte/mm, F5880. Die ersten
beiden erreichten Raten ab Ruhe sind bei a = 228.570 und Zielrate
mindestens 956 die abgerundeten Wurzeln aus 2a und 4a, also 676
und 956. Damit ist der erste Vorhalt null, der zweite eins.
Die Abrundung der Zielrate auf 956 ist zulässig. Keine niedrigere
Bremsgrenze, kein Abbruch, keine Sperre, kein Überfahren eines
Endpunkts oder Besitzerwechsel. Die Startwerte in der Tabelle sind
Ergebnisse der jeweils ersten Planung ohne geschätzte Drosselung.
Die Ratenbedingung kann unabhängig davon geprüft werden.

## Ab wann sich der E-Zustand ändern kann

Zeitnull ist der **Vergleich zur Aktivierung des echten G1 aus Ruhe**.
Die Angaben in CPU-Takten sind Untergrenzen aus den zurückgegebenen
Perioden, bei intaktem Zeitanker, regulärem CTC-Neustart und vollständiger
Restzeitführung einschließlich der Zwischenvergleiche. Keine Gutschrift
für den letzten inklusiven Timer-Takt, Ankerabstand oder Instruktionen.

* **0 bis vor 47.338**. Die Aktivierung veröffentlicht Rate null, ohne
  Grundbuchung und ohne Vorhalt. Ein vorheriger Termin für Z kann nur
  einen Zwischenvergleich auslösen. Eine offene Korrektur oberhalb
  der Warteschwelle kann die Aktivierung weiter verzögern. Das bloße
  Ankommen oder Planen eines G1 erzeugt keine neue E-Buchung.
* **Ab 47.338**. Im ersten produktiven Aufruf wird die Grundmenge vor
  der XY-Flanke gebucht. E startet mit Bresenham-Fehler null. Im selben
  gesperrten Abschnitt kommt bei Rest + ECMP-Verhältnis ≥ 2²³ eine
  zweite Buchung hinzu. Ohne Übertrag und ohne Entleerung bleibt
  COMPA aus. Ein noch aktiver alter Nachlauf kann bei p = 1 und
  DIR rückwärts nur abschalten. Mit Übertrag ist bereits p = 2.
* **Ab 66.946**. Die zweite Periode beträgt 19.608. Ohne ersten
  Übertrag entsteht jetzt p = 2, h = 1, DIR rückwärts, Restwort 0,
  TIMSK0 = 7 nach der zweiten XY-Flanke bei der Öffnung zu
  `0x3131a`. Die zweite Grundbuchung kann frühestens im Slot
  1 + floor(N/e) kommen, also in 20, 13 bzw. 16. Bei reduzierter
  Rate unter der jeweiligen Schwelle kann sie der nächste Auslöser
  sein. Die Bedingung für den ersten neuen Auftrag bleibt das frühere
  Ereignis aus geänderter Druckvorgabe und Grundbuchung.
* Ist der alte Timer aus und das Restwort null, bleibt bei OCR0A
  minus TCNT0 modulo 256 gleich 0 oder 1 das alte Ziel bestehen,
  sonst folgt das Ziel TCNT0 + 2. Erste COMPA mit p = 2 wählt
  DIR vorwärts und programmiert TCNT0 + 41. Erst die nächste
  COMPA kann bei fortbestehendem Bedarf pulsen. Das sind
  Registerabstände in Timer0-Ticks. Die genaue Phase und die
  IRQ-Auswahl liegen bei D. Bei Änderungen des Saldos vor der
  Auswahl muss die Freigabe am Dienst selbst geprüft werden.

Falls die optimierte Publikation eine leere Queue und abgelaufene
Entspannung sieht, gehen vier Warmup-Plätze mit je 100.000 Takten
voraus. Zeitnull verschiebt sich dann um mindestens 400.000 Takte
ab dem ersten erfolgreichen Warmup-Vergleich. Das gilt auch bei
zwischenzeitlichen Korrekturterminen mit vollständiger Restzeitführung.
Bei noch laufender Entspannung gibt es diesen Zuschlag nicht.
Zwischen Planung und Leerstand kann die Belegung weiter sinken.

## Nachprüfung und Gegenfall

[restart.py](restart.py) verwendet [planned.py](planned.py) und
[images.py](images.py). Als Modul `parallel.b.restart` ab
`research/task0032-ports`, Python 3.12 mit Assertions. Argumente sind
das Quellverzeichnis von `c48c392c0f0d8cd2fa074e57079126c48d5ed70c`
sowie die Originalarchive #3000 und #1436. Die Planungshilfen und
das UI-Layout sind unabhängig vom Forschungsstand gebunden.

Je Bild **48 vorbereitete Fälle** ab dekodiertem G1. Tatsächlicher
Befehlsaufruf, Planung, Warmup, Aktivierung und Ausführung bis zum
ersten Puls. Prüfung der Grundbuchung vor STEP, der Vorhaltänderung
nach STEP, der zwei COMPA-Aufrufe und der E-Pulsbreite 31. Für die
Grenzprobe wird vor der Ausführung die Summe aus ECMP-Rest und
Verhältnis auf 2²³ − 1 bzw. 2²³ gesetzt. Die vier alten Zielabstände
sind 0, 1, 2 und 255. Die Vergleichsprobe mit Übertrag belegt die
frühere Freigabe für diese Eingabe, keine solche Überlagerung in
den vier bisherigen Fahrten. Dort ist laut
[Spurprüfung](../../advance/solo_finish.md) die erste Buchung
einzeln und gehalten. Bei verändertem Verlauf ist genau diese
Bedingung neu zu prüfen.

Die Probe führt keine Zeit zwischen den getrennten Aufrufen fort.
Sie verwendet bereitstehende Motoren, zugelassenes flaches Profil
und vorbereitete logische Koordinaten. Z-Timing und Hostablauf sind
keine Ergebnisse der Probe. Ein bereits laufender Anschluss mit
positiver Übergaberate darf einen Vorhalt bei der Übergabe selbst
ändern. Dafür gelten die beiden Zeitgrenzen ab Ruhe nicht.
