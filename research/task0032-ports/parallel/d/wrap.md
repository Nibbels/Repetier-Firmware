# Timer0, ADC und Heizüberwachung beim Nachschub

Für RF2000-X44 Solo auf `c48c392c0f0d8cd2fa074e57079126c48d5ed70c`
reichen unter den folgenden Bedingungen **14.779 CPU-Takte vom
Timer0-Umschlag bis zur Quittung**. Das lässt 1.605 Takte bis zum
nächsten Umschlag. Der Nachweis hängt weder von der Nummer eines
Pakets noch von einer leeren Queue ab. Er gilt auch über die erste
Empfangslücke hinaus. Er sagt nichts darüber aus, ob der UART
seinerseits jedes Byte rechtzeitig liest.

## Verknüpfte Zeitrechnung

Der [Graphprüfer](wrap_graph.py) benutzt die Prüfer von
`da1be9862c0d32691a700fae8f18ca82482cea24` am aktuellen Arduino-Archiv
#3000. Für Native #1436 kontrolliert [der Bildvergleich](wrap.py)
beide Originalarchive, ELF, HEX und die aufgelösten Ziele aller
Vektoren, des Konstruktors und der 269 Tabelleneinträge. Die
421 + 1 + 108 abweichenden Bytes ändern weder Ziel noch Zahl der
Sprünge. Der Lauf über die 107.545 Vordergrund- und 38.254
Timer1-Zustände erfolgt auf #3000. Die Übertragung betrifft diese
Zeitgrenzen, keine Gleichheit beliebiger Druckverläufe.

Es gelten die [Grundannahmen](../../solo_timer_carry.md),
[Sperrpfade](../../solo_timer_fences.md) und
[Aufteilung langer E-Intervalle](../../solo_timer_chunks.md).
Insbesondere intakte Objekt-, Stack- und Registerzugriffe, Timer0
durchgehend normal /64, reguläres OCR0B-Raster ab Initialisierung,
Timer1 CTC ohne Vorteiler mit Selbstsperre, nur die geprüften Vektoren,
wirksame E-Intervalle ab 30 Timer0-Ticks und nur rechtmäßig entstandene
Restwartezeiten. Kein Reset oder Abschalten der Uhren. Beim Einstieg
mitten im Druck muss die gültige Vorgeschichte bestehen.

| Ereignis ab sichtbarem COMPB-Flag | Obergrenze |
|---|---:|
| Auswahl von COMPB | 3.834 |
| OCR0B fortgeschaltet | 3.946 < 4.032 |
| RETI ohne ADC-Veröffentlichung | 4.524 |
| RETI auch mit Veröffentlichung | 5.236 |

Die Rechnung addiert in **jedem** Zweig den vollen Zielpräfix von
112 Takten. Daher darf die Auswahlrechnung diesen Posten weglassen.
Von der Auswahl bis RETI kosten die Pfade höchstens 690 bzw. 1.402,
einschließlich Eintritt. Ein noch laufender Vorgänger und die erste
neue E-Freigabe sind in der Auswahlrechnung enthalten. Die Flags entstehen
im Abstand von 4.096 Takten. Eine einzelne Ausführung darf
über das folgende Flag hinausreichen.

## Engere Überlaufgrenze bei I = 36

[Die neue Rechnung](wrap_window.py) setzt reguläre Timer1-Aufrufe ohne mechanische Sperre,
durchgehend I = 36 und keinen kurzen geerbten Rest voraus. Das muss
auch für den vorigen COMPB (B) gelten. Der alte Timer1 darf eine
Z-Korrektur bearbeiten, zurückkehren oder die ganze Zeit aktiv bleiben.
A bezeichnet COMPA. Ein laufender niedrigerer Dienst wie RX oder TX
kostet bis 111. Bei wartendem Überlauf kann kein weiterer starten.

* Beim Umschlag ist das vorige B-Flag 4.032 Takte alt. Der
  [reguläre Auswahlpreis](../../solo_timer_bypass.md) beträgt höchstens
  3.708 − 112 = 3.596. Ein noch laufender B hat also schon 436 Takte
  verbraucht. Ein anderer nicht verschachtelbarer Dienst kann dann
  nicht zugleich laufen. Unter höchstens vier aufeinanderfolgenden B
  gibt es maximal eine Veröffentlichung.
* Bis ausschließlich H = 64 + b × 4.096 kommen höchstens b neue B.
  Der erste noch nicht zugelassene B markiert das Ende des Fensters.
  Bei b = 2 oder 3 kann nur ein neuer Timer1 alle drei ersten
  Öffnungen passieren. Er braucht mindestens zwei B, da A, B, A
  höchstens 236 + 1.402 + 2 < 2.470 Takte zwischen beiden A ließe.
  Die Eigenzeiten der neuen A nach jeder erneuten Freigabe sind in
  den Pfadkosten enthalten.
* Bei einem Durchgang und a = 1 + ⌊(H + 262) / 2.470⌋ autonomen A
  bleiben für das alte Endstück und den neuen Timer1 **zusammen**
  höchstens 1 + (a + 1 + 1 + 2) + b offene Befehle. Die Klammer
  umfasst neben a je eine Freigabe im Endstück und im neuen Durchgang
  sowie zwei im Vordergrund. Nach dem möglichen ersten angeschnittenen
  Befehl ist jeweils eine Rückkehr in Timer1 nötig. Der Prüfer maximiert
  über alle Aufteilungen mit mindestens drei Öffnungen im Durchgang.
  Für den Vordergrund gelten die [Rückkehrzahlen](../../solo_timer_bypass.md).
  Es bleiben 64 Takte für Sichtbarkeit, zehn bis Quittung und sechs
  für einen angeschnittenen Befehl im Ansatz.

| B mit / ohne Veröffentlichung | H | Alter Timer1 bleibt | Rückkehr ohne Durchgang | Rückkehr mit Durchgang |
|---|---:|---:|---:|---:|
| 1.402 / 690 | 12.352 | 6.559 | 8.198 | 10.076 |
| 850 / 467 | 8.256 | 4.475 | 6.107 | 7.982 |

Jede Zeile schließt sich strikt vor H. Die zweite setzt für alle
betroffenen B die [warmen PWM-Kosten](../../joint/pwmprice.md)
und [Kosten ohne Veröffentlichung](../../solo_adc_wrap.md) voraus,
insbesondere freie Tasten, X24 aus, normale ADC-Kanäle und den
Timer3-Vorlauf. Die Preise sind hier Eingangsbedingungen. Bei jeweils
einem B weniger reicht die entsprechende Rechnung nicht mehr.
Das ist kein beobachteter Fristfehler.

## ADC und Heizfreigabe

Hier genügt wieder die breite Rechnung mit 5.236 Takten bis RETI.
Der warme Wandler brauche [höchstens 14 × 128 Takte](../../solo_steady_timer0.md)
nach dem Neustart. Dann gilt 5.236 + 1.792 < 2 × 4.096. Nach einer
erfolgreichen Probe ist spätestens die übernächste erfolgreich.
Das erlaubt einzelne Aussetzer. Der Abstand von zwei
Veröffentlichungen ist bei 32 Proben höchstens 64 × 4.096 + 5.236 =
267.380 Takte, für denselben Kanal bei drei Kanälen höchstens 791.668.
Es zählt nur eine Randverzögerung, da die B-Flags ihr Raster behalten.

Der Heizstempel stammt aus dem **Beginn** der Charge, also der
vorigen Veröffentlichung. Bei durchgehendem Betrieb nach dem
Einlaufen ist er am Lesen der jüngsten abgeschlossenen Charge
höchstens vier Chargen alt, also 1.053.812 Takte. Für alle 256
Timer3-Phasen bleiben bis zur Altersprüfung beim Verbrauch mindestens
546.188 Takte. Das betrifft nur die Altersgrenze von 6.250 Ticks.
Benötigt werden weiterhin eine gültige unbenutzte Reservierung,
korrekte Überlaufzuordnung, plausible Werte, keine Widerrufe und
die gesonderten Temperatur- und Freigabeprüfungen.

## Abgelaufene Freigabe

Es gelten die P0-Annahmen aus `a73-linked.json` von #3000 und
zusätzlich die Timer0-Bedingungen bis zur Abschaltung. Bei Timer3
muss der aktive Vergleich bis zur Bearbeitung anstehen. Bei Timer5
bleibt die Überwachung aktiv und das abgelaufene Fortschrittsrecht
gesperrt. Zeitnull ist jeweils die Vergleichsgleichheit. Wir benutzen
das **erste strikt spätere** relevante B-Flag nach Sichtbarkeit.
Dies deckt den Gleichstand mit einem bereits laufenden Dienst ab.

* B prüft bei `0xded8` auch den Ablauf von Timer3. Einschließlich
  Eintritt bleiben ab B-Auswahl höchstens 95 Takte bis PB4 und PE2
  low. Insgesamt genügen 256 + 4.096 + 3.834 + 95 = **8.281**.
  Die bisherige A73-Grenze von 22.357 mit schwächeren Voraussetzungen
  bleibt bestehen.
* Timer5 wird bei jedem Heizrahmen vor dem Setzen der Ausgänge geprüft.
  Der gerade Zähler steigt je B um zwei. Spätestens nach 128 B ist
  die alte Phase null. Der Pfad über `0xdf2e` ruft bei Ablauf
  `0xdb4e` auf und löscht beide Ausgänge auch bei maximalem Tastgrad.
  Ein Heizrahmen kostet höchstens 1.321 Takte. Insgesamt genügen
  256 + 128 × 4.096 + 3.834 + 1.321 = **529.699**.

Bei durchgehend gültigem Fortschritt und regulärer WDI-Umschaltung
liegen zwei fallende Flanken höchstens 125 × 4.096 + 5.236 =
517.236 Takte auseinander. Zwischen zwei Veröffentlichungen des
Temperaturticks genügen 391 × 4.096 + 5.236 = 1.606.772 Takte.
Das garantiert kein Abholen des Flags, keine vollständige
Temperaturregelung und keine Erneuerung aller Freigaben innerhalb
der Frist. Die tatsächliche Vordergrundarbeit bleibt für A zu zeigen.
Alle Angaben betreffen die Software. Keine Hardwareabnahme.

## Nachprüfung

Ab `research/task0032-ports` mit aktiven Assertions, Python ≥ 3.11
und NetworkX 3.4.2 erhält `parallel.d.wrap_graph` den Quellordner
`c48c392c` und die Originalarchive #3000, #1436 in dieser Reihenfolge.
Die sechs Kurven ergeben zusammen SHA-256
`6bfa6337e05df790ea17b121fdffdb6fb0d751be2c17bb25de2cd2cab18f2177`.
`parallel.d.wrap` benötigt nur die beiden Archive und verwendet
3.946 und 14.779 aus dem Graphlauf. SHA-256 seiner sortierten
JSON-Zeile mit LF ist
`1574aa8e3b99abbe0af1c4a19b84fb88c0d5be66ed0aaa15191b922a4f970776`.
Die neun Tests in `parallel.d.wrap_test` und
`parallel.d.wrap_window_test` prüfen unter anderem Gleichstand,
ADC-Aussetzer, Haltezeit und Aufteilungen der offenen Befehle.
