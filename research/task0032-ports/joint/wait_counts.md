# X44 · Welche alten Dienste vor CR von ACK16 mitzählen

Von **−15.196 bis −3.090** kosten COMPA, COMPB, Überlauf und
Empfang zusammen höchstens **4.598 CPU-Takte in 32 Diensten**.
Ein durchgehend wählbarer TX kann im geprüften Z-Warteweg nicht
an allen zehn Stellen anderen Diensten unterliegen. Dafür dürfen
jetzt **zwei** COMPB im selben Aufruf gewinnen. Die beiden Aussagen
brauchen keine feste Zahl früherer Timer1-Aufrufe.

Für x von 1 bis 10 endet LF von ACK15 [spätestens bei
−15.196](wait_chain.md). Der [Prüfer](wait_counts.py) verwendet den
[vorbereiteten Zustand](wait_prior.md) bei −3.090 als rechtes Ende.
Null ist der Eintritt in die Heizfunktion. Die Zahlen beschränken die
Vorgeschichte, falls sie diesen Zustand erreicht. Sie beweisen
weder eine Fahrt noch die Erreichbarkeit des Zustands.

## Geltungsbereich

Die Zeitgrenzen sind an **RF2000-X44, Arduino #2995** gebunden.
Es gelten die Eigentümer-, Stack-, Start- und Betriebsbedingungen
des [laufenden Timer0](../solo_timer_chunks.md) ohne mechanischen
Rückweg, Abschaltung oder Reset. Alte Timerflags dürfen aus
diesem Betrieb stammen. Ein beliebiger Speicherabzug genügt nicht.
Die CPU ist wach, die Interruptannahme einschließlich Sprung kostet
acht Takte. Nur Timer1 lässt fremde Dienste zu und sperrt sich
selbst. Im betrachteten Fenster sind nur die Vektoren 17, 21, 22,
23, 25 und 26 zugelassen. Am rechten Ende läuft der Vordergrund,
ohne offenen Timer0-Dienst.

Für COMPA gelten die [autonomen E-Abstände](../advance/spacing.md)
bei I = 36 einschließlich des Wartens nach Richtungswechsel. Kein
kurzer geerbter Rest oder erneuter Start zwischen den gezählten
Auswahlen. Für den Preis von 231 gelten die [normalen
COMPA-Wege](timer.md) ohne fällige Heizstörung. Die Preise für
COMPB verwenden die [Betriebsbedingungen des PWM-Graphen](pwmprice.md),
insbesondere freie Tasten mit passendem Tastenzustand, X24 aus,
gültigen ADC-Kanal, intakte Heizfrist und keine Direktfahrt. Eine
freie Timer3-Probe ist für die hier abgerechneten B entbehrlich.

## Zeit und Zahl der Dienste

Jeder angeschnittene Dienst kostet vorsichtshalber seine gesamte
Zeit bis einschließlich RETI. Ein beim Schnitt schon gesetztes Flag
zählt bei seiner Bedienung. Die folgenden Grenzen gelten auch für
Teilfenster mit späterem Beginn.

| Dienst | Höchstzahl | Takte je Dienst | Summe |
|---|---:|---|---:|
| A, autonomes COMPA | 5 | 231 | 1.155 |
| B, COMPB | 4 | 423, 354, 354, 423 | 1.554 |
| O, Überlauf | 1 | 85 | 85 |
| RX | 22 | 82 | 1.804 |

**A.** Ab einer Auswahl sind bis zur nächsten mindestens
101 + 37 × 64 + 1 = 2.470 Takte nötig. Einschließlich eines
laufenden A liegt die erste zu berechnende Auswahl frühestens
231 Takte vor dem Schnitt. 12.106 + 231 = 12.337 sind weniger
als fünf Abstände mit zusammen 12.350 Takten.

**O.** Bei TCNT0 = 213 an Takt null und Teiler 64 liegen die
letzten Umschläge bei −30.016 und −13.632. Für den älteren
vergehen bis zum Schnitt 14.820 Takte. Die wiederholte
[Kurvenrechnung](../solo_timer_chunks.md) liefert ohne
mechanischen Rückweg höchstens 14.473 bis zur Quittung.
Selbst zuzüglich des ganzen Dienstes von 85 Takten ist er vorbei.
Die allgemeinere Grenze 14.779 für eine neue Sperre würde dafür
nicht genügen.

**B.** Bei OCR0B = 192 wird das nächste Flag bei −1.280 sichtbar,
einen Timer0-Tick nach der Gleichheit. Alle Vorgänger liegen
4.096 Takte auseinander. Das bisherige Raster garantiert die
Fortschaltung vor 4.032 Takten. Mit weiteren 1.567 Takten bis RETI
ist selbst der Dienst zu −21.760 spätestens bei −16.161 vorbei.
Der Dienst zu −17.664 darf dagegen noch ausstehen oder laufen.

| B-Flag | OCR0B vor Dienst | Alter Heizzähler | Neuer Heizzähler | Takte |
|---:|---:|---:|---:|---:|
| −21.760 | 128 | 2 | 4 | 423 |
| −17.664 | 192 | 4 | 6 | 423 |
| −13.568 | 0 | 6 | 8 | 354 |
| −9.472 | 64 | 8 | 10 | 354 |
| −5.376 | 128 | 10 | 12 | 423 |

Die erste Zeile dient nur der zusätzlichen Rechnung unten. Jeder
vollständige B erhöht [den Heizzähler](../solo_tx_grid.md) um zwei.
Der vorbereitete Wert zwölf bei `0x04fb` schließt daher den
Rahmenanfang über `0xdf3a` für alle fünf Dienste aus. Der
Probenzähler bei `0x04cd` steht auf sechs. Er bleibt bei einem
Aussetzer stehen und steigt sonst um eins. Nach Veröffentlichung
stünde er bei null. Selbst bei fünf Erfolgen ließe sich von einer
Rücksetzung in diesen fünf Diensten aus die sechs nicht erreichen.

Die Rechnung sperrt im Graphen mit 17.013 Zuständen einmal den
Veröffentlichungsweg bei `0xe0c8` und unabhängig davon die
Rücksetzung bei `0xe102`. Nur vollständige Wege bis zum
ursprünglichen RETI zählen. Beide Rechnungen ergeben auch ohne
den Filter für Ereigniskombinationen 356, 356, 425 und 425
Takte für OCR0B = 0, 64, 128 und 192. Davon gehen die zwei
zusätzlichen Eintrittstakte der Graphrechnung ab. Bit 2 des neuen
Heizzählers entscheidet über die Tastensuche.

**RX.** Ein Byte braucht 640 Takte, vom erkannten Start bis zum
Abschluss 608. Mit bis zu zwei fertigen Bytes im FIFO dürfen
19 weitere Abschlüsse ins Fenster fallen. Bei drei fertigen Bytes
ist auch das Schieberegister besetzt. Der erste neue Abschluss
kann dann frühestens 608 Takte später liegen, also sind es nur
18 weitere. In beiden Fällen zählen höchstens 21 Bytes und ein
gerade laufender RX. Die [Vektorpfade](../solo_guard_vectors.py)
kosten 66, 66, 79 oder 82 Takte und lesen UDR0 nach 33.

## Zehn Öffnungen bei wartendem TX

Vorausgesetzt sind die [einzeln wählbaren Stellen](wait_chain.md)
mit höchstens 267 eigenen Takten zwischen erster und zehnter
Öffnung. Keine frühere fremde Bedienung läuft bei der ersten
Stelle noch. Bis zum ersten wiederholten A, dritten B oder der
zehnten Stelle gibt es höchstens neun vorherige Auswahlen.
Die teuerste Belegung dieser neun Plätze kostet zusammen mit
den eigenen Takten höchstens

**267 + 231 + 2 × 423 + 85 + 5 × 82 = 1.839 Takte.**

Ein zweites A bräuchte mindestens 2.470 Takte. Bei B kann ein
altes Flag warten. Die beiden weiteren Treffer für ein drittes
B bräuchten mindestens 4.096 Takte. Ein zweites O scheidet
bereits im gesamten Fenster aus. Würden alle zehn Stellen einem
wartenden TX entgehen, müssten also wenigstens sechs RX gewinnen.

Mit zwei fertigen Bytes und sofortigem erstem Neuabschluss wäre
die sechste Auswahl frühestens nach 3 × 640 = 1.920 Takten möglich.
Bei drei fertigen Bytes genügen als Untergrenze schon
608 + 2 × 640 = **1.888**. Der strikte Vergleich hält auch für
48 zusätzliche eigene Takte, also insbesondere bis zur zehnten
Stelle des [Wartewegs mit E-Flag](wait_zbound.md). Bei weiteren
49 Takten liefert diese Rechnung keine Entscheidung.

## Optionaler längerer Vorlauf bis Vergleich 11

Das beim [elften Vergleich](wait_zbound.md) vorausgesetzte Fehlen
eines alten B folgt, wenn die normale autonome A-Folge bereits ab
−25.856 einschließlich eines laufenden Dienstes gilt. Insbesondere
darf es bis −17.966 keine neue Freigabe und keinen mechanischen
Timer1-Rückweg geben. Die Kurven für diesen längeren Vorlauf
erlauben auch den bisher berücksichtigten Vektor 32. Die übrigen
Voraussetzungen für Timer1, darunter der fehlende ältere Timer1
bei Vergleich 11 selbst, bleiben bestehen.

Vom Flag bei −21.760 bis zum Vergleich bei −17.966 vergehen 3.794
Takte. Ist bei diesem Flag sein Vorgänger noch aktiv, beginnt die
Rechnung beim Vorgängerflag bei −25.856. Bis zur Zielauswahl
wartet B durchgängig oder der Vorgänger läuft noch. Wie in der
[Rechnung mit angeschnittenen Diensten](../solo_timer_carry.md)
kann kein frischer Timer1 die ersten drei offenen Stellen
durchlaufen. Dazu wäre selbst bei einem verdrängenden B die
Folge A, B, A nötig. Dafür reichen 231 + 1.567 + 2 < 2.470 nicht.

| Fall | Horizont | A | weiteres B ab Schnitt | Offene Befehle Timer1 / Vordergrund | Fragment | Endstück | Vordergrund |
|---|---:|---:|---:|---|---:|---:|---:|
| Direkt | 3.794 | 2 | 0 | 3 / 4 | 1.814 | 1.383 | 1.002 |
| Vorgänger läuft | 7.890 | 4 | 1 | 6 / 7 | 1.910 | 1.910 | 1.008 |

Die A-Zahl ergibt sich wie oben aus dem Horizont zuzüglich 231.
Ein offener Befehl für den Anschnitt und je einer pro A oder
verdrängendem B genügen in Timer1. Im Vordergrund kommt eine
Rückkehr aus dem alten Timer1 hinzu. Die rohe Vordergrundkurve
genügt wegen der ausgeschlossenen Freigaben. Es zählt das Maximum
aus Fragment oder Endstück plus Vordergrund plus 404 für den
letzten Timer1-Eintritt. Dazu kommen 111 für einen laufenden
niedrigeren Dienst, sechs für einen begonnenen Befehl, alle A,
der volle Zielpreis von 423 und im zweiten Fall die Kosten für
den Vorgänger und einen noch älteren angeschnittenen B. In zwei
aufeinanderfolgenden B gibt es höchstens eine Veröffentlichung,
daher genügen 1.402 + 690.

* Direkt ergeben 111 + 6 + 2 × 231 + 423 + 1.383 + 1.002 + 404
  zusammen **3.791**.
* Beim laufenden Vorgänger ergeben 111 + 6 + 4 × 231 + 423 +
  1.402 + 690 + 1.910 + 1.008 + 404 abzüglich 4.096 noch **2.782**.

Das alte B ist somit spätestens bei **−17.969** fertig. Die
Reserve beträgt nur drei Takte. Diese Folgerung verlangt mehr
Vorgeschichte als die Summenrechnung. Sie setzt keine bestimmte
Ausführung von Timer1 Nummer 10 voraus.

## Wiederholung

Ab `research/task0032-ports` mit aktiven Assertions und den
[gebundenen Eingaben](../solo_auto.md#wiederholen) ausführen.

```sh
python3 -B -m unittest joint.wait_counts_test
python3 -B joint/wait_counts.py "$W/source" "$W/observer" "$W/2995.zip"
```

`bounds()` und `before11()` sind die beiden reinen Rechnungen.
`service()` teilt den PWM-Graphen mit [wait_series.py](wait_series.py).
Der vollständige Einzelaufruf prüft zusätzlich die Vektoren,
den rechten Anfangszustand und die Timerkurven. Er schreibt
eine sortierte JSON-Zeile auf stdout und die Graphmeldungen auf
stderr. Andere Bilder brauchen dieselben Dienst- und Zeitgrenzen
aus einer gesonderten Prüfung.

`conditional=True`, `prepared=True`, `runHistory=False`,
`physicalAcceptance=False`, `releaseProof=False`.
