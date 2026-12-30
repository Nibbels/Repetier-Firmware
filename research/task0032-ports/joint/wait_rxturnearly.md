# X44 · Frühe Extruderimpulse bei N118 und N119

**Bei N118 reichen 1.188 Takte bis zur ersten Lesung.
Bei N119 reichen 1.250.** Beide Aussagen gelten unter den
geprüften Eintrittsbedingungen von Arduino #2995. Der erste
Timer1 nach dem jeweiligen Eintritt bucht den einzigen positiven
Puls des Fensters. Der [Prüfer](wait_rxturnearly.py) leitet eine
obere Zeitgrenze für den Puls aus dem Flag dieses Timer1 ab.

| Ab erstem Byteende | N118 | N119 |
|---|---:|---:|
| Erstes Timer1-Flag | −1.755 | −2.352 |
| Schritt | X3526 | X3559 |
| Fremdarbeit UART einschließlich Rest | 647 | 565 |
| Fremdarbeit Timer0 vor dem Puls | 339 | 339 |
| Späteste Pulsauswahl | +426 | −253 |
| Frühestes OFF-Flag | +1.325 | +728 |
| Spätestes OFF-Flag | +3.042 | +2.363 |
| Spätestes OFF-RETI | +4.081 | +3.558 |

## Vom Timer1-Flag bis zur Auswahl des Pulses

Vor dem Flag ist kein alter Timer1 aktiv, COMPA ist aus und es gibt
keine offene RX-Anforderung. Der nächste Timer1-Termin liegt mehr als
2.250 Takte entfernt. In diesem Versuchshorizont rechnen wir mit

* 176 Takten im Vordergrund einschließlich sechs Takten am Rand,
* 581 eigenen Takten bis zur TCNT0-Probe, höchstens 192 bis zur
  Bereitschaft und 246 bis zur nächsten Öffnung im
  [Timer1 des Buchenden](wait_rxpostpulse.md),
* einem UART-Rest von 84 Takten am linken Rand,
* bis zu fünf weiteren [TX-Datendiensten](wait_rxbraketx.md)
  und einer Leerbehandlung mit 61 Takten,
* einem bzw. keinem ankommenden Byte und jeweils einem COMPB.

Sobald Timer1 ansteht, kann TX vor dessen Auswahl nicht neu
ausgewählt werden. Bis zum Puls kann kein Vordergrundproduzent
den Ring im laufenden Timer1 nachfüllen. Zwei Hardwareplätze und
⌊(2.250 + 84) / 640⌋ weitere Rahmen begrenzen die Datenzugriffe.
Das Ergebnis von 2.181 bzw. 2.099 Takten bleibt strikt unter
2.250. Die [64 Phasen ab Pulsauswahl](wait_rxleveltail.md)
ergeben 2.553 bis 2.616 Takte bis zum Abschaltflag.

## Gemeinsame Wartezeit

Bei N118 können OFF, B29604 und O8030 ab Byteende +3.200
zusammentreffen. Falls OFF dort noch wartet oder läuft, ist die
Wartezeit vom OFF-Flag bis zur RX-Auswahl ununterbrochen.
Der Prüfer nimmt den frühesten Flagtermin für mögliche ältere
Dienste und den spätesten für die bereits verstrichene Zeit.
Der vorige COMPB ist beim frühesten OFF erledigt. Von der
groben Schranke 1.346 dürfen daher mindestens 158 Takte abgezogen
werden. Ohne OFF genügen 1.025. Bei +3.840 wird auch der Fall
ohne OFF mitgerechnet. Für spätere Byteenden ist OFF erledigt.

Bei N119 liegt das Ende von OFF vor dem frühesten Wartebeginn
mit B29632 und O8037. Der Puls selbst ist schon vor dem ersten
Byteende beendet. In der teuren Klasse bleiben 84 + 558 + 575 + 33
Takte. Folgelesungen verwenden jeweils die eigenen Fristen und
Öffnungskosten. Die Rechnung setzt die [Bewegungspfade](wait_rxturnx.md),
den [Kalender](wait_rxturngrid.md) und die enge Vordergrundkurve
voraus. Sie erteilt keine Hardwarefreigabe.

`python3 -B -m unittest joint.wait_rxturnearly_test` prüft unter
anderem die strikte Arbeitsgrenze, das vorherige B und die letzte
zulässige OFF-Zeit. Der gemeinsame Paketprüfer ruft die Funktionen
mit den gebundenen Daten auf.

## Erweiterung ab N127

Für ein späteres erstes Timer1-Flag oder ein älteres B bzw. O
nimmt `prefix` den vollständigen Kalender ab dem leeren Eintritt
und sämtliche RX-Ankünfte vom ersten Byteende bis zum Ende des
Versuchshorizonts. B und O vor dem Timer1-Flag gehen damit sogar
dann voll ein, wenn sie bis zum Flag erledigt sein könnten.
Der UART-Rest bleibt zusätzlich erhalten. Auch wenn der gewählte
Horizont über den frühesten OFF-Termin hinausreicht, endet die
Rechnung bei der Auswahl des Pulses. Sein eigenes Abschalten kann
diese Auswahl nicht verzögern. Für N118 und N119 bleiben die
Ergebnisse unverändert.
