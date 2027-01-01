# RF2000-X44 Solo · Kürzere COMPB-Wege an jedem vierten Aufruf

**Bei jedem vierten regulären B reichen 390 Takte ohne und 776 mit
ADC-Veröffentlichung**, wenn pro B höchstens eine TOV3-Quittierung
vorkommt. Die Preise gelten von der Auswahl bis einschließlich RETI,
mit acht Eintrittstakten für den wachen AVR nach [Ds RX-Rechnung](https://github.com/Nibbels/Repetier-Firmware/blob/cba02d1b960f84ca32a2f83df1a748c66e188fcc/research/task0032-ports/parallel/d/tail_rx.md).
Für zehn Eintrittstakte jeweils zwei addieren.

| Bedingung für i durch vier teilbar | Kein ADC-Ergebnis veröffentlicht | ADC-Ergebnis veröffentlicht |
|---|---:|---:|
| WDI erlaubt, höchstens eine TOV3-Quittierung | 390 | 776 |
| Kein WDI, höchstens eine TOV3-Quittierung | 322 | 708 |
| Kein WDI, TOV3 frei bis zum Ende der Timer3-Probe | 322 | 553 |

i zählt ab **eins** die tatsächlich ausgeführten COMPB-Aufrufe seit
der Initialisierung. Im regulären Betrieb ist bei der ersten Abfrage
keine freigegebene Heizfrist abgelaufen. Die privaten Zähler und ihre
Initialisierung bleiben intakt. Ohne Neustart und Fremdschreiber gilt
vor dem Aufruf für die Heizphase 2(i−1) modulo 256 und für die
Kühlerphase i−1 modulo 256. Bei i durch vier teilbar sind beide
ungleich null. Nach dem Fortschalten ist Bit 2 der Heizphase null.
Damit entfallen Rahmenanfänge und `fastAction`. Die erste Zeile
setzt **keine** WDI-Phase voraus. Der Countdown beginnt mit 62 und
wechselt dann zwischen 63 und 62. Nur bei i modulo 125 gleich 62
oder 0 ist WDI möglich. V1 B48096 hat Rest 96, daher reichen bei
einer Veröffentlichung die 708 der zweiten Zeile.

Die [Vorlaufbedingung von D](https://github.com/Nibbels/Repetier-Firmware/blob/cba02d1b960f84ca32a2f83df1a748c66e188fcc/research/task0032-ports/parallel/d/b_once.md)
und die [Übertragung auf das aktuelle Bild](https://github.com/Nibbels/Repetier-Firmware/blob/cba02d1b960f84ca32a2f83df1a748c66e188fcc/research/task0032-ports/parallel/d/solo6.md)
sichern höchstens eine Quittierung unter den dort genannten Zeit-,
ADC- und Speicherbedingungen. Die Zuordnung zur Spalte erfordert
die gesonderte ADC-Folge. Ein durch 32 teilbarer Index allein genügt
bei ausgelassenen Wandlungen nicht.

## Graphrechnung

Der [Prüfer](reloc_light.py) verwendet den B-Graphen aus dem
unveränderten `irq-mask-cfg.py` mit Konstantenverfolgung vor der
Einschränkung auf private Objekte oder Timer3-Umläufe. Er gleicht
die CI-Ereignisse und die 809 erreichten Befehle auf beiden Ladebildern
ab. Wie bei D bestimmt er die längsten Wege im gerichteten azyklischen
Graphen mit 17.013 Zuständen und 18.752 Kanten. Für Sprünge und
Überspringen gelten die Kantenkosten aus `pwm_sample_state.py`.

Bis RETI bleiben 144 Ereignisfolgen getrennt. Für die Tabelle entfallen
F (abgelaufene Heizfrist, 0x2b75c), H (Rahmenbeginn, 0x2b79e)
und K (Tastenabfrage, 0x2b9c2). A zählt tatsächliche Quittungen bei
0x2aa72, R die Wiederholung der Timer3-Probe bei 0x2b6e0, W den
Countdown-Ablauf bei 0x2b774 und P die Veröffentlichung mit Zählerrücksetzung
bei 0x2b97a. Die Wege WARP und WRAP kosten 776, ARP und RAP 708.
Ohne A **und** R kostet P allein 553. Nur A auszuschließen ließe
im Graphen noch RP zu 568 zu. Zwei A erlauben etwa ARAP zu 848.
Sonstige Zweige einschließlich Lüfter und fallender Flanken bleiben frei.

Auch außerhalb der Vierergruppe ist eine Einschränkung möglich.
Bei i modulo 128 ungleich 1 beginnt kein Heizrahmen. **Ohne**
Veröffentlichung entfallen F, H und P unter denselben Bedingungen.
Mit erlaubter Tastenabfrage kosten dann WK höchstens 604 und
ohne WDI K höchstens 536. Das entlastet insbesondere die
Einrichtung vor N15. Der Prüfer kontrolliert beide Maxima am Graphen.

## Kontrolle an den vier V2-Verläufen

Für die [Sendefolgen](reloc_resume_bound.md) prüft das Skript 35.082
durch vier teilbare B auf den gespeicherten Kalendern. Der höchste
beobachtete Preis beträgt 337 bzw. 592. Alle 32 B kam es zu einer
Veröffentlichung. B28508, B28568 und B29096 kosten jeweils 264
bei einem bedingten Preis von 322.

Bei B30240, B30432, B30656, B31168, B31680, B32928, B33184, B33344
und B33824 sind es 485 oder 488 bei einem Preis von 553. Hier ist
auch die dritte Zeile anwendbar. Jede vorherige Veröffentlichung bei
i−32 liest die Timer3-Uhr und quittiert einen eventuell schon vorhandenen
Überlauf. Vom Flag jenes B bis 3.834 + 1.567 Takte nach dem aktuellen
Flag gibt es im jeweiligen Kalender keinen Timer3-Umlauf. Diese
Reserve verwendet die breite Auswahlgrenze und den uneingeschränkten
B-Rumpf, unabhängig von 553. Für verschobene Timerphasen ist die
zusätzliche Umlaufbedingung erneut zu prüfen.

Aus `parallel/a` mit NetworkX 3.4.2, Assertions und dem passenden
Quellbaum. Für #3006/#1442 und #3007/#1443 ergibt die JSON-Zeile
einschließlich LF denselben SHA-256
`c49b6466c0cbefcd43f09102588e5ce4527b9bc0ba2093b6e7a4b4f1d7692565`.

```bash
python3 -B reloc_light.py "$TREE" "$SHORT" "$V2" "$SHORT_NATIVE" "$V2_NATIVE" "$ARDUINO" "$NATIVE"
```
