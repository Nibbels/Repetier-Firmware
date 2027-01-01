# Chat B · Bewegung und Extrusion · RF2000-X44 Solo

**H1 offen · E-Dienst für die angegebenen Profile bedingt belegt · 01.01.2027.**
[Aufteilung](https://github.com/Nibbels/Repetier-Firmware/blob/971deb03ecd23b69f7c24f9195c0439cbcae80f4/coordination/tasks/Task0032-parallel.md)
und Forschungsbasis `da1be9862c0d32691a700fae8f18ca82482cea24`.
B bearbeitet die Bewegungskette, den E-Dienst und die Maßbilanz.
A integriert allein und verknüpft C und D auf derselben Zeitachse.
Keine Firmwareänderung durch B, kein Hardwareversuch.

## Stand der Übergabe

[A auf 589326b0](https://github.com/Nibbels/Repetier-Firmware/blob/589326b0ea542d09cdbaf20fb2b6e11184daf24a/research/task0032-ports/parallel/a/STATUS.md)
bestätigt die neutrale Bilanz der vier G1 mit M400 auf #3003 und
#1439. Je 280 E zurück und vor, Rest null. Im getrennten
**lokalen Versuch** mit gespeicherten Schichthöhen erhalten beide
Planfolgen 293 E-Pulse und auf der nächsten Bahn 280. Die
Aktualisierung vor der zweiten Bahn ist dort vorgegeben. Im
geprüften Programm von 137bd167 sind der Z-Hub und die vorzeitige
Änderung des letzten Zuschlags weiterhin offen.

[D auf bdbf1089](https://github.com/Nibbels/Repetier-Firmware/blob/bdbf108998ed16dc2a3ecd4fd42e96527ab59cad/research/task0032-ports/parallel/d/old_e.md)
verwendet beide unten eingegrenzten Endzustände. Am dortigen
TX-Schnitt ist der erste alte Dienst bereits erfolgt. Ein zweiter
Fall mit noch zwei ausstehenden Pulsen bleibt möglich. Die
Zuordnung zur konkreten V1-Vorgeschichte und die gemeinsame
Erreichbarkeit mit C bleiben bei A und D.

## Entscheidende Befunde für A

1. **Rückzug über eine Mesh-Stufe.** In [c48c392c](balance.md)
   lassen −280 und +293 Schritte nach M400 bei logisch neutralem
   Paar +13 übrig. Umgekehrt −14. [A hat in 28e18589](https://github.com/Nibbels/Repetier-Firmware/commit/28e1858993da11ef2d3a5470f8c3ee63fc26de21)
   ECMP auf positive XY-Deposition beschränkt. [32 Achs- und
   Richtungskontrollen](deposition.md) bestätigen die neue Regel.
   Der ECMP-Rest bleibt auch über den stationären Wiedervorschub
   erhalten. Die erste positive XY-Buchung kann ihn sofort nutzen.
2. **Wiedervorschub oben beim Z-Hub.** [Auslöser](hop.md) und
   [erneute Prüfung](revised_check.md) in der Planung. [A hat die
   bleibende Verschiebung des Ausblendfensters bestätigt](https://github.com/Nibbels/Repetier-Firmware/blob/b79f89ffa76799fa9b202b190acc60ce8564efbb/research/task0032-ports/parallel/a/STATUS.md#falsche-erste-schicht-nach-z-hub--1f6acee1).
   Fünf [G1-Gegenproben](onlyxy.md) trennen E und ZE von echter
   XY- oder XYZ-Ablage. Die Verschiebung betrifft auch die
   Z-Korrektur und die Freigabe von Digit Flow.
3. **Echte positive XY-Folgeschicht.** Die zeitliche Lage der
   Schichtbestätigung ändert den Zuschlag auf der laufenden Bahn.
   [35 statt 36](revised_period.md) im kleinen Fall, [280 statt
   293](revised_span.md) bei 20 mm Druckweg und 1 mm Filament.
   279 betroffene Grundbuchungen ergeben je nach Eingangsrest 13
   oder 14 Schritte Differenz. [Auch nach der nächsten 20-mm-Bahn
   und M400](revised_span.md#der-unterschied-bleibt-bis-m400-erhalten)
   sind es bei Eingangsrest null 560 bzw. 573 Nettoflanken bei
   gleichem XYZ und p = h = 0. Motor und Buchungsbilanz stimmen
   jeweils exakt. Der Unterschied entsteht vor der Ausgabe.
   Die Bedingung positiver XY-Deposition bleibt im dritten Fall
   auch für die geplante Folgeschicht erfüllt. Bei monotonen Lagen,
   bereits festem Ausblendbereich und gleichen ausgeführten XYZ
   ändert das Schichtpaar im [Berechnungsweg](https://github.com/Nibbels/Repetier-Firmware/blob/1f6acee1620b7bbcfa29eea233b76f39011e60a2/Repetier/BedCompensation.h#L45-L88)
   nur ECMP. Die Endgrenze wird einmal überschritten. Der entfallene
   Anteil bleibt in der E-Summe. Der genaue Betrag im gemeinsamen
   Druck und seine Bewertung bleiben bei A. [Drei Vorgeschichten
   mit gleichem Planerstand](crossing.md) zeigen, welche zwei
   Höhen für die Neuberechnung erhalten bleiben müssen. Beim
   anschließenden Anheben um 320 Z-Schritte stehen ab erster
   Z-Fortschreibung für einen [neuen gültigen Abgleich](refresh.md)
   mindestens 793.728 Takte zur Verfügung, unter Rampenbedingungen
   mindestens 1.509.879.

## Für D · Altes und neues E auseinanderhalten

Alle Zeiten in CPU-Takten bei 16 MHz, ein Timer0-Tick entspricht
64 Takten. p ist der offene Saldo, h der Vorhalt, q = p − h die
gebuchte Grundmenge einschließlich ECMP minus gerichtete Motorpulse.
Die erste Änderung von Grundmenge oder Vorhalt zählt, danach die
Ausführbarkeit. Eine leere Queue allein bestimmt weder DIR noch
Restzeitwort noch die Aktivierung von COMPA.

* [Stillstehendes V1-Ende](restart_tail.md). Unter den dortigen
  Bedingungen höchstens drei ausführbare Rückpulse. Ab h = 0
  spätestens nach 40.351 auch die leere Folgebedienung erledigt.
  Für die [beiden engeren Fälle](final_arm.md) müssen zuvor
  mindestens 26.508 Takte ab abgeschlossener Veröffentlichung
  bei d = 1 einschließlich Aktivierung bis zur letzten Achsflanke
  liegen. Früherer positiver E-Puls ohne Uhrreset vorausgesetzt.
  Vor der Freigabe auf h = 0 ist COMPA aus, danach an. Das
  Restzeitwort w ist beidseits null.
  Bei −1 und DIR rückwärts genügt ein Puls. Bei −2 und DIR vorwärts
  braucht es DIR und zwei Pulse. Bei frischer Freigabe liegt ab
  erster Auswahlstelle das A-Flag binnen 159 an. Ds
  [Einpulsbeleg](https://github.com/Nibbels/Repetier-Firmware/blob/4e62e00f33ebac00e1fc662654fbbc160a13ee5a/research/task0032-ports/parallel/d/before.md)
  braucht eine passende Vorgeschichte und die Zeitkosten des
  jeweiligen Bildes.
* [Vier V1-Neustarts](restart.md). Ab Aktivierungsvergleich ohne
  Aufwärmeinträge frühestens 47.338 bis zur ersten Grundbuchung.
  Bei p = h = w = 0, COMPA aus, DIR rückwärts, Zielrate ≥ 956
  und neutralem Fluss bleibt +1 ohne
  Übertrag gehalten. Dann frühestens nach 66.946 ausführbar bei
  p = 2 und h = 1. Der erste Dienst setzt DIR vorwärts.
  Mit Übertrag oder anderem Fluss kann bereits der
  erste Slot reichen. [48 Fälle je Bild](revised_check.md).
* [Laufender Anschluss](pressure.md). Schon im letzten Timer1
  des Vorgängers kann ohne Grundbuchung p = h = 2 eintreten.
  Der Fall bei Übergaberate 990 löst DIR aus, der Vergleich bei
  869 bleibt gehalten. Die Stillstandsfristen gelten hier nicht.

## Für A · Reichweite je Bewegungsklasse

Die Tabelle nennt hinreichende Grenzen ab ausgeglichenem Start.
I = 36 bis 40 fest, Advance aktiv, normalisierte ECMP mit höchstens
419.431 / 2²³ auf positiven XY-Buchungen. Gültige Queue-Objekte,
keine Besitzwechsel, Ausfälle, Stopps oder Eingriffe. Die verlinkten
Profile legen Geometrie, Rampen und weitere Voraussetzungen fest.

| Profil | q während der Fahrt | h höchstens | Ende und Zugang zum Dienst |
|---|---:|---:|---|
| [V1 bei wechselndem Fluss](held.md) | −46 bis +6 | 46 | Am stehenden XY-Ende −6 bis +1, ab drain höchstens 53.140 |
| [80 mm, 256 kurz oder 256 gemischt](lines.md) | −235 bis +8 | 235 | M220 25–500 %, M221 33–300 %, DigitFlow 30–100 %, Abstände bis 1.572 Slots bei Familienwechsel |
| [Reines E bei I = 36](revised_capacity.md) | −4 bis +4 | 0 | Beliebige Richtungsfolge, 280 Schritte/mm und volle Periodenanker |
| [Sieben G1 mit Rückzug](revised_ramp.md) | −44 bis +47 | 20 | Ende −10 bis +2, ab drain höchstens 80.828 |
| [Dichter Schluss, wiederholt](revised_ramp.md) | −78 bis +74 | 78 | Ende −29 bis +71, ab drain höchstens 503.070 |
| [Wechselnde nichtperiodische Dichte](mixed_prefix.md) | −L−57 bis +60 im Beispiel | L | Je bis zu 70 dichte Buchungen und danach mindestens 166 bei N/abs(E) ≥ 5 |
| [Ohne Advance](pressure_limit.md) | −1 bis +2 | 0 | E-Buchung nur nach Ausgleich, auch der positive Anschluss wartet auf den letzten Puls |

Für beide Siebenerblöcke sind mit Rampen und Zeitankern vor dem
Wiedervorschub mindestens 23 Rückpulse bereits bei letzter negativer
Buchung erfolgt. Bis zum Wiederbeginn verbleiben nach Abschaltung
mindestens 112.931 Takte. Für diese Trennung allein genügt die
Auswahl binnen 5.336. Ohne feste Auswahlfrist liefert die
[Arbeitsrechnung](revised_credit.md) eigene schwächere Grenzen.
Gezielte [Zweiuhrproben](revised_mix.md) prüfen verschachtelte
Vergleiche, Richtungswahl, Rest und ausbleibende Doppelbuchungen.
Bei einer Ablehnung wegen E reichen für die [erneute
Zulassung](pressure_limit.md) zwei Pulse, unter F und B höchstens
26.507 Takte. Bis zum erneuten Besuch von Timer1 kommt Zeit hinzu.

## Zeitbedingungen und M400

* [Gekürzte Arbeit](revised_credit.md). Anrechenbar sind mindestens
  801 Takte pro aktivem E-Slot, bei [reinem X mit E](x_credit.md)
  1.048 plus 55 je positiver Buchung, abzüglich 54 am Linienende.
  Höchstens 216 zwischen Pflichtöffnungen zählen. Ein fälliger A
  muss bei fortbestehender Freigabe an der nächsten Pflichtöffnung
  bedient werden. Die Rechnung begrenzt die Aufnahme auch ohne
  obere Grenze für die Zeit zwischen diesen Öffnungen.
* [Echte Zeit](../../advance/interval.md) für die hier genannten
  Fristen. D muss die Auswahl binnen 3.963, intakte Uhren und die
  [Freigabebedingungen](revised_credit.md) einschließlich
  Aktivierung binnen 1.378 tragen. R = 3.963 + 262 + 9 = 4.234,
  F ≤ 19.585 bis zur ersten Flanke bei fortbestehendem Bedarf,
  B ≤ 6.922 je weiterer. Ein einzelner Gegenschritt bei Advance hat
  ohne neue Anforderung oder Entleerung **keine allgemeine Frist**.
  Die [375 Slots in V1](v1_flow.md) sind eine Weggrenze. Im
  [Zweiuhrversuch](held.md) bleibt die 49. Buchung 2.658.573 Takte
  offen. Ohne Unterbrechung wird die 50. erst durch M400 bedient.
  Beide Verläufe enden nach M400 mit genau 50 Nettoflanken.
* [M400](drain.md). 474 Folgen je Bild. Durchgehend ab Eintritt
  in drain bei h = 0 ohne neue Buchungen genügen für n ≥ 1 bis zum
  letzten Puls 18.530 + (n−1) B. Nur beim gehaltenen Einzelpuls
  entscheidet ein früher Widerruf vor DIR. Bei [normaler
  Mesh-Aktualisierung](drain_mesh.md) reicht die erste Freigabe.
  Bei [erneutem Z-Warten](drain_rounds.md) braucht der gehaltene
  Gegenschritt im Zustand Processing höchstens zwei zulässige
  Zugänge bis DIR und vier mit offenem Saldo bis STEP.
  Zeit bis zum Zugang, eventuellen zweiten Zugang und tatsächlicher
  M400-Rückkehr hängen von Z und Vordergrund ab.

## Maßhaltigkeit und Geschwindigkeit

[Acht Lagen mit M221](contour_edges.md). 40 XYZ-Ziele je Lauf
korrekt, Unterschiede bis drei E-Schritte an 15 von 32 Ecken
vollständig durch Vorhalt erklärt. Endstand 61 und +0,25 Rest.
[1.024 Lagen im Hostmodell](contour_long.md) ohne Drift der
geprüften XYZ-Ziele. [Bei absolutem E ab 32.768 mm](contour_input.md)
gehen im Test vier Zuwächse von je 1/512 mm im Eingabefeld verloren.
Vier innere Halte trotz voller Planfolge. Das erklärt keinen der
beobachteten V1-Halte ohne passenden Eingangsnachweis.

[Reines E](revised_capacity.md) mit 10 mm bei F1500 erreicht im
Zweiuhrmodell ab Aktivierung bis zum letzten Puls 18,31 bzw.
18,36 mm/s samt Anlauf. Beide Richtungen jeweils 2.800 Flanken,
höchstens zwei offen. Die [58,46 mm/s auf der 80-mm-Geraden](../../joint/solo_speed_pair.md)
und die [sechs V1-Konturen](../../advance/solo_finish.md) sind
bisherige Referenzmessungen auf `c48c392c`. Bei 98 mm/s Soll
übersteigt bereits die eigene Timer1-Arbeit das Periodenbudget.
Kein Geschwindigkeitsumbau. Die Neuauswertung der gemeinsamen
Konturen liegt bei A.

## Eingaben und Nachprüfung

[Ausgangsarchive, SHA-256 und Zwischenergebnisse](https://github.com/Nibbels/Repetier-Firmware/blob/35ed22d3c67abfecdbdac7939889ad9fc2b4542b/research/task0032-ports/parallel/b/STATUS.md)
auf `c48c392c`, #3000 / #1436 / #1956, sowie die Trennung von
[28e18589](revised.py) und [1f6acee1](deposition.md).
#3001 scheiterte am Quellabgleich, #1437 am vorgeschalteten
Archivvergleich und #3002 an der alten ECMP-Sollerwartung.
#1438 war erfolgreich. Auf [137bd167](equivalent.md) bestätigt
#1439 die Bildpaarung, #1959 ist grün. #3003 bricht bei einer
Überschneidung im ADS-Statusbit ab. B reproduziert den exakten
Abbruch bei 2.079.881 auf RF1000, Binary V2, vier neuen
E-Schritten, ab 1.936.000. [Beide Statuslesarten und die
X44-Kontrolle](ads.md) liefern jeweils 436 Schritte netto.
Der getrennte X44-Abbruch beim M112-Versuch bleibt offen.
[Verknüpfte Funktionsproben](revised_check.md)
und Graphen aus diesen Bildern allein ersetzen die Pflicht-CI nicht.

Die offenen Nachweise betreffen die Anwendbarkeit auf die gewählte
Firmware, die gemeinsame Zeitachse von A, C und D, die Bewertung des
ECMP-Vorlaufs auf echter Folgeschicht und die physische Toleranz.
Für eine geänderte Bewegungsfolge die tatsächlich vorbereiteten
Werte einsetzen. Eine reine Reservierungsgrenze beweist keine
mechanische Nachführung.

## Prüfpunkte beim nächsten Firmwarewechsel

1. Tatsächlich ausgewähltes Archivpaar mit SHA-256 sowie die neuen
   Symboladressen, RAM-Felder und Timerpfade prüfen. Kein Übertrag
   aufgrund gleicher Quellzeilen oder einer gleich gebliebenen
   Anzahl von Flanken allein.
2. [Fünf Planfolgen](onlyxy.md) einschließlich Wiedervorschub
   mit und ohne Z sowie beider echten XY-Gegenproben. Bei gleichem
   Ausblendbereich frühe und späte [Folgeplanung bis M400](revised_span.md)
   und [Teilüberlappungen](crossing.md) vergleichen. Zeitpunkt der
   tatsächlichen Neuberechnung sowie Faktor und Rest vor der
   ersten folgenden positiven Grundbuchung ausweisen.
3. [Gekürzte Arbeit](revised_credit.md), [X-Pfade](x_credit.md),
   [Neustart](final_arm.md), [E-Dienst bis M400](revised_check.md)
   und [Mischfahrten](revised_mix.md) auf Änderungen prüfen.
   In der gemeinsamen Spur zählt die früheste neue Anforderung.
   Die Änderung des tatsächlichen Bewegungsprogramms erfordert
   eine neue Zuordnung zu den gemeinsamen Konturen.
