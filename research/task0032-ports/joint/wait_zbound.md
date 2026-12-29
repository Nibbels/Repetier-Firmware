# X44 · Timer1 vor CR von ACK16

**1.042 eigene Takte, erste Öffnung bei 165 und zehnte spätestens
bei 433** genügen auf dem vorbereiteten Z-Warteweg. Mit gesetztem
E-Flag ist 1.040 zu knapp. Die [Sensitivitätsrechnung](wait_chain.md)
mit 1.068 und 460 deckt die Abweichung ab. Der elfte Vergleich kann
zusätzlich noch mit **206 bzw. 184 gesperrten Takten** in das
betrachtete Fenster reichen.

## Welcher Weg geprüft wird

Null ist der Eintritt in die [Heizfunktion](wait_prior.md).
Der [Prüfer](wait_zbound.py) übernimmt `Waiting` aus
[wait_chain.py](wait_chain.py) für negative Z-Richtung mit
Ziel −400, Istwert null, Schwelle 320, belegter ruhender Queue,
Stufe 15 und vorbereitetem Wert 1.000 an `0x462`. Die Motoren sind
bereit. Es gibt keinen Direktfahrauftrag, keine Restwartezeit des
Schritttimers, kein gesetztes Terminalbyte und keine Z-Flanke.
Die Gutschriften 11 bis 15 liegen bei 33.011 bis 45.015 in
Schritten von 3.001. Das setzt vor der ersten davon 30.010 Takte
voraus. Bei TOP 3.000 passen dazu anschließend 48.016 bei −2.961
und 51.017 bei +40. Die Versuche beginnen einzeln vorbereitet.
Ob der Druck diesen Zustand erreicht, bleibt offen.

Es gelten die Takt- und Auswahlregeln des Zwei-Aufruf-Versuchs.
Einschübe müssen Register, SREG, Stack und die für diesen Weg noch
benötigten Eingaben erhalten. Variabel sind der laufende Timer1
und die gelesenen Bits OCIE0A an `0xe7aa` und OCF0A an `0xe7b2`.
Für die Rechnung bleiben B und Überlauf freigegeben. Keine fremden
Timer1-Zugriffe, verdeckten Treffer, zusammengefallenen Flags oder
zusätzlichen Interruptquellen. Timer3 läuft ohne Fristablauf.

## Ausführung auf den vier Programmen

Zeiten ab Vektorauswahl einschließlich Eintritt und Sprung, ohne
eingeschobene Dienste. Die letzte Spalte begrenzt die gesamte
Verzögerung vom Treffer bis zur letzten Zählerprobe zusätzlich zu
den dort verbrauchten eigenen Takten.

| OCIE0A | OCF0A | Bis RETI | Erste | Zehnte | Letzte | Probe `0xe83c` | Verzögerung bis TOP 3.000 |
|---|---|---:|---:|---:|---:|---:|---:|
| aus | egal | 1.038 | 165 | 430 | 430 | 926 | 1.946 |
| an | aus | 1.040 | 165 | 432 | 432 | 928 | 1.944 |
| an | an | 1.042 | 165 | 433 | 434 | 930 | 1.942 |

Die ersten drei Stellen liegen bei 165, 166 und 167. Bei gesetztem
E-Flag und aktiver Maske kommt `0xe7ba` bei 176 hinzu. Die übrigen
sieben Stellen liegen bei 230, 231 und 428 bis 432, jeweils um
d = −2, 0 oder +2 entsprechend der Tabellenzeile versetzt. Ab der
letzten Stelle verbleiben immer 608 eigene gesperrte Takte.
Ein dort gewählter Dienst endet vor diesen 608 Takten.

Je Gutschrift und Zeile prüft der Lauf die unverzögerte Ausführung,
die Grenzverzögerung und einen Takt mehr. Die letzte Probe liefert
an der Grenze 2.872. Mit Zuschlag 128 bleibt TOP 3.000. Bei 2.873
steigt TOP tatsächlich auf 3.001. Die Befehlszeiten der 45 ganzen
Aufrufe pro Bild werden unabhängig nachgerechnet.

Ein Dienst kann auch erst nach einer früheren Probe Zeit verbrauchen.
Deshalb variiert der Prüfer die drei gelesenen TCNT1-Werte einzeln
über jeweils 0 bis 2.872. Die Proben erfolgen bei 290 + d, 753 + d
und 928 + d eigenen Takten. Die Abschnitte reichen von `0x31128`
bis `0xec1a`, von `0x31008` bis `0xe83c` und von dort bis zur
Rückkehr. Am jeweiligen Ende stimmen Register, SREG, Stackzeiger,
aktiver Stack und Speicher bis `0x1fff` überein. Ausgenommen sind
die beiden Timer0-Eingaben und TCNT1 selbst. Die Ausführung prüft
auch die Adress- und Taktfolge. Bei Gleichheit an der letzten Probe
entfällt ein MOVW bei gleicher Dauer und gleichem Ergebnis.
Identische Ein- und Ausgänge mit identischen Vergleichsspuren
werden nur einmal geprüft. Es bleiben (10 + 5 + 5) × 2.873 =
**57.460 Abschnitte je Programm**. Selbst 45.015 + 2.872 liegt
unter den 51.017 Takten der späteren Flanke.

## Wie viel Zeit die Einschübe erhalten

Beim ersten Vergleich bei −17.966 dürfen kein früherer Timer1 und
kein älteres B ausstehen oder laufen. Ein älterer Überlauf O ist
zulässig. Ab jedem Vergleich kann noch ein einzelner nicht
verschachtelter Dienst laufen. Danach muss Timer1 an der nächsten
freien Vordergrundstelle gewinnen. Bis dahin setzen wir höchstens
163 eigene Vordergrundtakte einschließlich der Sperre nach RETI
an. **Vor Reglerbeginn ist das eine zusätzliche Voraussetzung.**
Innerhalb von Timer1 muss nach jedem RETI die jeweils nächste
ausgewiesene Stelle wieder wählbar sein.

Die Dienstgrenzen einschließlich RETI sind 231 für autonomes
COMPA (A), 691 für PWM (B) mit freier Timer3-Probe, 111 für O,
82 für RX und 74 für TX. Es gelten der [autonome E-Abstand](../advance/spacing.md)
bei Intervall 36 ohne Wiederanlauf und das [warme Raster](pwmprice.md).
Bis zur ersten Wiederholung von A, B oder O belegen der anfängliche
Restdienst und bis zu elf Auswahlen höchstens zwölf Plätze. Damit
beträgt die Verzögerung höchstens

**163 + 231 + 691 + 111 + 9 × 82 = 1.934 Takte.**

Bis zum Ende aller Einschübe an der letzten Öffnung sind das
höchstens 434 + 1.934 = 2.368 Takte ab Treffer. Nach dem ersten
A-RETI bleiben davon höchstens 2.368 − 231 = 2.137, da der ganze
A-Platz reserviert war. Die 2.321 Takte bis zum nächsten Flag
passen nicht hinein. Das gilt auch für ein anfangs laufendes A.
Der vorläufige TOP 61.000 wird bereits bei 160 eigenen Takten
geschrieben. Die letzte Probe bleibt bei höchstens 2.864, acht
Takte unter der Grenze. RETI liegt spätestens bei 1.042 + 1.934 =
2.976 und damit 25 Takte vor dem nächsten Vergleich.

### Ausschluss einer zweiten Auswahl von B oder O

Die Vergleiche 11 bis 15 liegen bei −17.966, −14.965, −11.964,
−8.963 und −5.962. Das Raster liefert B bei −17.664, −13.568,
−9.472 und −5.376, O bei −13.632. Für jeden Vergleich bis zum
ersten möglichen Widerspruch genügt die obige Grenze von 2.368.

* Bei 11 ist ein altes O bereits vor der ersten Stelle fällig.
  Nur A und B haben Vorrang. Spätestens mit der dritten Stelle
  ist O bedient und bis −17.966 + 167 + 1.934 = **−15.865**
  beendet. Das nächste O folgt erst 4.334 Takte nach Vergleich 11.
  B bei +302 ist spätestens vor den letzten fünf Stellen fällig,
  deren erste frühestens bei +426 liegt. Es kann nur A unterliegen.
  B endet spätestens bei −17.966 + 2.976 − 608 = **−15.598**.
* Bei 12 gibt es deshalb kein älteres B. Ein neues B kann bis
  Vergleich 13 warten. Bei 13 und 14 liegen die jeweils nächsten
  B-Treffer erst bei +2.492 bzw. +3.587. Ein mitgebrachtes B
  gewinnt spätestens an der zweiten Stelle.
* Bei 15 ist somit kein altes B mehr offen. Das erste folgt bei
  +586, ein weiteres erst 4.096 Takte später. Auch O wiederholt
  sich im betrachteten Rest nicht.

Damit gilt die Verzögerungsgrenze schrittweise für alle fünf
Vergleiche. Der elfte Aufruf kehrt spätestens bei **−14.990**
zurück. Bei −15.196 und −15.174 sind altes O und erstes B sicher
erledigt. Bis −3.090 bleiben höchstens drei B, ein O, vier volle
Timer1 und gegebenenfalls der gesperrte Rest des elften Aufrufs.

## Anwendung auf die Sendezeit

Bis zur zehnten Stelle vergehen ab der ersten höchstens
433 − 165 + 231 + 691 + 111 + 6 × 82 = **1.793 Takte**.
Bleibt TX ständig wählbar, wären für zehn andere Auswahlen
mindestens sieben RX nötig. Bei bis zu drei schon fertigen Bytes
brauchen vier weitere Abschlüsse mindestens 1.920 Takte.
Die [Gegenproben](wait_zbound_test.py) setzen in die ursprüngliche
Vier-Aufruf-Rechnung 1.042 und 433 ein. Sie ergibt höchstens 11.942
Takte. **Diese Einzelrechnung enthält den möglichen Rest des
elften Aufrufs noch nicht.**

## Wiederholung

Der Prüfer verwendet [die Referenzeingaben](../solo_auto.md#wiederholen)
mit aktiven Assertions und vier Programmarchiven in der Reihenfolge
2995, 1431, 3000, 1436. Die Berichte und 613 abgerufenen
Befehlsadressen stimmen überein. SHA-256 der JSON-Zeile mit
Zeilenumbruch ist
`90a26c77cfdbfb330b3fbbcd350d948b4943a0fc25bbae0351b2e03c1aaf25ca`.

`prepared=True`, `conditional=True`, `runHistory=False`,
`physicalAcceptance=False`, `releaseProof=False`.
