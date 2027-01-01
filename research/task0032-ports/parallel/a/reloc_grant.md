# X44 · Welche Restfolge kann die Heizfreigabe erreichen?

[Prüfer](reloc_grant.py) im lokalen Bild 9c95d83b mit den
[sechs Fahrten](reloc_bound.py). Die [frühere Konstruktion von D](https://github.com/Nibbels/Repetier-Firmware/blob/9ba1fcd3ffa4f0ec5063ce81da873b265f6b9774/research/task0032-ports/parallel/d/early_current.md)
kann durch einen langen Leerlaufdienst, Heizfreigabe und unmittelbar
folgenden COMPB einen RX-Verlust erzeugen. Das setzt voraus, dass
zur letzten offenen Grenze im Timer1 noch genügend Zeichen ausstehen.
Die [früheren Mindestkosten von D](https://github.com/Nibbels/Repetier-Firmware/blob/9ba1fcd3ffa4f0ec5063ce81da873b265f6b9774/research/task0032-ports/parallel/d/grant_min.md)
sind Ausgangspunkt der Rechnung. Alle Werte sind CPU-Takte bei 16 MHz.

## Gemessener Ablauf

Vor N58 passt die unveränderte Folge von CALL bis zur ersten
Timer1-Auswahl bei +1.262 in keine der 31.658.020 bzw. 32.000.001
Startlagen in aligned und pause. Der kleinste Abstand ist 103.
Bezugsstelle ist jetzt CALL 0x1139c, Reglereintritt 0x3516a nach
18 Takten ohne Unterbrechung. Die [Bedingungen](grant_prefix.md)
schließen nur die zeitliche Verschiebung der dortigen Folge aus.

Zwischen N58 und N59 gibt es in pause keinen Regleraufruf. In
aligned beginnt er bei 156.066.079 mit 15 vorgemerkten TX-Bytes.
Die letzten vier Enden von N63 folgen bei +39 bis +1.959. Bis zur
ersten Heiz-CLI 0x2bcb0 verbraucht der Vordergrund allein 6.704
Takte. Abstand zum letzten Ende schon damit 4.745 Takte. Tatsächlich
kommen 328 RX, 1.171 TX, 2.492 Timer1 und 669 COMPB dazu. Erste
Heiz-CLI bei 156.077.443, zweite bei 156.087.409. Der nächste
TX-Kopf wird erst bei 156.102.107 veröffentlicht. Die Spur bestätigt
die vier Lesungen und Rückkehr vor der ersten CLI sowie den Start
von N64 erst nach der Bestätigung von N59.

## Untergrenze für einen anderen Verlauf mit bis zu 16 Restenden

Zeitnull ist der Eintritt in den Regler. Der unterbrechende Timer1
erreicht s unmittelbar vor der CLI 0x2c49e. Bis dahin sind alle k
vorherigen Abschlüsse seit Null intakt im Ring aufgenommen und die
RX-Interrupts beendet. Kein älterer Empfang offen, Empfänger frei bei
s. Ein noch fehlendes Zeichen muss **nach** s enden. Der erste
Abschluss liegt bei x mit 1 ≤ x ≤ 640, alle folgenden im Abstand
640 plus eventuellen Zusatzpausen. Keine neue Sendefreigabe bis
zum Ende des untersuchten Fensters.

[Der Graph](reloc_grant.py) rechnet auf beiden Bauwegen separat.
Die Angaben unten stammen vorerst aus dem Pilotgraphen. Eintritt
mit Sprung 8, RETI 5. Verschachtelte Vektoren werden getrennt
gerechnet. Kürzeste Pfade zur offenen Grenze und von dort zur
Rückkehr dürfen verschiedene Voraussetzungen haben. Die Summe
bleibt eine Untergrenze.

| Gebundener Weg | Untergrenze |
|---|---:|
| Erfolgreiche RX-Aufnahme mit beiden Stores | 82 |
| TX mit Schreiben von UDR0 | 74 |
| COMPB | 232 |
| Timer1 bis s bzw. ganzer Aufruf über diese Stelle | 219 / 397 |
| Zusätzlich über Aufruf von CmpCadence::level bei 0x1a5a0 | 339 / 517 |

Beim Eintritt in diesen Timer1 unmittelbar vor 0x2bcb0 müssen
mindestens 6.704 eigene Vordergrundtakte schon geleistet sein.
Verlangt wird ein durchgehendes COMPB-Raster von
4.096 ohne verlorene Flags. Ein schon fälliger B hat Vorrang vor RX.
Bis zum k-ten Ende hat es daher mindestens
max(0, ⌊640(k−1)/4.096⌋) bezahlte B gegeben. Der B **nach** s
wird nie berechnet. Der unterbrechende Timer1 führt in beiden
Fällen über die Prüfung der Z-Kadenz und bis s.

* Mit TX sind zwei frühere vollständige Leerlaufaufrufe über
  0x2c49e verlangt. Bei mindestens zehn TX-Schreibzugriffen gilt
  für k = 15 die Untergrenze
  6.704 + 740 + 794 + 339 + 1.230 + 464 = **10.271**.
* Ohne Anforderung an TX genügen drei frühere vollständige
  Leerlaufaufrufe jeweils über die Kadenzprüfung und 0x2c49e.
  Für k = 15 ergibt sich
  6.704 + 1.551 + 339 + 1.230 + 464 = **10.288**.

Minimiert wird s − 640k für alle k von 0 bis 15. In beiden Fällen
ist k = 15 maßgeblich. Bei erster Phase plus Summe der Zusatzpausen
bis 671 bzw. 688 muss jedes der höchstens 16 Enden spätestens bei s
liegen. Damit sind sämtliche ersten Phasen ohne weitere Pause
enthalten. Der jeweils nächste Takt überschreitet die Rechnung.
Bei nur neun angerechneten TX sinkt die erste Grenze auf 597, ohne
die Kadenzbedingung des letzten Timer1 auf 551.

## Wann die zehn TX nicht eigens vorausgesetzt werden müssen

Es gelten die [Bedingungen der Sendeprüfung](grant_bound.md).
Mindestens zehn ab Reglereintritt veröffentlichte Bytes bleiben bis
zum jeweiligen UDR-Schreiben im aktiven TX-Ring, UDRIE bleibt aktiv.
Bei noch ausstehender Übertragung liegen dieselben 4.163 möglichen
offenen Stellen an den gleichen projizierten Vordergrundpositionen
vor wie in der Messung. An diesen Stellen darf eine geänderte
Auswahl eine Unterbrechung einschieben. Eine gesperrte Stelle
nach RETI muss dabei einem eigenen Interrupt zugeordnet sein.
Keine künstlich eingefügten Sperren. Prüfen muss man das am selben
Reglerweg, die bloße Zahl der Vordergrundtakte genügt dafür nicht.

Bei höchstens neun Schreibzugriffen bleiben im günstigsten Fall
140 Stellen trotz der großzügig angesetzten 640 Takte erster
Nichtverfügbarkeit und neun weiteren frei gelegten Intervallen
unbedeckt. Zieht man selbst neun davon für TX ab, verbleiben
mindestens 131 verschiedene andere Auswahlen. Der kleinste der
sieben regulären Vektoren kostet 61. Damit liegt s schon hinter
6.704 + 131 × 61 = **14.695**. Diese Alternative wird nicht mit
der anderen Rechnung addiert.

## Wiederholung und Grenze

CPython mit NetworkX 3.4.2, NumPy und aktiven Assertions. Parameter
sind der Firmware-Checkout und der Ordner mit den geprüften
Dateien aligned, aligned.open und pause. Ihre SHA-256 sind im
Prüfer gebunden. Dazu für den lokalen Lauf `--pilot` mit dem
Verzeichnis RF2000-X44 und avr-objdump. Für `--pair` folgen
Commit, beide ZIP-Prüfsummen und beide Archive, Arduino vor Native.
Der Paarmodus prüft die Graphen. Den Inhaltsabgleich der Fahrten
mit den beiden Programmen muss zusätzlich [reloc_bound](reloc_bound.py)
bestätigen.

Die Rechnung liefert weder alle möglichen Ankunftszustände noch
eine allgemeine RX-Altersgrenze. Ein schon offener Empfang, ein
anderer Reglerzweig, ein kürzerer Fehlerpfad oder eine neue Sendung
nach ACK müssen separat beurteilt werden. Der beobachtete Verlauf
hat vier Restenden. Die sechzehn sind eine bedingte Rechnung.
