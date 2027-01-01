# Vor dem Leerstand mit einem oder zwei alten E-Schritten

**Der erste A-Dienst ist bei der späteren TX-Auswahl bereits beendet.
Nach einer Richtungswahl können noch zwei physische Schritte fehlen.**
Die Auswahlstelle P ist der erste mögliche Eintritt nach der letzten
Vorhaltänderung, bei 0x312b6 im letzten stehenden G1. Der zweite
Schnitt S ist TX vor der CLI 0xec26 im späteren Leerlauf-Timer1.
Zeitangaben in CPU-Takten.

## Übergabe von B

[B auf 20310b09](https://github.com/Nibbels/Repetier-Firmware/blob/20310b09d9a870834a8edb6c036ad2b13067e141/research/task0032-ports/parallel/b/final_arm.md)
liefert für die frische Freigabe mit Restwort null beide folgenden
Eingänge und höchstens 159 Takte bis zum sichtbaren Flag ab P.
B setzt dafür die dortige Schlussrampe, insbesondere 26.508 Takte
ab vollständig veröffentlichter vorletzter Vorhaltänderung bis zur
letzten Achsflanke voraus. Die X44-ELFs von #3001 und #3002 sowie
von #1437 und #1438 sind jeweils bytegleich gemäß SHA-256. Der
[neue Prüfer](old_e.py) läuft auf #3002 und #1438. Die Übernahme
von B betrifft die lokale Buchung und den Flagabstand. Der konkrete
Vorlauf ist weiterhin Voraussetzung.

Die [letzte Entnahme](before_current.md) liefert S − P ≥ 503.
Das Flag bleibt gesetzt und A hat Vorrang vor TX. Sonst kein
Uhrenwechsel, keine Neubuchung, kein Eingriff in die Freigabe oder
Entleerung. Damit gilt 159 < 503 selbst bei verschobener Entnahme.
Hierfür muss **kein** gemessener A-Auswahlzeitpunkt aus der alten
Kontur übernommen werden.

* p = −1 und DIR rückwärts. Bei S ist der Rückschritt durch.
  Es bleibt höchstens ein leerer Vergleich.
* p = −2 und DIR vorwärts. Der erste Dienst hat DIR gewechselt.
  Waren seit P höchstens 1.672 Takte vergangen, kann der erste Puls
  vor der ersten RX-Auswahl nicht gewinnen. Zwei Pulse sind trotzdem
  noch offen. Das gemeinsame Fenster mit einem Puls weiter unten
  behandelt auch spätere Schnitte.

## Späteste Erledigung bei unverändertem Auftrag

Die [neue Dienstrechnung](wrap_current.md) und die
[Intervallbedingungen](../../advance/interval.md) ergeben 3.963 bis
zur Auswahl, mit 262 und 9 Zuschlag R = 4.234. Der Graph bestätigt
eine maximale zusammenhängende Sperrstrecke im Timer1 von 1.378.
Für eine darin vollständig veröffentlichte Freigabe ergibt sich damit
der von [B benötigte](https://github.com/Nibbels/Repetier-Firmware/blob/20310b09d9a870834a8edb6c036ad2b13067e141/research/task0032-ports/parallel/b/revised_credit.md)
Wert F = 1.378 + 128 + R + 2 × (42 × 64 + R) + 1 = 19.585.
Das ist keine Frist für einen gehaltenen einzelnen Gegenauftrag.

Am frischen Schnitt P sind Freigabe und Rest bereits geklärt.
Der erste Dienst endet spätestens bei 159 + R = 4.393.
Danach reichen ab DIR 42 × 64 + R und nach einem Schritt
(I + 2) × 64 + R. Auch die leere Folgeauswahl ist eingerechnet.

| I | Ein Puls erledigt | Danach aus | Nach DIR erster Puls | Zweiter Puls | Danach aus |
|---|---:|---:|---:|---:|---:|
| 36 | 4.393 | 11.059 | 11.315 | 17.981 | 24.647 |
| 40 | 4.393 | 11.315 | 11.315 | 18.237 | 25.159 |

## Empfang beim Paar mit der Heizfreigabe

I = 36, freie [Heizprobe](irq_current.md) mit G ≤ 392.
Leere Queue, aktiver Ausgleich, Z-Ziel null oder Rest innerhalb der
Schwelle, bewegliche offene Korrektur mit Zukunftstermin. Es gelten
die [CTC- und Flagbedingungen](../../joint/wait_vacant.md) mit
TCNT1 C ≤ 1.523 und Z-Basis + C ≤ 4.525 bei S. Der Prüfer berechnet
den Rückweg auf beiden Bildern neu. Ab S höchstens 84 für TX,
595 für Timer1 und 392 für den Heizweg, also 1.071 bis zur ersten
Auswahl ohne weiteren A. B und Überlauf frühestens bei 1.532,
keine alten Flags, erstes Byteende x ab eins in TX, weitere
Abschlüsse alle 640 oder später. Empfänger an S frei.

Für die erste Auswahl genügt ein Abstand zum letzten DIR-Dienst
bis 2.744 − 1.071 − 1 = **1.672** oder zum letzten Pulsdienst bis
2.544 − 1.071 − 1 = **1.472**. Jeweils ab seiner Auswahl bis S.
Der Abstand seit P ist eine konservative Alternative nach DIR.
Ein später eingeschobener Puls kann RX2 oder RX3 verzögern. Bis
zur RX3-Auswahl bei spätestens 1.472 ist höchstens ein A möglich.
Für die beiden Folgebytes und die Lücke genügen deshalb die vollen
Kosten auch bei zwei noch ausstehenden Pulsen.

| Möglicher Dienst vor RX1 | Bis Lesung ab S | Streng ab x | Modell ab x |
|---|---:|---:|---:|
| Keiner | 1.104 | 1 | 1 |
| Nur leer | 1.251 | 1 | 1 |
| Puls | 1.337 | 58 | 26 |

In allen drei Fällen RX3-RETI bei fortdauerndem Rückstand bis
1.554, früher als das vierte Byteende. Für den Zwei-Puls-Fall
mit S − P ≥ 17.981 bei I = 36 genügt die Leerzeile, weil beide
Pulse bis dahin abgearbeitet sind. **Offen** bleiben insbesondere
die Zwischenlage mit früherem x ohne Ausschluss des ersten Pulses,
ein früher PWM-Dienst, eine neue Buchung und die Zuordnung zur
tatsächlichen V1-Vorgeschichte.

## Wiederholung

Ab `research/task0032-ports`, Assertions aktiv, Python 3.12,
NetworkX 3.4.2, SOURCE auf 1f6acee1. Diagnosestand wie
[im Status](STATUS.md).

```sh
python3 -B -m parallel.d.old_e "$SOURCE" 3002.zip 1438.zip
python3 -B -m unittest parallel.d.old_e_test
```

SHA-256 der sortierten JSON-Zeile mit LF
`f3b5231485e74780552995c9300065e12fccc2aa5bb676619e3fac8b2a8dbac8`.
