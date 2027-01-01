# Früher COMPB nach der Heizfreigabe · Drahtfenster für D

**Bei der Restfolge von aligned sind drei weitere Abschlüsse auch
ohne jeden TX-Zeitanteil ausgeschlossen, wenn vor der fraglichen
CLI mindestens 494 zusätzliche eigene Takte anfallen.** Vier Enden
scheiden dort schon ohne diese Zusatzbedingung aus. Dies betrifft die
[offene Probe von D](https://github.com/Nibbels/Repetier-Firmware/blob/e0847c53e78f56ddedaf64a05ec986cbd7581c59/research/task0032-ports/parallel/d/STATUS.md)
bei `0xec26` vor `0xe438`. Andere Drahtlagen und früherer Eintritt
in die Temperaturverwaltung bleiben offen. D prüft die Interruptwege.

## Bezug und Bedingungen

* [Gebundener Verlauf aligned](../../joint/solo_restart_gate.md)
  auf RF2000-X44. Ab Eintritt in den Temperaturregler (Takt 156.092.529)
  verbleiben 16 Byteenden von N63 bei 170 + 640i für i = 0 bis 15.
  ACK59 ist bis nach der Heizfreigabe unveröffentlicht. Keine weitere
  Freigabe am Host. Die sieben ACK-Bytes allein dauern 4.480 Takte
  und übersteigen das betrachtete Wartefenster. N64 kann also vor
  der ersten UDR-Lesung in Ds Probe auch keinen vierten Start liefern.
* Zeit s bis zur letzten offenen Stelle vor der Sperre im alten
  Timer1. RX dort frei, kein unvollständiger Empfangsdienst.
  Der erste neue Abschluss liegt **streng danach**, x ≥ 1.
  Alle bereits vollendeten k der 16 Bytes sind intakt und wurden
  in den RX-Ring aufgenommen. Jeweils [82 Takte](binary.md) kosten
  diese Dienste im ungestörten Pfad. Keine Anrechnung bei Resend-Sperre.
* Mindestens 6.698 Vordergrundtakte wie in aligned bis zur
  unterbrochenen Freigabe, dazu P eigene Timer1-Takte bis s.
  Diese Voraussetzungen sind bei geänderter Vorgeschichte neu zu
  prüfen. Ein früher COMPB **nach** s wird hier nicht angerechnet.
* Im warmen 4.096-Takt-Raster wird spätestens bis zum achten
  Abschluss (frühestens +4.650) mindestens ein COMPB nach
  Reglereintritt fällig. Er hat Vorrang vor RX. Damit müssen bei
  k ≥ 8 mindestens einmal [232 Takte](../../joint/wait_ack.md)
  für COMPB vollständig abgelaufen sein. Keine verlorenen Flags,
  reguläre Auswahl, kein anderer Schreiber. Weitere Dienste bleiben
  in der Untergrenze außer Ansatz.

## Drittes Ende oder vierter Start

Für k bereits bediente Byteenden verlangt der Ablauf

> s ≥ 6.698 + P + 82k + 232 · [k ≥ 8].

Der nächste Abschluss liegt bei +170 + 640k, soweit keine neue
Pause hinzukommt. Für drei weitere Enden muss k ≤ 13 gelten,
für den erkannten vierten Start k ≤ 12. Der letzte mögliche Index
ist jeweils der engste, da 82 + 232 kleiner als 640 ist.

| Ziel | k | Nächstes Ende | s mindestens bei P = 598 | Reserve |
|---|---:|---:|---:|---:|
| Drei weitere Abschlüsse | 13 | 8.490 | 8.594 | 104 |
| Vier weitere Zeichen | 12 | 7.850 | 8.512 | 662 |

Die 598 sind die eigenen Takte im [vorbereiteten negativen
Z-Puls](../../joint/wait_powered.py) ohne den ersten TX. Schon
bei P = 494 gilt s ≥ 8.490. Bei P = 493 lässt die Rechnung
x = 1 wieder zu. Bei P = 0 bleiben für den vierten Start 64 Takte.
Die Reserven sind die maximalen kumulierten Verspätungen bis zum
jeweils betrachteten Ende bei **gleichen Vorlaufbedingungen**.
Gleichheit bei s gehört nicht zur Annahme x ≥ 1. Keine pauschale
Verschiebung von Timer1 oder Übertragung auf die 70 Restbytes der
Nachforderung nach fehlenden Befehlen.

[Gegenrechnung](early_b.py) und [drei Tests](early_b_test.py) mit
aktiven Assertions ab `research/task0032-ports`, NetworkX 3.4.2,
Module `parallel.c.early_b` und `unittest parallel.c.early_b_test`.
Ohne früheren B oder bei 66 statt 82 Takten pro RX reicht dieselbe
Drittbyte-Rechnung mit P = 598 nicht mehr.
