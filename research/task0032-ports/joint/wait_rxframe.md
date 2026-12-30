# X44 · Die letzten beiden möglichen Starts am Heizungsrahmen

**Zeichen 63 und 64 scheiden als erste verspätete UDR-Lesung einer
neu beginnenden Folge aus.** Die engste Grenze ist 1.276 Takte bei
erlaubten 1.279. Zeit null ist das M von M104 nach G28 auf Arduino
#2995. Die beiden Zeichen enden bei s = +39.680 und +40.320.

Es gelten das [enge Profil](wait_rxbusy.md), die [Vorgängerrechnung](wait_rxpair.md)
und die [Z-Uhr aus dem Vorlauf](wait_rxphase.md). Insbesondere liegt
nach dem dritten Impuls Stufe 12 vor. Bis zum Flag bei −12 ist keine
Zeitgutschrift ausgefallen. Der [Prüfer](wait_rxframe.py) verlangt
diesen Befund als Eingabe der Rechnung. Schon eine ausgelassene
Gutschrift läge außerhalb der hier behandelten Spanne.

## Ein einzelner COMPB

Die Dienste bei +36.177 und +36.241 sind vor s beendet. Nach der
[Erstfehlerbedingung](wait_rxpoll.md) genügt ein Rückblick von
1.919 Takten. Nur B25473 bei +40.337 kann noch dazukommen. Der
[COMPB-Prüfer](wait_rxpublish.md) liefert 381 Takte. Bei
Bettanforderung null lädt `0xdbf4` eine Null. Über `AND` und
`BREQ` entfällt der Weg ab `0xdbfc`. Die längste vollständige
Ausführung einschließlich Eintritt und RETI kostet damit **368**.
Der Tastgrad des Hotends bleibt frei.

## Welche Vergleiche noch folgen können

Die erste reguläre Z-Fälligkeit einschließlich TOP + 1 liegt bei
+34.835 bis +34.866. Bei einer Prüfung ab +34.866 ist der Schritt
bereits fällig oder zuvor behandelt. Bei freiem Endschalter bleibt
nach der vierten Flanke mindestens Stufe 11. Bei Sperre setzt
`0x310f4` die Stufe auf 15. Auch im zweiten Fall ist der nächste
Termin frühestens −7.180 + 17 × 3.001 = **+43.837**. Eine spätere
Freigabe verkürzt diesen Mindestabstand nicht.

Bis +32.999 gilt bei weiterem Leerlauf das [alte Raster](wait_rxepoch.md).
Danach kann der Leerlauf bei +32.999 den ersten Rest erzeugen.
Seine Z-Probe liegt spätestens bei +34.156. Bis zur abschließenden
Probe reichen 937 eigene Takte, dazu 214 Vordergrund, elf Dienste zu
82 einschließlich Überhang und 133 für die Anhebung. Der vorherige
COMPB ist [bereits erledigt](wait_rxpair.md). Der Rest beginnt
somit spätestens bei +35.185 und endet selbst mit einem COMPB zu
493 vor s. Der nächste reguläre Vergleich liegt bei mindestens
+36.000. Ohne Teilung bleibt es bei genau +36.000.

Für die Übernahme des provisorischen TOP 61.000 gelten die
[Eintritts- und Rückkehrgrenzen](wait_rxorigin.md). Einschließlich
Überhang sind 214 + 493 + 202 = 909 Takte ausreichend. Zwei kurze
Abstände sind gesondert zu prüfen.

* Eine Entnahme des Warteeintrags vor der Z-Fälligkeit kann eine
  Fortsetzung ab +34.835 ansetzen. Bis zur letzten Probe der Entnahme
  vergehen im verknüpften Graphen mindestens 512 eigene Takte.
  Der Abstand beträgt daher mindestens 512 + 128.
* Zwischen dem kurzen Leerlaufrest und dem regulären Vergleich
  liegen mindestens 36.000 − 35.185 = 815 Takte.

Bis vor +36.177 ist in beiden kurzen Fällen kein Timer0-Überhang
möglich. Es genügen 214 + 82 + 202 = 498 Takte. Beginnt das neue
Flag erst ab +36.177, beträgt der Abstand mindestens
36.177 − 35.185 = 992. Die übrigen Abstände betragen mindestens
1.835. Die letzten 115 Takte ab der Probe enthalten keine Öffnung.
Die endgültige Übernahme mit Zuschlag 128 bzw. 160 bleibt vor
dem nächsten Vergleich. Damit bleibt die Z-Uhr eindeutig.

## Die Queue und der alte Timer1

Ein erfolgloser Zugriff belässt den Warteeintrag im Ring. Nach
der Entnahme läuft der [lange Auftrag](wait_rxascii.md) über
+41.599 hinaus. Jede weitere Leerlaufentscheidung setzt daher
ausschließlich frühere Leerlaufentscheidungen voraus.

Eine bis +34.866 fällige Entnahme ist spätestens bei +38.734
erledigt. Ab Flag zählen 1.356 eigene Takte, 214 Vordergrund,
ein Überhang und 17 Einschübe zu je 82. Für die früheren COMPB
im jeweiligen Abschnitt abzüglich 1.919 Takten kommen je 493 − 82
hinzu. Der Prüfer trennt bei +30.000. Eine bei s laufende Entnahme
hat daher bereits die Z-Fälligkeit erreicht. Ebenso muss eine
Fortsetzung des langen Auftrags den gewählten Z-Termin erreicht haben.
Beide Wege lassen bis +41.599 keinen frischen Timer1 zu.

Beim Leerlauf ab +39.001 liegt der nächste reguläre Vergleich
frühestens bei +42.002. Beim Prüfen des Folgetermins entfällt
`0x31090`, weil die Mindestzeit positiv und der nächste Schritt noch
nicht fällig ist. Die beiden Abfragen bei `0xe858` und `0xe862`
sehen kein weiteres Flag. So sinkt die Restzeit ohne weitere Öffnung
von 601 auf 592.

| Laufender Timer1 | Bis RETI ohne / mit einer Belegung | Alter bis UDR höchstens |
|---|---:|---:|
| Leerlauf ab +39.001 | 592 / 593 | 1.276 |
| Warteeintrag bleibt, frischer Aufruf erlaubt | 294 / 295 | 1.181 |
| Warteeintrag scheidet aus | 552 / 557 | 1.239 |
| Fortsetzung des langen Auftrags | 497 / 498 | 1.181 |

Bis zur Auswahl im alten Timer1 genügen stets 434 eigene Takte.
Bei Rückkehr zählen 210 Vordergrundtakte bzw. 208 bei schon
belegter Öffnung. Ein frischer Aufruf kostet bis zur Auswahl
höchstens 203. In jeder Zeile zählen zusätzlich 73 für UART-Überhang,
368 für B25473 und 33 bis UDR.

## Wenn noch der erste reguläre Leerlauf ab +36.000 läuft

Hier bleibt ein frischer Timer1 erlaubt. Vom regulären Flag bis
RETI zählen bis zu 1.232 eigene Takte, 214 Vordergrund und elf
Dienste zu 82. Für B25472 kommen einmal 411 hinzu. Bis UDR
genügen weitere 210 + 368 + 203 + 33. Bei unverändertem Termin
ergibt das **+39.573** und damit sogar ein Ende vor s.

Bei Anhebung nach dem kurzen Leerlaufrest beginnt die Rechnung
spätestens bei +35.185. Für diesen Rest kommen bis zur Anhebung
1.038 + 214 + 11 × 82 + 133 hinzu. Danach ist die Z-Fälligkeit
behandelt. Der folgende Leerlauf kostet ohne fällige Korrektur
höchstens 1.052 eigene Takte. Beide Aufrufe teilen sich den
einmaligen Zuschlag für B25472. Ein etwaiger UART-Überhang bei s
ist bereits in den Öffnungen enthalten. So ist UDR spätestens bei
**+40.865** gelesen, vor der früheren Frist +40.959.

## Wiederholung

Wie bei [wait_rxpair](wait_rxpair.md) mit aktiven Assertions,
vorher die Z-Phase prüfen. Die [Tests](wait_rxframe_test.py)
verwerfen fehlende Zeitgutschriften und die alten Dienstkosten.

```sh
python3 -B -m unittest joint.wait_rxframe_test
python3 -B joint/wait_rxframe.py "$SOURCE" "$ZIP2995" "$RUN" | sha256sum
```

SHA-256 der Ergebniszeile einschließlich LF
`fb1e6014701a41db2bb8cac72f2b3924ba134da7afa0b05d3153f07f6e636ac9`. Keine allgemeine Transport- oder Hardwarefreigabe.
