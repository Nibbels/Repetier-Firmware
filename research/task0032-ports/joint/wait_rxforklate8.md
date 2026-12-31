# X44 · Die letzten acht Warteanfänge von N243 bei 275 ms

Für die Byteindizes 124 bis 131 ab N238 begrenzt der
[Prüfer](wait_rxforklate8.py) die drei Lesungen auf **1.274, 1.701
und 1.840 Takte**. Er übernimmt die breite Vordergrundkurve und
die [Dienstgrenzen](wait_rxforkwide.md). Eine bereits laufende
Wartezeit behält ihren früheren Beginn. Der Ausschnitt setzt keine
leere FIFO voraus.

Alle Zeitangaben zählen ab C + 27.547.637. Die 132 Byteenden liegen
bei Δ + 640 i mit −320 ≤ Δ ≤ 319. Die Timer0-Termine bleiben fest.
Die Rechnung setzt die Rückkehr von X8106 bis 75.260 und das Flag
von X8108 zwischen **max(81.498, 81.261 + Δ) und 83.463** voraus.
Sie benötigt keine einzelne gemessene Rückkehr von X8107.

## B33633 bei 80.613

Nur bei Rang null mit einem A-Folgedienst und B genügt die breite
Kurve für zwei Timer1 nicht. Fehlt A oder B, reichen höchstens
117 + 339 + 755 = 1.211 Takte. Sei t das Byteende. Für B33633
kommen die Indizes 124 bis 127 in Betracht. Liegt das B-Flag
vor t − 640, entfällt es nach der [Vorgängerregel](wait_rxforkearly.md).

Bei Beteiligung beider Dienste beginnt das durchgehende Warten
auf B oder RX bei min(t, 80.613). Kehrt X8107 noch während dieses
Wartens ab t zurück, war er schon am früheren Zeitpunkt aktiv.
Ein später eingetretener X8107 braucht bis RETI mindestens 3.563
eigene Takte, verfügbar wären höchstens 640 + 1.246. Weitere
UART-Auswahlen können weder einem ausstehenden B noch RX
zuvorkommen. Ein bereits laufender UART-Dienst zählt mit 84 Takten.
Bis zur Rückkehr reichen damit höchstens
80.613 + 84 + 270 + 231 + 218 = **81.416**. Der Abstand von A
schließt auch über den Rückblick einen zweiten A-Dienst aus.

Ab dem Timer1-Anker verbleiben mindestens 2.991 eigene Takte und
183 Takte für den Richtungswechsel. Damit ist der nominale
Folgetermin nach höchstens 3.043 + 5 Takten bei RETI schon erreicht.
Die beiden letzten TCNT1-Proben bei `0xe83c` und `0xe8fa` liegen
mindestens 106 bzw. 92 eigene Takte vor RETI. Der [spätere
TOP-Termin](wait_rxsecondgap.md) liegt also höchstens
160 + 5 − 92 = 73 Takte hinter RETI. Das Flag müsste bis 81.489
stehen. Das widerspricht der Untergrenze 81.498.

## B33634 bei 84.709

B33634 kann bei Rang null frühestens ab t = 83.463 eingreifen.
X8107 ist dann beendet. Für den möglichen Übergang von X8108
auf X8109 zählen die folgenden Abstände ab dem verschobenen
ersten Byteende.

Bis zum Block mit sechs offenen Befehlsgrenzen vor dem Anker
von X8108 vergehen mindestens 609 eigene Takte. Die erste Grenze
liegt frühestens bei 81.261 + 609 = 81.870. Byte 127 ist bei
81.280 fällig. Bis nach den ersten beiden Öffnungen müssen
mindestens 66 zusätzliche Takte verstrichen sein. Schon vorher
ausgeführte RX-Arbeit verzögert den Eintritt oder die erste Grenze.
Bei fortbestehendem Rückstand verdrängt an jeder Öffnung nur ein
höherer Dienst den RX. Die [kürzeste RX-Variante](wait_rxforkwide.md)
kostet 66 Takte. Ein Pflichtbefehl nach RETI ist berücksichtigt.

Damit liegt auch Byte 128 bei 81.920 vor den übrigen vier
Öffnungen. Beide früheren Lesungen sind in der Induktion über
die Bytefolge bereits abgesichert. Zusammen kosten sie mindestens
132 Takte. Vier belegte Öffnungen würden auch mit je 61 Takten
genügen. X8109 ist folglich frühestens bei
81.261 + 625 + 3.069 − 4 + 132 = **85.083** fällig.
Damit ein frischer Timer1 vor RX gewählt würde, müsste er selbst
beim letzten Byte spätestens bei
83.840 + 84 + 339 + 231 + 587 = **85.081** beginnen.

## Prüfung

`joint.wait_rxforklate8` prüft mit Quellbaum und Originalarchiv
die verknüpften Timer1-Pfade. `joint.wait_rxforklate8_test`
prüft alle 640 Lagen, den unveränderten Kalender und Gleichstände
an den Grenzen. Die Zeitvoraussetzungen und die übrigen
Warteanfänge sind separat zu prüfen. Keine Hardwarefreigabe.
