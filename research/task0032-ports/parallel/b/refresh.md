# Zeitfenster für den ersten neuen ECMP-Wert nach der Grenzlage

[As Versuch bei 8d327241](https://github.com/Nibbels/Repetier-Firmware/blob/8d327241e9088cc62f774a61786082752bb343c5/research/task0032-ports/parallel/a/STATUS.md)
hält den letzten Zuschlag bei weiterer Planung fest. Er setzt eine
erneute Veröffentlichung vor der folgenden XY-Bahn voraus. Für die
[20-mm-Probe](revised_span.md) bleibt dafür während der reinen
Z-Bewegung mindestens **793.728 CPU-Takte** Zeit. Mit nachgewiesenen
Rampen sind es mindestens **1.509.879**. Dies sind Anforderungen
an die gemeinsame Auswertung. Der geänderte Entwurf ist kein
ausgewähltes Bild.

## Bedingung ab dem ersten Z-Nennschritt

Zuletzt ausführende Grenzlage H, dann eine monotone Z-Fahrt um
N Schritte nach oben ohne E. Zeitnull unmittelbar nach der
ersten Fortschreibung des ausgeführten Nenn-Z auf H + 1.
Ab jetzt muss die [Zuordnung nach der Grenzlage](crossing.md)
den Zuschlag null liefern. Das gilt auch bei jeder späteren
Neuberechnung, vorausgesetzt das Objekt und die Grenzen bleiben
erhalten. Ein gültiger Abgleich benötigt eine **neue Aufnahme der
Koordinaten nach Zeitnull** und anschließend die Veröffentlichung
des zugehörigen Werts vor der ersten positiven XY-Grundbuchung.
Frühere Aufnahmen dürfen ihn nicht später überschreiben.

Der [Planervergleich](refresh.py) benutzt die X44-Archive
[#3002 und #1438](deposition.md) und die dortigen Eingaben als
Modul `parallel.b.refresh`. Ab X65 Y40 Z2,25 E0 zuerst X85 E1,
F150, dann Z ohne E-Änderung bei F300, schließlich X105 E2 bei
F150. Geprüft sind die drei Z-Differenzen, jeweils vor und nach
der Veröffentlichung des nachfolgenden X-Ziels. Bei beiden X-Linien
vMax 380, 280 Grundbuchungen. Die Z-Linie beginnt und endet mit
Rate null, vMax 6.400, Beschleunigung 128.000. Die kürzeren
Z-Strecken sind Varianten desselben Versuchs.

Bei intakten [Ankern des Queue-Pfads](https://github.com/Nibbels/Repetier-Firmware/blob/1f6acee1620b7bbcfa29eea233b76f39011e60a2/Repetier/StepExecutor.cpp#L1218-L1269)
zwischen zwei produktiven Aufrufen und höchstens vier Takten
Verkürzung pro Periode zählen ab der **zweiten** produktiven Z-Nennslot noch
N − 2 ganze Abstände. Keine Gutschrift für die Aktivierung, die
erste Bewegung bis dorthin, weitere Aufrufkosten oder das Anfahren
der nächsten Bahn. Ungehinderte Ausführung ohne Eingriff,
Besitzerwechsel oder Stopp. Zeit in CPU-Takten bei 16 MHz.

* Aus der Ratenobergrenze folgt mindestens (N − 2) × (2.500 − 4).
* Mit vollständigem Rampennachweis genügen als obere Raten nach
  i Schritten vᵢ = min(6.400, ⌊√(256.000 × min(i, N−i))⌋).
  Über i = 2 bis N − 1 wird jeweils ⌈32.000.000 / (vᵢ + vᵢ₊₁)⌉
  abzüglich vier angesetzt.

| N | Aus vMax | Mit Rampen | Rest aus vMax nach 63 B-Perioden | Rest mit Rampen nach 63 B-Perioden |
|---:|---:|---:|---:|---:|
| 153 | 376.896 | 1.016.760 | 118.848 | 758.712 |
| 154 | 379.392 | 1.020.361 | 121.344 | 762.313 |
| 320 | 793.728 | 1.509.879 | 535.680 | 1.251.831 |

Die beiden rechten Spalten gelten bei spätestens 63 weiteren
[COMPB-Perioden](https://github.com/Nibbels/Repetier-Firmware/blob/1f6acee1620b7bbcfa29eea233b76f39011e60a2/Repetier/HAL.cpp#L1192-L1198)
zu 4.096 bis zum relevanten Hardwaretermin. Die gesamte zusätzliche
Zeit bis zum neuen veröffentlichten Faktor muss **kleiner** als
der jeweilige Rest bleiben. Timer-Jitter, Verzögerung von COMPB,
Tick-Übernahme im Vordergrund, etwaige weitere Arbeit und die
eigentliche Rechnung zählen mit. Der Bool-Marker allein beweist
keine Frist. Eine bereits laufende alte Berechnung allein genügt
nicht. Bei ausgefallenen Terminen die ganze linke Grenze benutzen.

## Falls der erste neue Wert erst innerhalb der XY-Bahn eintrifft

Bei der geprüften anschließenden X-Linie mit 3.048 Schritten
und 280 Grundbuchungen ist der nullbasierte Index der j-ten
Buchung ⌊(j − 1) × 3.048 / 280⌋. Die Buchung liegt vor dem
zugehörigen X-Anker. Bei höchstens 380 Schritten/s zählen mindestens 42.101
Takte je ganzem Slotabstand, wenn die Periode ab Anker bis
zum nächsten produktiven Timer1-Eintritt vor der E-Buchung
eingehalten wird. Auch die [Restzeitführung im HAL](https://github.com/Nibbels/Repetier-Firmware/blob/1f6acee1620b7bbcfa29eea233b76f39011e60a2/Repetier/HAL.cpp#L710-L817)
muss diese Untergrenze tragen. Damit liegen zwischen erster und zweiter Buchung
mindestens **421.010**, bis zur zwanzigsten **8.672.806**.
Für 3.047 X-Schritte sind diese beiden Werte gleich. Ist nur der
Abstand zwischen zwei Ankern bekannt, entfällt das letzte Intervall
vor der Buchung. Selbst dann bleiben 378.909 und 8.630.705 Takte.

Bei Übernahme vor der zwanzigsten Buchung sind höchstens
19 Buchungen vom alten Wert betroffen. Selbst mit 419.431
Q23-Einheiten pro Buchung bleibt der zusätzliche Beitrag unter
einem Schritt vor Rundung. Mit dem Rest kann es bereits bei einer
einzigen solchen Buchung zum Übertrag kommen. Nach vollen 280
Buchungen im Tal bei 419.430 beträgt der Rest 8.388.496, also nur
112 unter der Schwelle. Deshalb für exakte Übereinstimmung die
Zeitgrenze ab Verlassen von H bevorzugen.

Diese Rechnung betrifft den Weg **weg von H nach oben**.
Beim Eintritt in eine anteilige Grenzlage oder bei Rückkehr
eines Hubs kann der benötigte Wert erst auf H selbst berechenbar
werden. Dann steht die Z-Fahrt davor nicht als Zeitreserve zur
Verfügung. Ebenso gilt die Rechnung nicht für gemeinsame XYZ-
Ablage, geänderte Kalibrierung oder andere Planwerte.
