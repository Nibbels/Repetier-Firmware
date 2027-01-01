# Früher COMPB und N58 auf derselben Uhr

**Die zeitlich verschobene Präparation von D scheitert bereits vor N58.**
Das gilt für die unten geprüften, bis zum verschobenen Sendestart S
unveränderten V1-Präfixe. Die zulässigen Hostkredite allein schließen
den Fall nicht aus. Ein anderer Regler- oder Timer1-Verlauf bleibt offen.

## Regler vor N58

Im [vorbereiteten Ablauf von D](https://github.com/Nibbels/Repetier-Firmware/blob/482af25c9bf24956d4f9a8da8dedef92b14dbb84/research/task0032-ports/parallel/d/early_b.md)
beginnt der Aufruf bei C an 0x9ed4. Ohne Unterbrechung bis zum
Reglereintritt kostet der geprüfte Zweig 5+2+2+1+1+2+5 = 18 Takte.
Die erste Timer1-Auswahl liegt bei C+1.262. An der letzten offenen
Grenze s = C+13.705 ist bis zur UDR-Lesung L ≤ 595+392+333+2+33 =
1.355 unter Ds Bedingungen. Ein neues Byteende bei s+x kann die
strenge Altersgrenze 1.280 nur für x = 1 bis 75 verletzen.
Für Index j = 0 bis 18 ab N58, lückenlos bis dahin, liegt
S−C = 13.705 + x − 640(j+1) in 1.546 bis 13.140. Also sind
**beide** früheren Ereignisse im unveränderten Präfix nötig.

Der [Prüfer](grant_prefix.py) lässt den ganzen Abstand zu und alle
Startlagen von LF53+640 bis zum gespeicherten Start, auch ohne
Kreditprüfung. Zu jedem Reglereintritt sucht er die Timer1-Auswahl
bei +1.244. Der kleinste absolute Abstand bleibt positiv.

| Arduino-Verlauf | Startlagen | Kandidaten | davon nach Queue-Leerstand | kleinster Abstand |
|---|---:|---:|---:|---:|
| #3000 pause | 32.000.001 | 20 | 7 | 41 |
| ECMP aligned | 31.658.020 | 19 | 6 | 9 |
| ECMP und Z-Hop aligned | 31.658.020 | 19 | 6 | 32 |
| ECMP und Z-Hop pause | 32.000.001 | 20 | 7 | 32 |

Beim Z-Hop-Pilot passt für C = 151.267.182 sogar das vorherige
COMPB-Flag bei C−2.478, aber Timer1 kommt 32 Takte zu früh.
Weder Z-Basis noch E-Nachlauf werden vorausgesetzt.

## Regler nach N58

Im Z-Hop-Pilot aligned verbleiben bei Eintritt 156.097.000 neun
N63-Enden bis +5.398. Schon der Vordergrund von 6.698 bis zur
ersten Heiz-CLI verbraucht 1.300 Takte mehr. Alle neun RX sind vor
der CLI fertig. Die nächste TX-Veröffentlichung folgt nach beiden
Freigaben, N64 erst nach ACK59. Beim [ECMP-Pilot](grant_bound.md)
bleiben entsprechend 769 Takte. In den pause-Spuren liegt kein
Reglereintritt zwischen dem Aufruf von N58 und N59.

Für die **andere**, [ältere Restfolge](../../joint/solo_restart_gate.md)
mit 16 Enden ab +170, unveröffentlichtem ACK59 bis nach beiden
Freigaben und demselben Vordergrundaufwand sei s relativ zum
Reglereintritt gemessen. Keine Teilkosten am Beginn, kein älterer
RX oder COMPB bei s aktiv oder ausstehend, warmes 4.096-Raster
ohne verlorene Flags. Für j bereits bediente Enden zu je r Takten
und zusätzliche eigene Arbeit P bis s gilt

> s = 170 + 640j − x ≥ 6.698 + r·j + 232·⌊(s−1)/4.096⌋ + P.

Bei drei weiteren Enden ist j ≤ 13. Für j = 13 liegen 8.415 bis
8.489 Takte vor s, also mindestens **zwei** frühere COMPB.
Über alle j und x genügen jetzt P = 262 für r = 82 bzw. 470 für
r = 66. Ohne drei weitere Enden ist die strenge Frist weiterhin
zu prüfen. Für **jedes** verbleibende Ende genügen P = 1.378
bzw. 1.618. Bei regelmäßigen Timer1-Fälligkeiten alle 3.001 Takte
ohne Ausfall, Zusammenfallen oder offene weitere Anforderung sind
mindestens max(0, ⌊(s−1)/3.001⌋−1) frühere Timer1 abgeschlossen.
Falls der aktuelle bis s selbst 440 Takte verbraucht, reichen damit
je 469 bzw. 589 eigene Takte pro früherem Timer1. Der Prüfer testet
auch jeweils einen Takt weniger. Alle Anteile sind disjunkt.
Die 440 und das Raster müssen am selben Schnitt gelten. Ds Aufruf
vor N58 belegt sie für diesen anderen Verlauf nicht.

## Wiederholen

CPython mit Assertions, ohne Argumente nur die Rechnungen.
Je Fall anschließend ELF-Datei oder CI-ZIP, SHA-256 des X44-ELF,
Rohspur und deren SHA-256. Die Pilotspuren sind lokale Diagnosen
aus [contour_capture](contour_capture.py). Keine CI-Freigabe.

| Fall | ELF | Spur |
|---|---|---|
| #3000 pause | `1a8fe4e72721cbf3cc5e54ac4f015d4e6c3c36e6ca6a27d0244fae9ab7183d09` | `1268bb8713f46f7e905f91ced3bf110edbd6095244aadd43a7df7b4484f1e448` |
| ECMP aligned | `bb90bfa85c2b983a5dda153a61bdf793168cf008658e2f97c3c783001469bc96` | `da195965b70394d2778a4564d1dfd2d0cc27c6f42fe49b54ad2dce1a73dc70f0` |
| ECMP und Z-Hop aligned | `dff63d08a51d25c4f616322ef746b878e3ede95bba787fe51f86640cdae01747` | `cc3ca7d42940adcab64a22aba3c79b14b4dfdbff5a04d09c49ee2bbcefeb35db` |
| ECMP und Z-Hop pause | wie davor | `af77045da564011e9eddf510e20acf027488b0500c1daf4b1c77a6d3fb1a066e` |
