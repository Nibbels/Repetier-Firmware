# X44 · Aufschub am Schritt vor der Heizfreigabe

Beim [ersten wartenden TX](ready_age.md) ohne vorheriges COMPA im
selben Timer1 ist der **lange Z-Aufschub für die Heizfreigabe bis
516 Takte abgedeckt**. Der [Prüfer](step_retry.py) setzt die
[Obergrenze von 1.612 für TCNT1](step_clock.md) bei Auswahl von TX
voraus. Der Wert des gespeicherten Z-Alters darf negativ sein.

Die Rechnung gilt für `0x2d216 × 0xe438` in Arduino #2995, bei TX bis
84 Takten und für die gemeinsamen 10.196 Timerphasen. Sie endet an der ersten
RX-Lücke. Es gelten weiterhin die [Druckbedingungen](../solo_tx_print.md),
die [Vergleichsbedingungen](../solo_tx_spacing.md), die
[Heizkosten](grant_clock.md), der warme Timerbetrieb sowie die geprüften
Objekt-, Register- und Stackbedingungen. Insbesondere behält Timer1
seine Register und Flags. Eine Verschiebung des TOP darf keinen alten
Vergleich unbemerkt übergehen. Die Uhr läuft ohne Vorteiler.

## Getrennte Rückwege ab der CLI

Vor einem RETI mit weniger als sieben weiteren Öffnungen im alten
Timer1 ist einer von drei Rückgabeorten zwingend. Der Prüfer entfernt
sie zur Gegenprobe aus dem Bewegungsgraphen. Die Rechnungen mit früher
Rückgabe unterscheiden den Zweig der Timerprogrammierung und die
Folgen für die nächste Timer1-Auswahl.

| Aufschub | Bis RETI ab `0x2d216` höchstens | Neuer Timer1 bis zum ersten NOP bei sofortiger Auswahl |
|---|---:|---:|
| E ohne offenes Vergleichsflag | 271 | 168 |
| E mit offenem Vergleichsflag | 255 | 160 |
| Z-Frist unter 3.000 | 212 | 165 |
| Vergleich bei der Z-Abfrage gesetzt | 209 | 160 |
| Z-Frist ab 3.000, ohne Teilung | 382 | 165 |
| Z-Frist ab 65.280, aufgeteilt | 386 | Kein Eintritt im Fenster |

Die letzte Spalte enthält die [acht Takte für den Vektoreintritt](timer.md).
Sie setzt bei E mit freiem Flag und bei der kurzen Z-Frist drei Dienste
zu je mindestens 66 Takten vor TX voraus. Der [weitere Nachweis für
markiertes E](step_capacity.md) kann die 160 auf 158 reduzieren.

- Die CLI bei `0x2d216` schließt die Wiederholungswege bis RETI.
  Der vorläufige TOP von 61.000 liegt über allen hier erreichbaren
  Zählerständen. Ein bei `0x2d278` sichtbarer Vergleich bleibt bis zu
  beiden Tests nach der letzten Programmierung gesetzt. Die zweite
  Zählerprobe liegt höchstens bei `1.612 + 84 + 52 + 4`. Weitere 512
  ergeben höchstens 2.264. Somit gilt die kurze Programmierung.
- Ist das Flag bei `0x2d278` frei, kann bis zum letzten Umschreiben
  kein neuer Vergleich eintreten. Auf beiden Programmierwegen liegt
  der neue TOP mindestens 128 bzw. 160 Takte nach der letzten Probe.
  Vom Beginn der Probe bis RETI reichen 115 Takte. Auch mit vier
  Takten Reserve kann das Flag zwischen den beiden Tests nicht von
  frei auf gesetzt wechseln. Ein markierter E-Aufschub muss daher
  `0x2d278` umgangen haben. Dann genügen 101 statt 131 Takte bis
  `0x2dcd4` und 255 statt 285 bis RETI.
- Bei gesetztem Flag speichert der alte Timer1 erst die Markierung
  bei `0x020c`, dann die positive Restzeit Sollwert plus eins ab
  `0x04ff`. Er setzt OCIE1A wieder. Bis zur ersten Auswahl gewinnt
  Timer1 vor jedem A, B, O oder RX. Die [Restzeitprüfung](../solo_tx_spacing.md)
  und die [markierte Folge](../solo_tx_retry.md) gelten für die ersten
  sieben Öffnungen. Der Prüfer kontrolliert 401 Befehle im Vordergrund
  einschließlich der ersten sechs POPs und 1.218 in den anderen
  Diensten. Kein direkter Zugriff ändert die Uhr, das Skip-Byte oder
  den gespeicherten Rest. Bei indirekten Zugriffen bleiben die
  bisherigen Speicherbesitzer vorausgesetzt.
- Bei freiem Flag übernimmt die kurze Programmierung den Sollwert
  vollständig. Beim langen Z-Aufschub ist die Korrekturfrist
  [für den aktiven Eintrag null](../solo_adc_z.md). Unter 65.280
  reicht der geschriebene TOP mindestens bis zum Sollwert. Ab 65.280
  beträgt er mindestens 32.768. Dann zählt bis zur letzten Öffnung
  der volle alte Rückweg von 386 Takten, ohne erneuten Eintritt.

## Was bis zum nächsten NOP passieren kann

Unter den [regulären Eintrittsbedingungen](step_grant_entry.md) kosten
die Wege ab Auswahl bis `0xe7a4` mit der älteren Eintrittspauschale von
zehn Takten höchstens 172 ohne und 198 mit dem Aufruf bei `0xe604`.
Der Folgetimer benutzt die reguläre Klasse ohne diesen Aufruf.
Eine Z-Frist beim alten Schritt setzt ein gespeichertes Alter unter
512 voraus. Selbst nach Addition von 65.536 scheidet die Sättigung
aus. Das spart drei Takte. Bei E bleibt der Sättigungsweg enthalten.

Ein zusätzlicher Vergleich vor `0xe796` kostet zwei Takte.
Nach der langen Z-Frist ist er wegen `2.560 + 204 < 3.000`
ausgeschlossen. Bei kurzer regulärer Programmierung und sofortiger
Auswahl nach der Heizfreigabe nutzt der Prüfer die Zeit seit der
letzten Gleichheit. Der Vorlauf ab dem Vektoreintritt,
die vorherigen Dienste und der Schritt liefern als Untergrenze
für den neuen TOP

`118 + 143 + 3 × 66 + 61 + 64 + 38 + 160 − 4 = 778`.

Ab dem Vergleich bleiben bis zum neuen Test höchstens
`115 + 537 + 172 + 4 − 160 = 668` Takte. Bei einer früheren
Vordergrundauswahl bleibt der volle Zuschlag erhalten. Der Prüfer
ersetzt dabei den bisherigen gemeinsamen Abzug von vier Takten
genau einmal ab dem neuen Eintritt. Alle davorliegenden Öffnungen
behalten die Kosten bis zur jeweiligen Auswahl.

## Wann die lange Z-Frist den Empfang noch beeinflusst

Für den langen Z-Aufschub ohne Teilung gilt mit der Zählergrenze C
bei TX und der spätesten Auswahl T des neuen Timer1 die notwendige
Bedingung `C + T + 4 ≥ 3.000`. Der Prüfer verwirft nur Fälle mit
strikter Unterschreitung. Vor dem Folgetimer offene Fälle bleiben erhalten.
Bei Heizkosten bis 516 liegt die späteste kritische Auswahl bei
1.383 Takten. Mit C = 1.612 ist die Summe 2.999. Bei C = 1.613
bleiben Fälle offen. Für die breite Heizgrenze 537 liegt die
entsprechende Schwelle bei C = 1.591.

Die Tabelle zeigt hinreichende Fristen für die erste COMPA-Auswahl
ab TX ohne zusätzliche Timer1-Frist. Sie verwendet die fünf
Rückwegklassen vor weiteren Einschränkungen der Historie und vor
dem zusätzlichen Abschlag bei markiertem E. Eine Eins erlaubt COMPA
ab dem ersten Takt.

| Heizkosten | E regulär | E markiert | Z kurz | Z Flag | Z lang |
|---:|---:|---:|---:|---:|---:|
| 392 | 1 | 1 | 1 | 1 | 1 |
| 501 | 1.108 | 1 | 1.046 | 1 | 1 |
| 516 | 1.123 | 1.016 | 1.061 | 1 | 1 |
| 537 | 1.144 | 1.037 | 1.082 | 1 | 1.088 |

## Beliebiger TX desselben Paars

Ohne den schon am ersten NOP wartenden TX verwendet `general` die
[geprüfte Vorgängergrenze](zpath_retry.md). Vor IN bei `0xe436` war
bereits eine Auswahl möglich. Bis zum alten Timer1 kommen höchstens ein
Dienst von 1.567 Takten und das IN hinzu. Im Bewegungsgraphen bis zum
Schritt liegen höchstens 1.315 eigene Takte und elf mögliche frühere
Auswahlen. Die Obergrenze für TCNT1 bei TX beträgt daher
`4 + 1.567 + 1 + 10 + 1.315 + 11 × 1.567 = 20.134`. Ein neuer
Vergleich vor den beiden abschließenden Tests bleibt damit auch hier
ausgeschlossen. Bei schon gesetztem Flag an `0x2d278` gelten die
[vollen 364 Takte](booking.md) bis RETI. Der Abschlag von zwei Takten
für einen kurzen regulären TOP entfällt.

Bei Heizkosten bis 516 und TX bis 84 reichen die Kombinationen
(A, Timer1) von (1, 1.384), (1.067, 1.067) oder (1.315, 1).
Bisher waren es (1, 1.388), (1.071, 1.071) und (1.320, 1).
Bei der breiten Heizgrenze sinkt die alleinige A-Frist von 1.341
auf 1.336. Die Angabe beschreibt die Zeitrechnung für dieses Paar.
Eine tatsächlich eingehaltene COMPA-Frist bleibt separat zu belegen.

## Wiederholen

Ab `research/task0032-ports` mit den [geprüften Eingaben](verification.md)
ausführen. Der Archivlauf prüft den Vorgänger und die Zeitgrenzen
am verknüpften Graphen. Die [Tests](step_retry_test.py) vergleichen
die Präfixsuche mit allen 210 Reihenfolgen und verschieben beide
kritischen Zählergrenzen um einen Takt. Den zusätzlichen Parameter
`mark_credit=2` erst nach der getrennten E-Prüfung anwenden.

```sh
python3 -B joint/step_retry.py "$W/source" "$W/2995.zip"
python3 -B -m unittest joint.step_retry_test
```

Die Rechnung dient der ersten Empfangsfolge auf diesem Build.
`releaseProof=False`.
