# Fortgesetzte Mischfahrt mit E-Rückzug, Leerfahrt und Wiederanfahren

**Im untersuchten Siebenerblock ist vor der ersten positiven E-Buchung
nach dem Rückzug auch der letzte leere COMPA beendet.** Bei intakter
Zeitführung bleiben mindestens 2.179 CPU-Takte Reserve. Ohne diese
Zeitannahme liefert die angerechnete Timer1-Arbeit eine schwächere
Grenze für den Saldo. Keine von beiden Rechnungen setzt ein bestimmtes
Paketintervall voraus.

## Programm und Geltung

[Prüfer am Programm](density_linked.py) für RF2000-X44, Arduino #3000
und Native #1436 von `c48c392c`. Der Prüfer übergibt sieben dekodierte
G1 ab Startpunkt (10, 10, 0,2) mm, E = 0, E-Rest null, 152,38 XY-
und 280 E-Schritte/mm, Advance 20 ms, neutraler Fluss, F5880.
Er liest die fertigen Planerfelder vor Ausführung. Das sind zwei
Funktionsproben und die Analyse des verknüpften Timer1. Die folgenden
Zeiten sind **bedingte Schranken**, kein gemessener Druck.

| Achse und absolutes Ziel in mm | Absolutes E in mm | Primärschritte | E-Grundbuchungen | vMax in Schritten/s | Q16-Faktor |
|---|---:|---:|---:|---:|---:|
| X 10,5 | 1/16 | 76 | +18 | 2.071 | 301 |
| Y 10,5 | 1/8 | 76 | +17 | 3.638 | 301 |
| E | −1/8 | 70 | −70 | 4.480 | 0 |
| X 10,75 | −1/8 | 38 | 0 | 3.075 | 0 |
| E | 1/8 | 70 | +70 | 6.734 | 0 |
| X 11,25 | 3/16 | 76 | +18 | 7.339 | 301 |
| Y 11 | 1/4 | 76 | +17 | 7.912 | 301 |

Die beiden letzten Linien haben eine gemeinsame Planrate 987. Alle
übrigen Übergänge haben Rate null. Mit der jeweiligen Ratenobergrenze
gilt für den Vorhalt h höchstens die aufgerundete Zahl vMax × Faktor /
65.536, hier insgesamt 37. Das schließt die Hysterese beim Absenken
ein. Bei Faktor null erfolgt die Freigabe auf exakt null. Über einen
Wechsel wird auch die alte Grenze bis zur Veröffentlichung berücksichtigt.

Vorausgesetzt sind vollständige ordentliche Queue-Fahrten ab p = h = 0,
Bresenham-Neustart je Linie, ununterbrochener E-Besitz mit Advance,
fester E-Takt I = 36 bis 40 und Rest höchstens 40 Timer0-Ticks. Kein
Abbruch, Motorwechsel, Eingriff in die Bilanz, Überfahren, Direktbetrieb,
Abbremsen wegen Druckstopp, Pause oder Fehler. Verzögerungen beim
Nachschub sind zulässig, soweit Geometrie, Raten- und Übergabegrenzen
erhalten bleiben. Der ECMP-Rest läuft normalisiert weiter. Je
Grundbuchung sind 0 bis 419.431 Einheiten von 2⁻²³ erlaubt. Andere
Flusswerte ändern die Geometrie vor der Prüfung.

Für D bleiben die [Dienstvoraussetzungen](../../advance/interval.md)
zu belegen. CPU-Takte bei 16 MHz, Timer0-Tick 64 Takte. Für mindestens
zwei dauerhaft offene Schritte derselben Richtung wird eine erste
Bedienung binnen F = 19.585 ab Buchung verlangt, bei passender DIR
binnen 12.663 auch für einen Schritt. Folgepulse bei weiterem Bedarf
binnen B = (I+2) × 64 + 4.234, höchstens 6.922. Das setzt u. a. die
3.963 bis zur COMPA-Auswahl, 262 eigene Takte, neun für das alte
Ziel und die Masken- und Taktbedingungen voraus. Die lokalen
Prüfungen berechnen keine gemeinsame IRQ-Latenz.

## Welchen Zustand erreicht der Rückzug?

Seien p der offene E-Saldo, q = p − h = gebuchte Grundmenge
einschließlich ECMP minus Nettoflanken. Nach der letzten Buchung
auf Y gilt q ≤ 4. Die anschließende Bedienung kann q höchstens bis
null anheben. Vom Beginn des Rückzugs bis nach seiner letzten Buchung
gilt somit für die Änderung der Nettoflanken höchstens −70 + 4 + 60
= −6. Denn am Ende des Rückzugs gilt q ≥ −60 nach der Zeitrechnung
unten. Mit h = 0 und ausschließlich negativen Buchungen gibt es nach
dem ersten Rückpuls keinen Grund mehr für DIR vorwärts.

**Zeitnull ist die letzte Grundbuchung des Rückzugs.** Die 38 X-Schritte
beginnen und enden bei Rate null, a = 228.570. Nach j Schritten ist
die Wurzel der Energie höchstens der ganzzahlige Anteil der Wurzel aus
2a × min(j,38−j), zusätzlich durch vMax begrenzt. Aus den benachbarten
Werten r, r' folgen aufgerundet 32.000.000 / (r+r') Takte Mindestperiode.
Die Summe einschließlich des ersten Intervalls ab Aktivierung beträgt
412.704. Anschließend beginnt auch die E-Linie aus Ruhe, a = 1.680.000.
Bis zum ersten E-Schritttermin vergehen mindestens 17.458 Takte.
Das verlangt die unten genannte vollständige Zeitführung.

| Ab letzter negativer Grundbuchung | CPU-Takte |
|---|---:|
| Spätester letzter Rückpuls bei passender Richtung, 12.663 + 59 × 6.922 | 421.061 |
| Spätestes Ende der leeren Folgebedienung | 427.983 |
| Früheste positive Buchung | 430.162 |

Damit sind p = h = 0, DIR rückwärts, OCIE0A aus und das Restwort null.
Ein altes Vergleichsziel oder ein inzwischen gesetztes Flag ist möglich.
Die erste positive Buchung bleibt ohne ECMP-Übertrag als Einzelschritt
gehalten. Bei Übertrag ist unmittelbar DIR vorwärts zulässig, sonst
ab der zweiten Buchung. Am Ende der positiven E-Linie gilt q ≤ 55.
Bis zur folgenden ersten X-Buchung vergehen wieder mindestens 47.338
Takte. Bei mindestens fünf offenen Schritten genügen F + 4B ≤ 47.273
für fünf Pulse. Damit bleiben vor der X-Buchung höchstens 50 offen.
Dieser Nachweis garantiert keine vollständige Wiederherstellung vor X.

## Schranken über alle Buchungsfenster

[Rechnung](density.py) für einzelne oder periodisch wiederholte
**quantisierte** Folgen. Wiederholung meint hier dieselben Grenzen
über beliebig viele Blöcke. Identische absolute Befehle würden andere
Wege ergeben. Der Prüfer behandelt beide Richtungen s = ±1. Ein
Eintrag enthält die vorzeichenbehaftete Grundbuchung, eine Untergrenze
für den Abstand zum nächsten Eintrag, den Vorhaltsbereich seit dem
vorigen Eintrag und den ECMP-Deckel. Nullbuchungen markieren zusätzliche
Beobachtungen, hier das Ende des letzten produktiven Timer1 nach RETI.

Für die Buchungen j bis i sei V die Summe aus 1 + ECMP-Deckel in
gewählter Richtung und −1 gegen sie. Die gerichtete Grundmenge ist
höchstens ⌈V⌉, weil sich nur der erste und letzte ECMP-Rest unterscheiden.
Sei m die Untergrenze von s·h zwischen der vorigen Buchung und j.
Man wählt das letzte solche Intervall, in dem s·p ≤ 1 vorkam. Dann galt
s·q ≤ 1 − m. Bis zur Buchung j können Pulse diese Grenze nicht erhöhen,
da q nur gegen −h läuft. Danach ist bis unmittelbar vor i stets
s·p ≥ 2, andernfalls läge der letzte Eintritt später. Für j = i wird
keine Bedienung gefordert. Bei einer Abstandsuntergrenze t gilt

    s·q(i) ≤ max über j von 1 − m + ⌈V − max(0,t−F)/B⌉.

Das folgt aus mindestens max(0,⌈(t−F)/B⌉) Pulsen und der Differenz
zweier Aufrundungen. Die Rechnung hält für junge und alte Fenster je
ein Minimum des Präfixwerts. Bei Wiederholung muss in beiden Richtungen
B × V einer Periode höchstens deren Zeitgutschrift P sein. Dann kann
man am Anfang ganze Perioden streichen, solange mindestens F übrig
bleibt. 2 + ⌈F/P⌉ Wiederholungen genügen. Bei P = 0 und V ≤ 0 reichen
zwei. Ein positiver Überschuss bedeutet, dass der Nachweis ausbleibt.

**Zeitrechnung.** Bei intaktem Zeitanker, gültigen Energien und
vollständigem CTC- und Restzeitablauf nimmt der Prüfer T =
⌈16.000.000 / vMax⌉ je innerem Primärabstand. Er verwendet die
Buchungsindizes ⌊jN/|E|⌋ ab null. Für den Abstand a bis b innerhalb
einer Linie zählt vorläufig (b−a)T, als Suffix bis Linienende
(N−1−a)T. E-freie Zwischenlinien kosten null. Der Store liegt vor
dem zugehörigen Achsenanker. Über das **ganze** Fenster wird darum
einmal das größte T von 7.726 durch Erhöhung von F abgezogen. So zählen
innen höchstens b−a−1 sichere Abstände und im letzten Präfix höchstens
max(0,b−1). Bei E als Primärachse gilt dieselbe Rechnung mit der
Zählerprobe nach der Buchung. Die Leerfahrt oben wird separat ab
Aktivierung angesetzt.

**Arbeitsrechnung.** Die zweite Rechnung braucht keine nominale
Periode. Nach dem [Verfahren mit gekürzter Arbeit](../../joint/step_capacity_clip.md)
werden höchstens 216 eigene Timer1-Takte bis zur nächsten Pflichtöffnung
angerechnet. Über den Aufrufwechsel sind es höchstens 98 ab letzter
Öffnung und 118 bis zur ersten. Auf beiden Bildern ergeben die kürzesten
Wege über das Dekrement bei `0x2d94a` einschließlich Rückkehr mindestens
801 bei aktiver E-Achse, auch am Linienende. Die zwei Kopien jedes
gesperrten Abschnitts im Graphen erlauben entweder die echten Takte
oder den gekürzten Gesamtpreis. Je produktivem Slot zählen nur 801.
Der erste Slot kann bereits begonnen haben. F wird darum einmal um
801 erhöht. Der folgende Vergleich erfordert höchstens
(I+2) × 64 + 4 + 216 = 2.652 bis 2.908 Takte solcher Arbeit. COMPA und
fremde Arbeit zählen null. Das setzt voraus, dass ein fälliger A bei
fortbestehender Freigabe spätestens an der nächsten Pflichtöffnung
bedient wird. Die reale Folgedienstfrist B bleibt getrennt.

| Gültig für I = 36 bis 40 | q über den Block | q nach letztem Timer1 | Ab drain bis zum letzten Puls |
|---|---:|---:|---:|
| Arbeitsrechnung | −80 bis +64 | −38 bis +58 | 413.084 Takte |
| Mit Zeitankern | −60 bis +56 | −38 bis +46 | 330.020 Takte |

Bei der Entleerung wird h auf null gesetzt. Der Tabellenwert verlangt
keine neuen Aufträge und durchgehende Freigabe ab Eintritt in
`drain()`. Dafür gelten 18.530 + (max |q| − 1)B. Die Zeit bis zum
Eintritt und ein möglicher Widerruf sind [separat](drain.md) zu prüfen.

## Weitere Klassen

* Bei mindestens vier Primärschritten je Grundbuchung auf jeder
  produktiven Linie gilt mit der Arbeitsrechnung −L−9 ≤ q ≤ 9 und
  |p| ≤ L+9 für h in [0,L]. Jeder Buchungsabstand enthält mindestens
  vier Slots, auch das letzte Suffix. Je Richtung dominiert die
  gleichgerichtete Folge mit Abstand 4 × 801 und konstant ungünstiger
  Vorhaltsgrenze. Das deckt wechselnde Vorzeichen, XYZ, wechselnden
  Fluss und beliebige Leerfahrten bei erfüllter Dichte ab. Selbst
  L = 16.383 lässt die Reservierung für zwei weitere Schritte zu.
  Bei ECMP bis eins reichen sieben Slots für I = 36 bis 38 und acht
  für I = 39 oder 40, mit 11 bzw. 10 statt neun Schritten.
* Bei beliebig dichter E-Geometrie reicht alternativ ein garantierter
  Abstand der tatsächlichen Buchungen von ⌈(1+ρ)B⌉, beim regulären
  ECMP-Deckel also 7.000 bis 7.269 CPU-Takte. Auch endliche dichtere
  Stücke lassen sich mit der Fensterrechnung prüfen. Bei den beiden
  reinen E-Fahrten über je 280 Schritte mit vMax 1.400, h = 0 und
  ausgeglichenem Beginn ergeben sich mit Zeitankern |q| ≤ 5 und
  höchstens 46.218 Takte ab drain. Der [ortsabhängige ECMP-Anteil](balance.md)
  bleibt in der gebuchten Summe enthalten.
* Ein gehaltener einzelner Gegenschritt ohne Folgebedarf oder
  Entleerung kann unbeschränkt alt werden. Die Grenzen für q liefern
  weder eine mechanische Toleranz noch eine Freigabe beliebiger
  E-only-Dauerlast. Ein begrenzter Nettosaldo allein schließt die
  Verrechnung von Rückzug und Wiedervorschub nicht aus.

## Nachprüfung

Ab `research/task0032-ports`, aktive Assertions, Python 3.12 und
NetworkX 3.4.2. Das Modul `parallel.b.density_linked` erhält in dieser
Reihenfolge den Quellstand `c48c392c` und die beiden in
[STATUS.md](STATUS.md) geprüften Originalarchive #3000 und #1436.
Das Modul `parallel.b.density` braucht keine weiteren Argumente.
2.444 Gegenrechnungen prüfen alle Fenster direkt, darunter 1.194
periodische. Hinzu kommen Zeitfälle mit sinkendem Vorhalt. Die
Aussagen setzen die ausgewiesenen Betriebsbedingungen voraus.
