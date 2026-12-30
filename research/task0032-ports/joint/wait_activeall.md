# X44 · Zeitgrenzen für alle regulären Paare beim inneren X-Schritt

Für #2995 gilt die Rechnung bis zum ersten abgebauten Empfangsrückstand.
Es gelten die [Bedingungen für den inneren X-Schritt](wait_activepath.md)
und die [regulären Folgewege](wait_activegap.md) mit 204, 205, 206
oder 409 Takten bis zur nächsten Gelegenheit. Bei Wechsel des
Bewegungszustands, Abschaltung oder Fehler ist dieser Folgeweg gesondert
zu belegen. Betrachtet werden die regulären Tabellen mit Untergrenze 1,
die 10.196 gemeinsamen Phasen und alle zugehörigen Vordergrundstellen.
Das erste Byte endet während TX ohne vorigen Rückstand. Die Abstände
zwischen Byteenden betragen mindestens 640 Takte. A darf bis zur Lücke
einmal mit bis zu 231 Takten eingreifen. Keine neue Aktivierung der E-Uhr.

## Auswertung

Der [Prüfer](wait_activeall.py) trennt die fünf möglichen Timer1-Stellen
von den Stellen außerhalb des angenommenen Wegs. Vor X liegen zwei,
danach Vergleich, Sprung und CLI. Nur lange Aufträge ab 3.000 Takten
erreichen Sprung und CLI. Die beiden Fristen in jeder Klammer nennen
die frühesten zulässigen Auswahlen von COMPA und nächstem Timer1
in Takten ab TX-Auswahl. Eine Klammer genügt für die jeweilige Zeile
mit Ausnahme der unten genannten offenen Paare.

| Modell und TX-Kosten | Paare | außerhalb | vor X | Vergleich | Sprung | CLI | hinreichende Fristen |
|---|---:|---:|---:|---:|---:|---:|---|
| recent 84 | 214 | 148 | 21 | 3 | 15 | 27 | (1102,1503), (1186,1186), (1473,1102) |
| recent 74 | 209 | 143 | 21 | 3 | 15 | 27 | (1092,1493), (1176,1176), (1463,1092) |
| broad 84 | 273 | 187 | 29 | 5 | 19 | 33 | (1465,1465) |
| broad 74 | 266 | 181 | 28 | 5 | 19 | 33 | (1455,1455) |

Beim kurzen Zweig genügt in recent auch sofortiger Wiedereintritt.
In broad benötigen die Vergleiche bei 0xe8f4 mit 0x1168a und 0x27812
für die frühe RX-Auswahl eine A-Frist von TX-Kosten plus drei Takten.
**Offen bleiben in broad beim langen Zweig 0xe802 mit 0x1168a,
0x27810 und 0x27812** selbst bei den angegebenen Fristen.

Die unabhängige Rechnung für die 27 CLI-Paare in recent 84 ergibt für
die erste RX-Auswahl höchstens 84 + 501 + 516 = 1.101 Takte und für die
Lesung 1.134. Bei weiterem Rückstand folgt die zweite Auswahl bis
84 + 501 + 518 + 82 = 1.185 und die Rückkehr bis 1.267. Bis zum
frühesten dritten Byteende bleiben 13 Takte. Daher genügt die gemeinsame
Frist 1.186. Bei 74 TX-Takten sinkt sie auf 1.176.

Die [vier Fahrten](wait_activevisits.md) liefern bei 0xe802 Abstände
bis hinunter zu 232 Takten ohne dort gewähltes TX. Aus diesen Beobachtungen
folgt keine allgemeine Frist für einen Ablauf mit TX. Keine bedingungslose
Reduktion der Paarlisten und keine Hardwarefreigabe.

## Wiederholen

Ab research/task0032-ports mit den Eingaben der [Gesamtprüfung](wait_review.md).
REVIEW bezeichnet deren unveränderte JSON-Ausgabe, CACHE das Verzeichnis
mit der geprüften .pending-Datei und out das Verzeichnis der Fahrtspuren.

```sh
python3 -B joint/wait_activeall.py "$PROGRESS" "$CACHE" "$REVIEW" "$out"
python3 -B -m unittest joint.wait_activeall_test joint.wait_activevisits_test joint.wait_review_test
```

SHA-256 der sortierten JSON-Zeile mit LF
`29aa40ba63690febb970f2f49eb8bd6dbf3dad239057e7e6747d7d1655412305`.
