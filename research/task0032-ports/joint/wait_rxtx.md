# X44 · Die beiden Sendewartezeiten im zweiten ASCII-Block

**Bis zur letzten UDR-Frist nach G28 kann der blockierende Sender
im festen Profil keinen ersten Transportfehler melden.** Die
[Zeitgrenzen für den Empfang](wait_rxpair.md) müssen jeweils nur für
das frühere Präfix gelten. Die Rechnung für Arduino #2995 lässt selbst
einen durchgehend vollen Sendering zu. Sie ist auf die 51.599 Takte
ab dem gebundenen Schleifenkopf beschränkt.

## Gesunder Eintritt

Der [Prüfer](wait_rxtx.py) liest denselben Zustand wie die
[Planerprüfung](wait_rxenqueue.md) bei Takt 114.628.895. RX steht
bei Index 4, TX bei 24, beide Ringe sind leer. Es läuft keine
Schreibfunktion. Das Fehlerbyte bei `0x0523`, die Verlustbits, der
Terminalzustand, die Wiederholungsphase, der Teilrahmen und das
vorgemerkte ACK sind null. Die TX-Fortschrittsüberwachung ist inaktiv.
Es gelten die Annahmen der [Vordergrundprüfung](wait_rxfront.md)
einschließlich gültiger Zeiger, exklusiver Schreiber, funktionsfähiger
Uhren und regulärer Wiederaufnahme nach Interrupts.

## Keine sofortige Fehlermeldung

Im verknüpften Programm setzen nur die [beiden wartenden Schreiber](wait_activeblock.md)
das Fehlerbyte. Vor der Abzweigung zum sofortigen Fehler lesen sie
das Statusregister. Der Prüfer verfolgt alle durch die verknüpfte
Vordergrundanalyse ausgewiesenen Kontexte an beiden Lesestellen.

| Probe | Kontexte | I-Bit | Vollständige Runden bis zur letzten Probe | Eigene Takte mindestens |
|---|---:|---|---:|---:|
| Einzelbyte bei `0x2a07e` | 24 | gesetzt | 4.095 | 45.045 |
| Zeile bei `0x2b09e` | 1 | gesetzt | 4.095 | 131.040 |

Die verknüpften Gegenproben mit gelöschtem I-Bit und mit unbewegtem
Leseindex bleiben aktiv. Eine Änderung der freien Kapazität kann das
Zeilenbudget neu laden. Sie verringert die Mindestdauer nicht.

## Gemeinsame Zeitachse

Ab Freigabe des Blocks vergehen bis zum ersten Byteende 10.000 Takte.
Das letzte endet bei +50.320, die Frist bei +51.599. Nur die
Einzelbytegrenze ist kürzer. Angenommen, ihr Ablauf wäre der erste
Fehler. Dann war bis +45.045 bereits folgende Arbeit zwingend.

* Die ersten sechs Leerlaufaufrufe von Timer1 beginnen mit Flags
  zwischen +9.988 und +24.993. Nach der [Zeitrechnung](wait_rxtimeline.md)
  sind sie bis +27.660 zurückgekehrt. Jeder braucht mindestens 499
  eigene Takte.
* Die ersten 53 RX müssen ihren Dienst abgeschlossen haben. Das
  letzte dieser Bytes endet bei +43.280. Selbst mit 1.279 Takten
  bis UDR und 49 bis RETI ist es bis +44.608 erledigt. Ein zuvor
  erfolgreich im Ring eingetragenes Byte kostet mindestens 82 Takte.

Somit sind **45.045 + 6 × 499 + 53 × 82 = 52.385** Takte nötig.
Das sind 786 mehr als verfügbar. Weder die Dienste von Timer0 noch
die Arbeit des übrigen Vordergrunds sind dafür nötig. Keine
Entnahmegeschwindigkeit des Senders geht in diese Rechnung ein.

Nach der [Millisekundenrechnung](wait_activepartial.md) umfasst das
Fenster höchstens sechs Millisekunden. Mit dem gesunden Eintritt
kann deshalb weder eine neue ACK- noch eine Fortschrittsfrist von
2.000 ms ablaufen. Auch eine erst hier begonnene ASCII-Zeile kann
noch nicht 201 ms alt sein. Für inhaltliche Parserfehler gelten
weiterhin die [Bedingungen für den Leser](wait_activeascii.md).
Der Nachweis sagt nichts über eine spätere Wartezeit bis N15 oder
über einen anderen Host aus.

## Wiederholung

Wie bei [wait_rxphase](wait_rxphase.md), mit aktiven Assertions.

```sh
python3 -B joint/wait_rxtx.py replay "$FW2992" "$ZIP2992" "$BOOT" "$OBJDUMP" "$APP2995" "$ZIP2995" | tail -1 | sha256sum
python3 -B -m unittest joint.wait_rxtx_test
python3 -B joint/wait_rxtx.py "$SOURCE" "$ZIP2995" | sha256sum
```

SHA-256 der Ergebniszeilen mit LF

* Vorlauf `b07653ba05a2fa73b2d743c81a00aa21d555c12ffd93478d3d8a90b3db82943a`
* Rechnung `0c72de63e60f795e13f869aa6874a59283f57062d3c9450f8a929aaa1a9ffa1b`

Die [Tests](wait_rxtx_test.py) prüfen fehlende Kontexte, einen
geänderten Anfangszustand und den kürzeren RX-Fehlerweg. Keine
Hardwarefreigabe.
