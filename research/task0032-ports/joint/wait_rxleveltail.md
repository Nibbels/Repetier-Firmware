# X44 · Erste Lesung bei dreifacher Verdrängung in Timer1

**Für OFF, COMPB und Overflow zusammen genügen bis zur ersten
Lesung 1.238 Takte.** Gegen die Grenze 1.279 bleiben 41 Takte.
Das gilt für einen einzelnen positiven E-Puls mit anschließender
COMPA-Abschaltung (OFF) auf den [Timer1-Pfaden](wait_rxlevelx.md)
bei X1901 und X1993. Andere Kombinationen und Folgelesungen
brauchen ihre eigene Rechnung.

| Paket | Buchung | COMPB | Overflow | Voriges COMPB |
|---|---:|---:|---:|---:|
| N74 | X1901 | B28452 | O7742 | B28451 |
| N76 | X1993 | B28508 | O7756 | B28507 |

Der [Prüfer](wait_rxleveltail.py) bindet beide Paare an den
[Kalender](wait_rxpostgrid.md). COMPB und Overflow kosten hier
270 und 80 Takte, der direkte Vorgänger von COMPB höchstens 339.
Die volle Schranke für einen einzelnen Overflow bleibt 85. Aus
den uneingeschränkten Timer1-Preisen ergeben sich 894 Takte bis
zur A-Auswahl, 1.212 bis zur Rückkehr von B und 1.297 für O.
Diese Schranken setzen die neue Einschränkung für RX nicht voraus.

## Welche Kombination offen bleibt

Die [Aufteilung über drei Öffnungen](wait_rxrastergrid.md) liefert
560 eigene Takte, wenn mindestens eine Verdrängung noch im alten
Timer1 oder im Vordergrund eintritt. Auch ein bei Byteende bereits
angeschnittener OFF-, B- oder O-Dienst ist damit abgedeckt.
Ohne Einschränkung kosten drei Verdrängungen bis zu 734 Takte.
Mit 84 Takten für einen TX-Rest, 145 für OFF, 350 für B und O und
33 für die Lesung wären es 1.346.

Zu untersuchen bleibt der Fall, in dem RX bei der Rückkehr eines
alten Timer1 wartet, ein frischer Timer1 vor RX gewählt wird und
erst dort alle drei Dienste verdrängen. Sei P die Auswahl des
positiven Pulses, F die frische Timer1-Auswahl, t das Byteende
und L = F − P. Der [Puls](wait_rxpostpulse.md) liegt innerhalb
seines buchenden Timer1. Bis OFF kann kein weiterer Start erfolgen.
Die Queue bleibt belegt und die enge Vordergrundkurve gilt.

## Notwendige Abstände

* Die [TCNT0-Probe](wait_rxfirste.md) erfolgt 184 Takte nach P.
  Bei OCR0A-Abstand 37 liegt das OFF-Flag nach weiteren
  37 × 64 + 1 bis 37 × 64 + 64 Takten. Der Prüfer durchläuft
  alle 64 Phasen. Der Abstand zum Flag beträgt 2.553 bis 2.616.
* Die dritte Öffnung des frischen Timer1 braucht höchstens 172
  eigene Takte. Vor OFF dürfen schon beide anderen Dienste liegen.
  Also muss OFF spätestens bei F + 522 ausgewählt sein. Da OFF
  frühestens bei F gewählt wird, gilt **2.031 ≤ L ≤ 3.510**.
  F liegt höchstens 84 + 215 + 170 = 469 Takte nach t. Damit
  liegt P sicher vor t.
* Bei früherem OFF kann O noch bis F + 587 zur Auswahl kommen.
  B ist spätestens bei F + 172 + 145 + 80 = F + 397 fällig.
  Das O-Flag liegt 64 Takte vor dem B-Flag. Mit dem breiten
  [Vorlauf](wait_rxrastertail.md) reichen 3.510 + 587 + 1.917
  nicht für zwei B-Abstände und 3.510 + 587 + 2.109 nicht für
  einen O-Abstand. Zwischen P und F ist höchstens B unmittelbar
  vor dem Paar möglich.
* Bis zur Wahl des Vorgängers sind 1.212 − 339 = 873 Takte
  zulässig. Selbst mit dem weiteren Ansatz F + 522 für das
  spätere B-Flag muss L + 522 + 873 mindestens 4.096 sein.
  Ab L = 2.701 belastet der Prüfer jeden Fall mit allen 339 Takten.

## Welcher Timer1 kehrt zurück

Bei einer **späteren Rückkehr eines anderen Timer1** reicht für
den kurzen TOP-Zweig bei 0xe8f4 nach 0xe8f8 ein Rest von 107
Takten. Mit Vordergrund und vierter Öffnung des frischen Timer1
ergibt das 107 + 170 + 349 = 626. Auf dem langen Zweig bleiben
ab dem auslösenden Timer1-Flag mindestens 3.000 − 4 Takte bis F.
Das Flag kann erst nach dem buchenden Timer1 stehen. Es gelten
die [Bedingungen für den TOP-Wechsel](wait_rxcruisetimer.md)
mit weniger als 128 Takten vom letzten Abtasten bis RETI.
Nach dem Puls verbleiben dem Buchenden gemäß der
[Pulsprüfung](wait_rxpostpulse.md) mindestens 354 eigene Takte.
Damit wäre L mindestens 231 + 354 + 2.996 = 3.581.

Kehrt **der buchende Timer1 selbst** zurück, verbleiben ab F
höchstens 349 + 145 + 350 + 33 = 877 Takte bis zur Lesung.
Für eine Verletzung von 1.279 müsste F − t mindestens 403 sein.
Bei einer angenommenen Verletzung von 1.238 genügen bereits 362.
Für jede dieser beiden Annahmen mit Mindestabstand D prüft der
Rechner sämtliche 1.480 ganzzahligen L.

1. Ab P fallen 231 Takte für den Puls an, höchstens 833 eigene
   Takte ab der ersten Öffnung nach Freigabe und 170 für den
   Vordergrund. Zwischen RETI und F verdrängt kein Dienst.
2. Frühere RX-Auswahlen ab P müssen zu Byteenden ab P − 1.246
   gehören, solange noch keine frühere Frist verletzt ist.
   Bei 640 Takten Abstand sind das höchstens
   ⌊(L − D + 1.246) / 640⌋ Dienste zu je 82 Takten.
3. [TX](wait_rxbraketx.md) kann bis zur Rückkehr aus Timer1
   keinen Nachschub erhalten. Bei bereits wartendem RX kann
   danach kein TX mehr vor F gewählt werden. Zwei Hardwareplätze
   und ein möglicher Schreibzugriff bis 84 Takte über t hinaus
   ergeben höchstens 2 + ⌊(L − D + 84) / 640⌋ Dienste zu je
   84 Takten. Hinzu kommt einmal die Leerbehandlung mit 61 Takten.
4. Bei beiden Durchläufen ist der kleinste Abstand zur nötigen
   Arbeit 72 Takte. Bei L = 2.031 reichen vier RX, vier TX und
   die Leerbehandlung zusammen mit der festen Arbeit nur bis
   1.959. Der buchende Timer1 kann daher keine der beiden
   angenommenen Überschreitungen erzeugen.

Die zweite Prüfung erlaubt den engeren Preis 626 für genau die
erste Lesung mit OFF und dem Paar. Für Folgelesungen bleiben die
uneingeschränkten Preise erhalten. Die Zeitrechnung ist an die
jeweils geprüften Bewegungs- und Eingangsbedingungen gebunden.
Keine Hardwarefreigabe.

## Wiederholung

Der Prüfer benötigt die Ergebniszeilen `WAIT_RXPOSTGRID`,
`WAIT_RXBRAKETX` und `WAIT_RXLEVELX` samt LF in dieser Reihenfolge.
Die [Tests](wait_rxleveltail_test.py) schließen die Gleichheit
an der Arbeitsgrenze, beide UART-Sprünge, den frühesten
Vorgänger von B und die Grenze des langen TOP-Zweigs ein.
Aktive Assertions sind erforderlich.

SHA-256 von `WAIT_RXLEVELTAIL` einschließlich LF
`a3ffb9b2c990ca83d30057bf810cdc676e8593fc16e592e1d074d8c0ed882b15`.

## Feste Periode als zusätzliche Untergrenze

Wenn alle betrachteten Schritte dieselbe geprüfte Periode haben,
kann der Aufrufer sie über `period` mitgeben. Dann gilt für den
dazwischenliegenden Timer1 zusätzlich die
[Untergrenze aus Anker und Periode](wait_rxcruisetimer.md).
Bei 2.632 und einem kleinsten Anker von 572 sind es 3.200 Takte.
Der lange Zweig kann die Untergrenze der TOP-Aktualisierung
von 2.996 Takten ebenfalls nicht unterschreiten. Daher zählt das Maximum aus 2.996 und
3.200 Takten. Die Dauer ab P enthält davor weiterhin den Puls
und die minimale restliche Laufzeit seines Timer1. Die Anwendung
setzt die geprüfte TOP-Aktualisierung für sämtliche beteiligten
Schritte voraus. Die ursprüngliche Rechnung ohne diese Angabe
bleibt unverändert.
