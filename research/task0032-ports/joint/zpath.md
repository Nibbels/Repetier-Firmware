# X44 · Timer1 nach dem Warten auf die Z-Korrektur

Der [Prüfer](zpath.py) verkleinert die offenen Phasen bei `0xec24`
und `0xec26`. Er setzt auf den [Nachlauf](verification.md) des Arduino-Builds
#2995 auf. Bei einer zulässigen COMPA-Auswahl ab Takt eins ergeben sich
folgende zusätzliche Abdeckungen. Die Zeilen überlappen sich.

| Vordergrund | TX bis | Betroffene Paare | Paar-Phasen regulär | Paar-Phasen unter Z15 |
|---|---:|---:|---:|---:|
| Breit | 84 | 12 | 710 | 964 |
| Fortgesetzte Fahrt | 84 | 10 | 654 | 908 |
| Breit | 74 | 12 | 296 | 351 |
| Fortgesetzte Fahrt | 74 | 10 | 240 | 295 |

Alle 101 Wartepaare der ersten Zeile haben anschließend noch mindestens
eine offene Phase. In der Z15-Spalte gilt die gesonderte
[Kalibrierungsbedingung](../solo_auto_zlimit.md).

## Welche Folge den langen Rückweg ausschließt

Bei 60 Vordergrundadressen erlauben die Vorgänger im verknüpften
Kontrollfluss eine frühere Auswahl. Ein direkter CALL zum Ziel ist
zulässig. Bei einer Rückkehr direkt zur untersuchten Adresse bleibt die
vorige Rechnung erhalten. Wie im [Zeitnachweis zur vorherigen Auswahl](timer_phase.md)
reichen 60.000 Takte für den möglichen Vorgängerdienst. Mit fünf Takten
für den wiederaufgenommenen Befehl, vier für die Flaglage und 400 für
den Eintritt gilt `60.000 + 5 + 4 + 400 < 61.000`. Damit ist der
vorläufige TOP wirksam. Solange das Flag frei bleibt, gibt es zwischen
den Zählerproben keinen natürlichen Überlauf.

Oberhalb von L − 7 mit L = 625 bzw. 618 ab `0xec26` ist auf dem
[Warteweg](../solo_auto_reentry.md) die Frist bei `0x31090` zwingend.
Sie beträgt erste Probe plus eins. Das Minimum mit 3.000 ist höchstens
letzte Probe plus eins. Der geschriebene TOP beträgt somit exakt letzte
Probe plus 128, auch bei Restzeit null. Mit den [113 Takten bis RETI](timer.md)
und vier Takten Unsicherheit ist Timer1 spätestens nach 19 Takten
wieder fällig. Bei einem bereits gesetzten Flag gewinnt er schon die
erste Auswahl. Zwei andere Dienste können in beiden Fällen nach RETI
nicht nacheinander gewinnen. Die optionale Auswahl vor RETI bei
`0xec24` zählt separat.

Haben zwei andere Dienste gewonnen, bleiben alle davorliegenden Preise
erhalten. Danach sinkt die alte Laufzeit um sieben Takte, auch wenn kein
neuer Timer1 in den sieben Auswahlen vorkommt. An einem früheren
Folgeeintritt mit höchstens einem anderen Dienst übernimmt der Prüfer
den Ausschluss eines zweiten Vergleichs aus der [Advance-Prüfung](timer_phase.md)
nur dann, wenn die jeweils eingesetzten Zeiten dieselbe strikte
Ungleichung erfüllen.

## Drei weitere Takte ab dem Folgeeintritt

Ohne `0x31090` und ohne `0x3108e` kosten der positive und der negative
Weg mit Softwaregrenze höchstens 488 und 494 Takte. Für alle übrigen
kurzen Alternativen genügen 603. Bei `0x3108e` muss der vorzeichenlose
16-Bit-Zähler kleiner sein als die vorzeichenbehaftete 32-Bit-Differenz
von Periode und Zeitbasis. Diese Differenz liegt in 1 bis 2.147.483.647.
Die Periode liegt in 0 bis 65.535. Daher liegt die Zeitbasis in
−2.147.483.647 bis 65.534. Selbst mit 65.536 weiteren Takten entfällt die
[Sättigung beim nächsten Timer1](../solo_tx_reentry_clock.md).
Das spart drei Takte. Ab dem neuen Eintritt ersetzen zehn Takte den
vorherigen Abschlag von einem Takt. Die Fälle ohne `0x3108e` sind schon
mit dem ungekürzten neuen Eintritt abgedeckt.

Es gelten die bisherigen Bedingungen für die Schreiber der Z-Uhr, den
Vergleich, die Register, die Queue und die erste Empfangsfolge.
`releaseProof=False`. Im Verzeichnis `research/task0032-ports` mit den
[geprüften Eingaben](verification.md) wiederholen.

```sh
python3 -B joint/zpath.py "$W/source" "$W/observer" "$W/2995.zip" "$W/cache"
python3 -B -m unittest joint.zpath_test
```

Die Archivprüfung lehnt sechs veränderte Operanden ab. Der Test prüft
unter anderem alle ersten Zählerstände bis 61.000, einen Überlauf als
Gegenprobe, beide Restzeitfälle und die 210 Dienstreihenfolgen.
