# X44 · Anzahlen und Eigenzeiten von COMPA, COMPB, Überlauf und RX

**Jede neue COMPA-Freigabe darf eine weitere Auswahl kosten.** Im
[Sendefenster](wait_activecharge.md) gehört diese Freigabe zum
ausführenden Timer1. Für COMPB reicht ein Preis von 839 Takten je
Platz der Obergrenze, obwohl ein einzelner Dienst länger dauern kann.
Damit ist die breitere Rechnung mit 262, 850, 87 und 82 Takten unter
den folgenden Voraussetzungen gedeckt.

## Präfixe ab einer Vordergrundgrenze

Arduino #2995, CPU wach, keine laufende ISR am Anfang. Für jedes
Präfix von t CPU-Takten zählen auch die Auswahlen am Rand und die
volle Eigenzeit eines erst begonnenen Dienstes bis einschließlich RETI.
Die Eintrittszeit einschließlich JMP beträgt acht Takte. Sei r die
Zahl der ausgeführten STS bei `0x2ee72` im selben Präfix.

| Dienst | Höchstens so viele Auswahlen | Obergrenze für die Summe der Eigenzeiten |
|---|---:|---:|
| A | a = 1 + ⌊t / 2.470⌋ + r | 231 a |
| B | n = 2 + ⌊t / 4.096⌋ | 576 n + 526 ⌈n / 32⌉ |
| Überlauf | o = 2 + ⌊t / 16.384⌋ | 85 o |
| RX | u = 4 + ⌊t / 640⌋ | 82 u |

Es gelten die [V2-Betriebsbedingungen](wait_activedirect.md) mit
intakten Objekten, Stack, Registern und exklusivem Zugriff der geprüften
Schreiber. Keine Neuinitialisierung oder fremden Registerzugriffe.
Timer0 läuft im Normalmodus mit Teiler 64, Timer3 mit Teiler 256.
Vergleichsflags erscheinen einen Timer-Tick nach Gleichheit, TOV0 beim
Überlauf. Ein gesetztes Flag bleibt bis zur Quittierung erhalten.
Es gelten die [Timerannahmen](https://github.com/Nibbels/Repetier-Firmware/blob/1b16d0320fe91624862b47eaf07987b5c74c0f00/tools/task0032/avr_peripherals.py)
zu eindeutigen Schreib- und Löschzeitpunkten. Keine Heizabschaltung,
kein direkter Stopp über die Tastatur. Nur Timer1 lässt andere Dienste
ein und sperrt sich selbst. Zulässig sind die Vektoren 17, 21, 22,
23, 25 und 26. Timer1 und TX werden separat abgerechnet.

## Was ein Neustart des Extrudertimers ändert

Bei festem I = 36 ab abgeschlossenem Reset oder gleichwertigem
gültigem Anfangszustand bleiben als Rest nur 0, 36 und 40.
Der [Schreiberprüfer](../solo_auto_cooldown.py) verfolgt dabei auch
die Subtraktion im Startpfad. Vollständige Transaktionen unter
Interruptsperre, kein Intervallwechsel, kein freigegebener fälliger
Heizvergleich bei der A-Probe. Die
[Wege bis RETI](../solo_pair.py) kosten dann höchstens 233 abzüglich
zweier Reservetakte, einschließlich des Pulses mit acht Durchläufen.

Für ein durchgehend freigegebenes A gilt ab sichtbarem Flag die
[erneut berechnete Antwortzeit](../solo_steady_timer0.py) von höchstens
3.963 bis zur Auswahl. Das setzt auch für ein bereits anstehendes A
die normalen Timer1-Eintritte mit Öffnung voraus, ohne vorzeitige
Rückkehr wegen mechanischer Blockade oder Terminalzustand. Die
Vordergrundrechnung enthält die EEPROM-Zuschläge. Mit neun Takten
bis zur Freigabe eines beibehaltenen Ziels und selbst mit 262 für
A bleibt die Summe unter 255 × 64. Bis zur Neuprogrammierung
oder Sperre kann das alte Ziel daher keine zweite Gleichheit bilden.

Ohne Neufreigabe muss das vorige A den nächsten Vergleich selbst
programmiert haben. Sonst bleibt OCIE0A gelöscht. Der
[Mindestabstand](../advance/spacing.md) ab Auswahl beträgt
101 + 37 × 64 + 1 = 2.470. Bei k Auswahlen lassen sich höchstens r
der k − 1 Zwischenräume durch eine Neufreigabe verkürzen. Also
t ≥ (k − 1 − r) × 2.470. Der erste Dienst darf sofort beginnen.
Ein Neustart mit altem Ziel erhält dieselbe Reserve wie einer mit
neuem Ziel.

Die [Prüfung](wait_activequota.py) findet 19 Timer1-Kontexte des STS.
Vom ersten Löschen bei `0x2ee10` bis zum STS ist keine Auswahl
möglich. Es gibt keinen Ausgang an diesem STS vorbei. Die beiden
[blockierenden Schleifen](wait_activeblock.md) enthalten im Vordergrund
keinen solchen Zugriff. Das gilt auch für die
[zwei Temperaturfenster](wait_activegap_tx.py), deren geprüfte
Befehlsmenge STS ausschließt. Außerhalb dieser Abschnitte müssen
Freigaben aus dem Vordergrund zu r addiert werden.

## COMPB auch bei verspäteter Fortschaltung

Der Startwert von OCR0B ist 64. Der einzige spätere direkte Schreiber
addiert bei `0xdeec` stets 64 modulo 256. Die
[Prüfung im verknüpften Bild](../solo_tx_grid.py) bestätigt genau eine
Fortschaltung je vollständigem B. Relativ zum Überlauf können neue
B-Flags damit nur bei 64, 4.160, 8.256 oder 12.352 entstehen.
Auch bei einem verpassten Termin oder einem erneuten Treffer des
alten Ziels liegen zwei solcher Zeitpunkte mindestens 4.096 Takte
auseinander. Für B und Überlauf zählen jeweils ein altes Flag
und ein neuer Treffer am linken Rand. Das belegt keine rechtzeitige
Bedienung und keinen verlustfreien Timerbetrieb.

Im Graphen mit 17.013 Zuständen enden alle gewerteten Wege bei RETI.
Ausgenommen sind Aufrufe von `failHeaterLease()` und
`PrintLine::stopDirectMove()`. Der Heizrahmen verlangt den alten
Zählerstand null. Die Tastenabfrage benötigt Bit 2 nach dem einzigen
Inkrement um zwei. Beides zusammen ist ausgeschlossen. X24, die
übrigen Tastenwege und die ADC-Kanalauswahl bleiben offen.

| Aufrufe von `synchronizeHeaterSamples()` höchstens | Ohne ADC-Veröffentlichung | Mit Veröffentlichung |
|---:|---:|---:|
| 0 | 576 | 822 |
| 1 | 576 | 962 |
| 2 | 576 | 1.102 |
| 3, Gegenprobe ohne Überlaufgrenze | 576 | 1.193 |

Jeder Aufruf erfordert TOV3 und löscht das Flag bei `0xd1fa`.
Selbst die uneingeschränkte B-Dauer von 1.567 liegt unter einer
Timer3-Periode. Ein altes Flag und ein neuer Überlauf erlauben daher
höchstens zwei Aufrufe. Der [ADC-Zähler](../solo_tx_heater.py)
bleibt stehen, steigt um eins oder wird bei der 32. Probe nach der
Veröffentlichung auf null gesetzt. Aus jedem gültigen Anfangsstand
0 bis 31 ergeben sich höchstens ⌈n / 32⌉ Veröffentlichungen.

Für n ≥ 2 gilt ⌈n / 32⌉ ≤ n / 2. Das ergibt **839 n**. Ab
n ≥ 4, also t ≥ 8.192, reichen **707,5 n** und damit auch 740 n.
Davor erlaubt die breitere Zählung mit zwei A vor dem Zuschlag r
zusammen höchstens 26 Dienste vor diesem Zuschlag. Die engere
Zeitrechnung für 98 Stellen kann deshalb oberhalb von 8.192 mit
740 arbeiten, sofern sie kürzere Präfixe gesondert behandelt.

## Überlauf und Empfang

Die [Vektorprüfung](wait_counts.py) ergibt 80 oder 85 Takte für den
Überlauf und 66, 66, 79 oder 82 für RX. Jeder RX-Pfad liest UDR0
bis einschließlich Takt 33. Bei normalem durchgehendem 8N1-Empfang
mit UBRR0 = 3 dürfen drei fertige Bytes warten. Neu eintreffende
Byteenden müssen mindestens 640 Takte auseinanderliegen, das erste
darf am linken Rand liegen. Die Baudrateneinstellung allein garantiert
diesen Abstand eines externen Senders nicht.

## Wiederholung

Mit aktiven Assertions, NetworkX 3.4.2 und den
[Referenzeingaben](wait_activedirect.md) ab `research/task0032-ports`.
Kein Fahrtreplay und keine Hardwarefreigabe. Die Gültigkeit der
Anfangszustände im gesamten Druck bleibt separat zu belegen.

```sh
python3 -B -m unittest joint.wait_activequota_test
python3 -B joint/wait_activequota.py "$SOURCE" "$W/2995.zip" | tail -1 | sha256sum
```

SHA-256 der letzten Zeile einschließlich LF
`fb43619bb5ea7619bacf0fe644efd8f479c3f7eee376e74f221fe264f7c1eae4`.
