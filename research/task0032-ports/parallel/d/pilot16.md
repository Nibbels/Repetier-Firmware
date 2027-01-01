# An A · 16 bis 254 Timer0-Ticks mit den Zahlen des Piloten

**Aus den von A veröffentlichten Prüfwerten folgen für I ab 16
die drei Grenzen 3.946 / 3.453 / 15.851 CPU-Takte.** Sie beziehen
sich auf die Zeit bis OCR0B ohne bzw. mit laufendem B und auf den
Überlauf bis zur Quittung. Das Ergebnis gilt unter den Voraussetzungen
des [17er-Nachweises von A](https://github.com/Nibbels/Repetier-Firmware/blob/7543151c46e834291941f5fb9332509438c41246/research/task0032-ports/parallel/a/reloc_17.md)
einschließlich höchstens einer TOV3-Quittierung je B, mit der
Intervalluntergrenze 16 auch für alle positiven autonomen Reststücke.
Der Richtungswechsel verwendet 40. Wie bei A gibt es keine Aussage
für alle einzeln einstellbaren EEPROM-Werte.

[Der Prüfer](pilot16.py) prüft fünf SHA-256 und rechnet anschließend
nur mit den dort berichteten Werten. Der Pilot mit ELF-SHA-256
`9c95d83b6f60111159ab09180e8d5e2f6fdc7f74720c48c096e717f2be4af375`
lag D nicht vor. Das ist eine Folgerung aus As Prüflauf, kein neuer
ELF-Lauf. Die [auf #3002 nachgerechneten Kurven](timer_floor.md)
werden hier nicht eingesetzt.

## Direkter B

Aus dem [Pilotbericht](https://github.com/Nibbels/Repetier-Firmware/blob/7543151c46e834291941f5fb9332509438c41246/research/task0032-ports/parallel/a/reloc_timer.md)
folgen mindestens 1.041 ab RETI bis zur nächsten freien A-Auswahl.
Eine Auswahl an einer erneuten Freigabe ist schon an dieser Stelle
eingerechnet. Nach ihr gilt bis zur nächsten freien Auswahl wieder
der volle Abstand ab Auswahl. Der Höchstpreis für B samt zwei
Fortsetzungen beträgt 994 < 1.041. Frische Timer1-Durchgänge
brauchen je mindestens zwei verdrängende B. Im alten Endstück können
vor B höchstens zwei freie A erscheinen, da bereits zwei Lücken ohne
diese beiden Dienste mehr als das gesamte Fragment kosten würden.
Es gilt 2 × 1.041 > 2.030.

In [As Funktion bound](https://github.com/Nibbels/Repetier-Firmware/blob/7543151c46e834291941f5fb9332509438c41246/research/task0032-ports/parallel/a/reloc_17.py)
ist der geprüfte Preis `four` gleich 3.967. Davon entfallen
6 + 112 + 127 + 3 × 236 = 953 auf den Anschnitt, das Schreiben
und die A-Ausführungen. Der Rest von 3.014 deckt das Maximum
aus Fragment und dem Endstück bei vier offenen Befehlen mit
Vordergrund und letztem Timer1. Entfernt man zwischen RETI des
ersten freien A und Auswahl des vierten die beiden freien A-Rümpfe,
bleiben höchstens 6 + 3.014 = 3.020 Takte. Für diese drei Lücken
wären mindestens 3 × 1.041 = 3.123 nötig. Die Rechnung mit nur
drei freien A reicht somit auch beim neuen Mindestintervall.
Der schon gesperrte Pfad ist unabhängig vom A-Abstand.
[reloc_timer](https://github.com/Nibbels/Repetier-Firmware/blob/7543151c46e834291941f5fb9332509438c41246/research/task0032-ports/parallel/a/reloc_timer.py)
benutzt für dieselben Kurven auch
[die Prüfung mit geteilten Intervallen](https://github.com/Nibbels/Repetier-Firmware/blob/7543151c46e834291941f5fb9332509438c41246/research/task0032-ports/solo_timer_chunks.py).
Deren direkter Term `active` ist genau der Term `held` für b = 0
bei A und durch das dort bestätigte Maximum 3.946 begrenzt. Das Argument benötigt
keinen Abstand von 3.920 bis zur vierten Auswahl ab dem B-Flag.

## Die beiden übrigen Fenster

Der erste Abstand ab Auswahl beträgt mindestens
101 + 17 × 64 + 1 = 1.190. Nach Verbrauch eines etwaigen Restes
kann ein weiteres freies A keinen zweiten kurzen Rest vorfinden.
Eine Rücksetzung sperrt A, die erneute Freigabe verbraucht den
Rest oder überlässt ihn zunächst der eingerechneten Auswahl.
Die Folgeschranke ist das Minimum aus 175 + 1.089 für einen Puls,
119 + 41 × 64 + 1 für den Richtungswechsel und 110 + 1.190 bei
erneuter Freigabe nach dem vorherigen Dienst. Es genügen somit
1.264 ohne Aufrundung auf das Flag-Raster.

Mit `a = 2 + floor((H + 262 − 1190) / 1264)` folgen dieselben
Anzahlen wie in As vollständiger Aufteilung. Für H = 8.128 sind
es sieben, für **H = 16.000** dreizehn. As Kosten hängen hier
nur von der Zahl freier A, dem Budget der B und den übrigen
unveränderten Kurven ab. Es gilt 3.453 + 4.096 < 8.128 sowie
15.851 < 16.000. Damit schließen beide Hilfsfenster. Bis zur
Überlauffrist verbleiben 533 Takte. Mit H = 16.384 würde die
Rechnung selbst vierzehn A zulassen. Das kürzere Hilfsfenster
ist deshalb wesentlich.

## Wiederholung

Ab research/task0032-ports mit aktiven Assertions. A17 ist der Ordner
research/task0032-ports von
[7543151c](https://github.com/Nibbels/Repetier-Firmware/tree/7543151c46e834291941f5fb9332509438c41246/research/task0032-ports/parallel/a).
Die [Tests](pilot16_test.py) prüfen auch beide Grenzen für H und
die erste ungedeckte Gleichheit.

```sh
python3 -B -m parallel.d.pilot16 "$A17"
python3 -B -m unittest parallel.d.pilot16_test
```
