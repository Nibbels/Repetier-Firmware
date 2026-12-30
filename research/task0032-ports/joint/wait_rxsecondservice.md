# X44 · Zwei E-Impulse nach der Freigabe bei X351

**Vor dem Flag von X362 sind beide E-Impulse ausgegeben und COMPA
ist wieder gesperrt.** Ab der TCNT0-Lesung beim zweiten Buchen
reichen einschließlich des letzten RETI 18.704 Takte. Bis zum Flag
von X362 vergehen mindestens 19.499 Takte. Das ist eine relative
Grenze in N15. Die Lage zu einem bestimmten Byte von N45 ist offen.

## Voraussetzungen

Der [Prüfer](wait_rxsecondservice.py) verbindet auf Arduino #2995 den
[aktiven X-Pfad](wait_rxfirstx.md) und die [zweite E-Buchung](wait_rxsecondx.md)
bis X487 mit dem [Vordergrund bei belegtem Ring](wait_rxmotionfg.md).
Er lässt Temperaturdienste nach B27370 zu. C ist 120.474.342.
Der [Empfangsnachweis bis N44](wait_rxnextspan.md) endet früher.

Erforderlich sind die dortigen normalen Betriebsbedingungen, intakte
Objekte, Register und Stapel, korrekte Befehlszustellung, mindestens
640 Takte Byteabstand und kein Fehler, Stopp, Drain, E-Verbot oder
Eingriff von außen. Weiterhin freie X-Fahrt von N15, [neutrale
Skala](wait_rxfirstscale.md), [ausgeglichenes Z](wait_rxwakez.md)
und gültige [E-Ausgabe](wait_rxfirste.md) mit Intervall 36.
Keine zusätzliche Freigabe im Vordergrund. Für die
[Dienstgrenzen](wait_activequota.md) müssen die Heizfreigaben wirksam
bleiben und die freigegebenen Heizvergleiche dürfen bei der
COMPA-Probe nicht fällig sein. Das folgt nicht allein aus TOV3.

## Antwortzeiten ab sichtbarem, freigegebenem Flag

Vor dem nächsten Timer3-Umlauf bei 127.771.904 bleibt TOV3 nach
der geprüften Quittierung frei. Damit kostet ein einzelner COMPB
höchstens 822 Takte. Die Beträge 839 und 707,5 der
[Anzahlrechnung](wait_activequota.md) sind Durchschnittsgrenzen je
zugelassenem Platz und werden für diesen Einzelpreis nicht verwendet.

Mit beiden Timer1-Varianten und beiden Wegen zur Freigabe kosten
null bis zwei verdrängte Stellen höchstens 777, 779 und 887 eigene
Takte. Das umfasst einen schon laufenden Timer1 bis RETI,
den Vordergrund einschließlich des Pflichtbefehls und die erneute
Auswahl eines Timer1. Die Vordergrundanteile dürfen 392, 394 und
502 Takte erreichen.

| Dienst | Rechnung | Grenze |
|---|---|---:|
| COMPA bis zur Auswahl | 822 + 777 | 1.599 |
| COMPB bis RETI | 85 + 779 + 231 + 822 | 1.917 |
| Überlauf bis RETI | 84 + 887 + 231 + 822 + 85 | 2.109 |

Ein laufender Überlauf darf den COMPB um alle 85 Takte verzögern.
Beim Überlauf selbst zählt die Rechnung einen ganzen COMPB. Es
genügt dafür ein einziger, denn 1.917 + 2.109 = 4.026 bleibt
unter 4.096. Auch bei angeschnittenem COMPA bleiben 2.109 + 231
unter 2.470. Es gibt nur eine Freigabe. Damit gilt der Mindestabstand
zwischen Auswahlen ohne Neustart. Diese Argumente gelten bis zum
ersten möglichen Verstoß und erhalten Raster und warme ADC-Probe.

## Timer1 bis X487

Die Auswahl benötigt höchstens 822 + 392 + 6 = 1.220 Takte.
Nach weiteren 163 ist TOP 61.000 wirksam. Alle vorherigen TOP
liegen über 1.600. Für die Laufzeit ab Auswahl werden stets 2.142
eigene Takte angesetzt, auch bei den kürzeren Folgeschritten.

* Bis X350 fehlen COMPA und weitere Buchungen nach dem ersten Schritt.
  In 7.400 Takten reichen 15 RX, 15 TX, drei COMPB und zwei
  Überläufe. Das ergibt 7.056 Takte einschließlich RETI.
* Ab X351 genügen in 9.800 Takten 19 RX, 19 TX, vier COMPB,
  zwei Überläufe und fünf COMPA einschließlich einer möglichen
  Freigabe. Mit dem Summenpreis der COMPB sind das 9.451 Takte.

Beide Rechnungen belasten auch angeschnittene Dienste in voller
Länge. Anker plus Abstand und die spätere Zählerprobe samt Zuschlag
bleiben unter 32.768. Der Rest nach der Probe passt in den Aufschlag.
Somit gelten die [Zählerbedingungen](wait_rxfirstx.md) induktiv
ab dem ersten Flag. Als obere Grenze je Folgeabstand werden Auswahl,
Laufzeit, nominelle Periode und zusätzlich 165 Takte addiert.
Selbst die grobe Obergrenze des nächsten Flags nach X487 ist
+6.392.054, vor dem Timer3-Umlauf bei +7.297.562.

## Zeitpunkt der Pulse

Die [Zählerprobe](wait_rxfirste.md) erfolgt am Ende des IN.
Auswahl frühestens nach Freigabe und Flag, spätestens 1.599 Takte
nach dem späteren Ereignis. Eine spätere Auswahl verschiebt den
folgenden Vergleich bei festem Abstand nur nach hinten oder lässt ihn
unverändert. Für eine obere Grenze darf somit jede einzelne Auswahl
die volle Verzögerung erhalten. Alle 256 alten Differenzen fallen
in drei Klassen. Jede wird über alle 64 Ticklagen ausgewertet.

| Wirksamer Abstand | Erster Puls spätestens | Zweiter Puls spätestens | Sperrdienst beendet spätestens |
|---|---:|---:|---:|
| 0, alter Wert | 10.290 | 14.450 | 18.640 |
| 1, alter Wert | 10.354 | 14.514 | 18.704 |
| 37, neuer Wert | 8.562 | 12.722 | 16.912 |

Bei Abstand null wäre schon die erste Öffnung ausreichend. Auch
hier ist die volle Verzögerung eingerechnet. Die Gegenrechnung
läuft die Timer-Ticks einzeln ab. Für die Gegenrichtung setzen
wir von der Zählerprobe bis zum Anker null Takte an. Danach zählen
die Periode von X351 und ab X352 jeweils frühester Anker plus
Periode. Nach vier Takten Abschlag je Vergleich ergibt sich die
Untergrenze 19.499 für X362. Die nächste Buchung liegt erst bei X702.

Die absolute Grenze für X351 bleibt breit, von +1.984.401 bis
+4.748.624. Daraus folgt weder eine Reihenfolge zu N45 noch eine
neue UART-Frist. Keine Freigabe am Gerät.

Ab `research/task0032-ports` mit aktiven Assertions, der letzten
JSON-Zeile von `wait_activequota.py` und sechs markierten Zeilen
einschließlich LF.

```sh
python3 -B -m unittest joint.wait_rxsecondservice_test joint.wait_rxsecondx_test joint.wait_rxfirste_test joint.wait_activequota_test
python3 -B joint/wait_rxsecondservice.py "$QUOTA" "$NEXTSPAN" "$ENGAGE" "$FIRSTE" "$FIRSTX" "$SECONDX" "$MOTIONFG" | sha256sum
```

SHA-256 der Ergebniszeile samt LF
`16814d3874d6be50d912aef0e0298903deba741055b597bc38b03df4dbcf67f8`.
