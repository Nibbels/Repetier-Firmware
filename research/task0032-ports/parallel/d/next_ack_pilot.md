# Sendefreigabe an den Pilotwerten von A

Die [Rechnung](next_ack_pilot.py) verwendet die veröffentlichten
Messwerte und die zugehörigen Sender und Prüfer auf
[A, fd2a440b](https://github.com/Nibbels/Repetier-Firmware/tree/fd2a440b35046fb747cb38e318a848c4638519a1/research/task0032-ports/parallel/a).
RF2000-X44 Solo, Pilot-ELF 9c95d83b, CPU-Takte bei 16 MHz.
Die Rohspuren wurden hier nicht erneut ausgeführt. Die Zahlen
belegen weder eine andere Firmware noch eine allgemeine Reaktion
des Repetier-Servers. Für den [Vergleich mit dem produktiven
X-Weg](next_ack.md) müssen der dortige Eintritt und die
Dienstzeiten in derselben Fahrt gelten.

## V1 nach M105

Für [aligned](https://github.com/Nibbels/Repetier-Firmware/blob/fd2a440b35046fb747cb38e318a848c4638519a1/research/task0032-ports/parallel/a/reloc_grant.md)
beginnt der Regler bei 156.066.079. Die vier letzten Enden von
N63 bei +39, +679, +1.319 und +1.959 liegen sämtlich vor der
ersten Heiz-CLI. Die nächste Veröffentlichung im TX-Ring liegt
bei 156.102.107. [grant_prefix.after](https://github.com/Nibbels/Repetier-Firmware/blob/fd2a440b35046fb747cb38e318a848c4638519a1/research/task0032-ports/parallel/a/grant_prefix.py)
verlangt für diese Spur den Beginn von N64 frühestens sieben
Zeichenzeiten nach dieser Veröffentlichung und genau eine nach
dem vollständigen LF59. Die Rechnung benötigt keine Annahme,
welche Antwort die nächste Veröffentlichung enthält.

| Bezugspunkt ab Modellstart | Frühester Abstand zum ersten Byteende von N64 |
|---|---:|
| Letztes Ende N63 bei 156.068.038 | 39.189 |
| Heiz-CLI bei 156.077.443 | 29.784 |
| Heiz-CLI bei 156.087.409 | 19.818 |

Das Startbit von N64 liegt frühestens bei 156.106.587, das erste
Ende frühestens bei **156.107.227**. In dieser Spur erreicht der
Nachschub folglich keine der beiden Heizstellen innerhalb weiterer
4.084 Takte. Das ist eine Aussage über die Lage des nächsten
Pakets. Eine Überschneidung des produktiven X-Wegs mit zwei
Restenden geht daraus nicht hervor. Bei pause fehlt der Aufruf.

## V2 bei voller Bewegungsqueue

In [As V2-Fahrten](https://github.com/Nibbels/Repetier-Firmware/blob/fd2a440b35046fb747cb38e318a848c4638519a1/research/task0032-ports/parallel/a/reloc_v2.md)
liegen je 68 G1-Aufrufe N im vollen 40er-Fenster. Sei R die erste
nachfolgende Platzfreigabe. Die [Druckprüfung](https://github.com/Nibbels/Repetier-Firmware/blob/fd2a440b35046fb747cb38e318a848c4638519a1/research/task0032-ports/joint/solo_credit.py)
zählt bei 43 dieser Aufrufe bereits fünf vollständige Folgerahmen
vor R. N+6 braucht die Quittung N+1. Deren Veröffentlichung liegt
mindestens 65.303 Takte nach R. Das Startbit von N+6 liegt gemäß
Bericht mindestens 70.476 Takte nach R.

Das erste Ende von N+6 liegt also frühestens bei R + 71.116. Für
jede TX-Auswahl s bis einschließlich R + 67.031 ist N+6 durch
s + 4.084 ausgeschlossen. Der folgende Takt ließe rechnerisch
Gleichheit zu. Nur der Bezug R muss zum Aufruf N passen. Die
Restmenge der bereits erlaubten N+1 bis N+5 ist für s gesondert
zu zählen. Bei den 43 Fällen ist sie ab R null.

## Wenn der gewählte TX selbst das Kredit-LF schreibt

Der V2-Bericht nennt höchstens 898 Takte vom Byteende bis zum
UDR-Lesen. Für den [bedingten Test](next_ack.md) mit einem oder
zwei lückenlos aufeinanderfolgenden alten Enden ab s und den dort
geprüften UART-Dienstzeiten erhält man folgende späteste erste
RX-Rückkehr ohne Rückstand.

| Alte Enden | Grenze ab s | Reserve zum frühesten neuen Ende bei +1.962 |
|---|---:|---:|
| Eins | 84 + 898 + 49 = 1.031 | 931 |
| Zwei | 84 + 640 + 898 + 49 = 1.671 | 291 |

Für zwei alte Enden bleiben bis zu 290 zusätzliche Pausentakte
zwischen den beiden zulässig. Die Rechnung zeigt die Wirkung
des gemeldeten Lesealters unter diesen Eintrittsbedingungen.
Sie belegt keinen konkreten TX mit gleichzeitigem Kredit-LF
und keinen allgemeinen Höchstwert von 898. Frühere Kredite,
ein weiteres bereits erlaubtes Paket und Starts nach der ersten
RX-Lücke sind getrennt zu behandeln.

## Wiederholung

A steht für research/task0032-ports auf fd2a440b. Der Prüfer
vergleicht die SHA-256 der elf benutzten Eingaben. Die Grenztests
prüfen auch Gleichheit bei der ersten ungesicherten Phase.

```sh
python3 -B -m parallel.d.next_ack_pilot "$A"
python3 -B -m unittest parallel.d.next_ack_pilot_test
```

SHA-256 der sortierten JSON-Zeile mit LF
`63828051aefe6af66c737765a2429d2ce39289616a95274f4b347ea4a7b6e3cb`.
