# X44 · Woher der laufende Timer1 bei Zeichen 57 stammen kann

**Der erste Aufruf mit positiver Restzeit beginnt frühestens bei
+34.835.** Geht er auf ein geteiltes Leerlaufintervall zurück, gehört
er zum Vergleich bei +32.999. Bei einem geteilten Warteeintrag der
Bewegungsqueue bleibt dagegen ein langer Rest. Die Zeiten beziehen sich
auf das M von M104, Zeichen 1 im zweiten ASCII-Block auf Arduino #2995.
Zeichen 57 endet bei s = +35.840.

Es gelten das [enge Profil](wait_rxbusy.md), der [gebundene Vorlauf
ab der dritten Z-Flanke](wait_rxepoch.md), das dortige CTC-Modell,
die [neuen COMPB-Zeiten](wait_rxpublish.md) und die [Vordergrundgrenzen](wait_rxfeed.md).
Die Argumentation setzt intakte Timerregister und exklusiven Zugriff
wie dort voraus. Der [Prüfer](wait_rxorigin.py) kontrolliert am
verknüpften Programm die folgenden Wege und die Terminrechnung.

## Bis zur ersten Fortsetzung

Bei −12 ist der alte Auftrag beendet. Bis +17.994 gelten die
[ersten sechs Leerlaufintervalle](wait_rxtimeline.md). Danach kann
die Queue bei jeder Entscheidung bereits teilweise veröffentlicht sein.
Eine erfolglose Entnahme lässt den Warteeintrag im Ring und setzt
TOP auf mindestens 2.000 ohne Rest. Bis zur ersten Entnahme wird
der Ring danach nicht wieder leer. Nach der Entnahme bleibt der
[Auftrag von 100.001 Takten](wait_rxascii.md) über das Fenster hinaus
bestehen. Daher setzt jede weitere Leerlaufentscheidung ausschließlich
frühere Leerlaufentscheidungen voraus.

| Weg | Bis einschließlich provisorischem TOP | Mögliche Einschübe höchstens | Letzte Zählerprobe bis RETI |
|---|---:|---:|---:|
| Leerlauf | 163 | 10 | 115 |
| Warteeintrag bleibt | 163 | 36 | 106 |
| Warteeintrag scheidet aus | 163 | 17 | 115 |
| Fortsetzung | 195 | 10 | 115 |

Der Vorgänger kehrt vor dem nächsten Flag zurück. Die letzte Spalte
enthält keine Öffnung und liegt unter dem Zuschlag von 128 bzw. 160.
Beim neuen Flag genügen ein schon laufender Dienst mit höchstens 493,
214 für den angeschnittenen Vordergrund und 202 für den Timer1-Anfang.
Zusammen sind das 909, weniger als selbst der kürzeste hier benötigte
Abstand von 1.835 bis zur ersten Fortsetzung. Danach läuft TOP 61.000.
Auch 214 + 493 + 1.356 + 36 × 493 + 160 bleibt darunter. Die
vorübergehenden und endgültigen Schreibzugriffe liegen so vor dem
jeweils alten Vergleich. Der Nachweis braucht diese Abstände nur bis
zum Eintritt in die erste Fortsetzung. Ein nach deren Rückkehr
sofort fälliger Timer1 bleibt in der Empfangsrechnung erlaubt.

## Termin der vierten Flanke

Nach den drei Impulsen sind zehn positive Schritte offen. Die
Mindeststufe 12 ergibt 42.014 Takte. Für diese Richtung und diese
Restmenge sinkt die Stufe ohne Impuls nicht. Das Zeitfenster erreicht
die Rücksetzfrist von 102.034 nicht. Eine gesperrte Korrektur bei der
Fristberechnung liefert null und verkürzt den Auftrag nicht.
Die mögliche Wiederholung mit Phase plus eins kommt erst nach
Erreichen des Termins infrage. Jeder bis s beginnende Restaufruf
benötigt daher ein Flag ab +34.835.

Der dritte Impuls liegt bei −7.180. Zwischen STEP und Zählerprobe
bei `0x3121c` liegen höchstens 27 eigene Takte ohne Interrupt.
Vier zusätzliche Takte decken die Abgrenzung der Registerprobe.
Bis zum Flag bei −12 vergingen ab dem zugehörigen Timer1-Flag
1.685, 3.001 und 3.001 Takte. Der [Vorlauf](wait_rxepoch.md) prüft
diese Abstände und Rückkehrzeiten. Eine ausgelassene Gutschrift
verzögert die Fälligkeit um mindestens 1.685, eine größere Stufe
um mindestens 3.001. Beides läge nach s. Für einen schon laufenden
Rest bleibt damit der reguläre Termin **+34.835 bis +34.866** oder
eine Anhebung durch die letzte Zählerprobe. Bei Leerlauf ist +32.999
der einzige mögliche Vorgänger, denn der nächste ungeteilte Termin
wäre +36.000. Ohne fälligen Schritt braucht dieser Vorgänger bis zur
letzten Probe höchstens 937 eigene Takte.

## Kein zweiter Restaufruf vor s

Der erste Rest ab +34.835 hat bereits die gewählte Z-Frist erreicht.
Für eine Fortsetzung bei leerem aktivem Zeiger ist `0x30f4a` der
erfolgreiche Rückweg. Z bleibt bereit, ohne Störung, Scan oder
Direktbewegung. Die Prüfung bei `0x3119a` lässt den Schritt zu.
Entweder folgt eine Flanke mit mindestens 6.002 Takten bis zur nächsten
oder `0x311b2` führt über `0x310f2` zur Rücksetzung auf Stufe 15.
Dann sind ab der dritten Flanke mindestens 51.017 Takte nötig, selbst
wenn der Endschalter sofort wieder freigibt. Beide neuen Z-Termine
liegen nach +37.759. Die nächste Teilung wegen des langen Auftrags
liegt ebenfalls später. Beim kurzen Rest liegt das nominale Ende
frühestens bei +36.000. Die Anhebung kann es nur verschieben.
Damit ist ein bei s laufender Restaufruf stets die erste Fortsetzung.

## Wiederholung

Wie bei der [ADC-Prüfung](wait_rxadc.md), ab
`research/task0032-ports` mit aktiven Assertions. Der Prüfer bindet
auch die leere und die schreibende TX-Ausführung für die gemeinsame
Rechnung. Die [Tests](wait_rxorigin_test.py) prüfen fehlende
Zeitgutschriften und die Grenzen der Stufen.

```sh
python3 -B -m unittest joint.wait_rxorigin_test
python3 -B joint/wait_rxorigin.py "$SOURCE" "$ZIP2995" | sha256sum
```

SHA-256 der Ergebniszeile samt LF
`7c7b2fef1671566f0f5b4156b4501ddef5398ad6b2ad2202d84090a0276ca08a`.
Keine Freigabe am Gerät.
