# X44 · Welche Timer1-Aufrufe dem Treffer bei +40 vorausgehen können

**Der Zeitpunkt −2.961 des vorigen regulären Wartevergleichs lässt
sich aus dem Heizaufruf herleiten.** Für den Ausschluss der
untersuchten E-Folge braucht man weder einen vorgegebenen Treffer
bei −5.962 noch leere Timer0-Flags bei −2.961. Der Fall ohne
regulären Wartevergleich scheidet gesondert aus.

## Ausgangspunkt

Es gelten die [Bedingungen am stehenden X-Ende](wait_settle.md) für
zwei oder drei offene Rückschritte bei Freigabe und die [Dienst-,
Queue- und Z-Bedingungen](wait_junction.md) einschließlich intakter
CTC-Zeitbasis. Der gesuchte Rückpuls **nach der Freigabe** muss bei
−1.785 bis −1.720 gewählt werden und ein weiterer Rückpuls muss
anschließend noch möglich sein. Die Sequenz bleibt autonom. Bei
null ruft der Vordergrund die Heizfunktion auf. Nach 40 eigenen
Takten ohne Unterbrechung trifft Timer1 frisch vor der CLI ein.
Der spätere Z-Puls ist für die betrachtete TX-Auswahl bis +797 nötig.

Geändert werden die Voraussetzungen an den früheren Treffern.
Bis zum Eintritt bei +40 sind die [sechs regulären Wartewege](wait_pulse.md)
und ihre [aufgeteilten Termine](wait_debt.md) zugelassen.
Ein Warteaufruf bei −2.961, dessen Motorzustand, die Zahl der Aufrufe
und eine bestimmte anfängliche Belegung der Timer0-Dienste werden
nicht vorgegeben. Auch bei einer laufenden UART-Bedienung bis 84
Takte gelten die folgenden Zeitgrenzen. Die beiden späten PWM-Dienste
sind wie bisher im Vorlauf vor null enthalten.

## Der letzte Timer1 beendet die X-Fahrt

Liegt zwischen Freigabe und +40 kein weiterer Timer1, kann auf eine
Richtungswahl kein Puls mehr vor +40 folgen. Bis zum Treffer bleiben
nach der [groben Rechnung](wait_close.md) höchstens 2.629 Takte.
Der nächste E-Dienst braucht mindestens 2.744.

Bei passender Richtung gibt es nur zwei offene Rückschritte. Der
Zielpuls wäre die erste Auswahl nach der Freigabe. Bei Auswahl nach
der Rückkehr aus X bleiben höchstens 610 Takte bis zum Treffer.
Bei Auswahl innerhalb von X ist der Überlauf bereits zu alt,
ebenso das B bei −5.376. Ab Zielpuls passt nur das B bei −1.280.
Die [Zählung der seriellen Dienste](wait_close.md) wird mit dem
vollen Puls anstelle der Richtungswahl wiederholt.

* Mit fünf RX und drei TX liegt die letzte Öffnung spätestens bei
  231 + 36 + 423 + 5 × 82 + 3 × 84 = **1.352**.
* Der sechste RX benötigt mindestens 608 + 2 × 640 = 1.888
  Takte. Der vierte TX benötigt mindestens 231 + 2 × 640 = 1.511.
* Bis zum Treffer verbleiben somit höchstens
  1.352 − 36 + 207 + 163 = **1.686**. Der gesuchte Puls müsste
  wenigstens 40 + 1.720 = **1.760** Takte davor liegen.

## Der letzte Timer1 bedient die Z-Korrektur

Ein reiner Zwischenaufruf direkt vor +40 gäbe die Z-Flanke aus.
Die Gutschrift beim nächsten Treffer betrüge [höchstens 1.853](wait_debt.md).
Mit höchstens 761 weiteren Takten bis zur Z-Probe ist keine neue
Flanke möglich.

Ein regulärer Warteaufruf direkt vor +40 muss den Sollwert 3.000
vollständig bezahlt haben, sonst wäre bei +40 noch ein Rest offen.
Ein größerer TOP wäre ausschließlich durch die Anhebung um 128
erklärbar. Von der letzten Probe bis RETI sind es auf allen
sechs Wegen **112 eigene Takte ohne Einschub**. Der nächste Treffer
läge dann höchstens 128 + 1 + 4 − 112 = **21 Takte** nach RETI.
Die Rückkehr wäre frühestens bei +19. Da der Aufruf selbst mindestens
888 Takte dauert, könnte der Vordergrund bei null die Heizfunktion
nicht betreten.

Damit gilt zwingend TOP = 3.000 und der vorige reguläre Treffer
liegt bei **40 − 3.001 = −2.961**. Eine Z-Flanke dort ließe selbst
ohne Abzug des Flankenzeitstempels nur 3.001 + 761 Takte bis zur
nächsten Z-Probe. Erforderlich sind mindestens 6.002. Somit bleiben
die vier Wege ohne Flanke, einschließlich Einschalten und Aufwachen.

## Welche E-Uhr bis zum letzten Treffer passt

Ein bei −2.961 noch laufendes A würde die nächste Auswahl bis
mindestens −2.961 + 2.321 = −640 verzögern. Auch ein weiteres A
zwischen diesem Treffer und dem Zielpuls scheidet durch den
[Mindestabstand](../advance/spacing.md) aus.

Das Pulsflag muss später als −2.560 eintreffen. Das ist der letzte
64er-Punkt vor Treffer +430. Alle vier verbleibenden Wege haben
mindestens bis +430 eine Öffnung. Ein früheres Flag gewänne zu früh.

| Lage des Flags | Späteste Auswahl |
|---|---:|
| Bereits an der ersten Stelle fällig | −2.961 + 423 + 381 + 168 = −1.989 |
| Während eines alten B oder Überlaufs an einer Öffnung | −2.560 + 423 + 1 + 1 = −2.135 |
| Während eines seriellen Dienstes oder einer inneren Lücke | −2.560 + 84 + 416 + 1 = −2.059 |

Das nächste neue B liegt bei −1.280, der nächste Überlauf bei
+2.752. Ein altes B und ein alter Überlauf müssen vor einem noch
nicht fälligen A spätestens die ersten beiden Stellen belegen.
Die ersten drei liegen je einen eigenen Takt auseinander.
Ein angeschnittener Dienst vor der ersten Stelle ist bereits in
der ersten Zeile enthalten. Ohne vorausgehendes A wäre das
frische Flag aus dem X-Abschluss bereits bei dessen Rückkehr fällig.

Damit bleiben genau die dreizehn Zeitpunkte von −2.496 bis −1.728
in 64er-Schritten als notwendiges Fenster. Die [Rückrechnung](wait_release.md)
ergibt D bei −5.321 bis −4.488 oder P bei −5.113 bis −4.280 mit
D spätestens bei −7.048. Das sind die drei Dienstfolgen für den
Einstieg 16. Ein eigener Einstieg 15 wird hier nicht gebraucht.

## Kürzester zulässiger Schlussweg

Die [Rechnung über frühere Aufrufe](wait_junction.md) gilt auch
mit nur 888 statt 1.038 eigenen Takten beim letzten Wartevergleich.

* Bei einem vorherigen regulären Aufruf endet die lange Lücke bis
  −6.220 − 888 = −7.108, vor dem frühesten möglichen −6.848.
  Beim Aufwachen mit Puls bleiben höchstens 3.337, mit den beiden
  PWM-Diensten 2.873 eigene Vordergrundtakte. Damit gelten weiterhin
  die Grenzen 31 und 15 des Reglerendes.
* Bei mindestens zwei früheren regulären Aufrufen stehen nach der
  langen Lücke vor dem ersten Aufruf neben drei Warteaufrufen noch
  beide Pulse aus. Die Lücke endet bis −6.220 − 3 × 888 − 2 × 231
  = −9.346. Daraus folgt für diesen Zweig P spätestens bei −5.329.
  Die Gesamtgrenze bleibt −5.208.

Die kleinste Reserve im Vergleich mit der Richtungswahl bleibt
37 Takte. Die Rechnung entscheidet nur die angegebene Folge.
Eine andere Lage des Heizaufrufs zum Treffer, zusätzliche
E-Buchungen und andere Bewegungsbesitzer bleiben offen.

## Nachprüfung

Der [Prüfer](wait_anchor.py) verwendet die vierfach verifizierten
Eingangsgrößen. Die [Tests](wait_anchor_test.py) prüfen das Zählen
der Dienste, die volle Anhebungsspanne, alle Öffnungsgruppen und
die rückwärts berechneten Zeitfenster. Mit aktiven Assertions ab
research/task0032-ports ausführen.

```sh
python3 -B -m unittest joint.wait_anchor_test
python3 -B joint/wait_anchor.py
```

SHA-256 der sortierten JSON-Zeile mit LF ist
`ed84c705846e2d04a7b9f315e6143caa49c21840dcc032ed45f9c01f3bd31cb7`.

`conditional=True`, `runHistory=False`, `physicalAcceptance=False`,
`releaseProof=False`.
