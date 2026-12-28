# Solo X44 · Die TX-Stelle 0xda94 in double

**Die [Gegenprobe mit 1.301 Takten](solo_split_slot.md) vereinigt
unvereinbare Entscheidungen.** An 0xda94 genügen für COMPB und Überlauf
gemeinsam die ersten zulässigen Auswahlen ab Takt 1.284. Für den Zweig
der laufenden Direktfahrt genügt 1.197. Bei anfangs ausgeschaltetem
COMPA und einem kurzen COMPB kann dieser im Direktzweig sogar ab Takt 1
fällig sein.

Der [Prüfer](solo_split_origin.py) betrachtet ausschließlich die TX-Auswahl
vor der CLI bei 0xda94. Alle Bedingungen für die erste Empfangslücke aus
der [Phasenrechnung](solo_split_phase.md) bleiben bestehen, einschließlich
der Abstandsbedingung für autonome COMPA und der gültigen Objekte und
Register. Die unteren Grenzen für COMPB und Überlauf werden hier neu
berechnet.

## Warum der bisherige Pfad entfällt

Die alte Folge mit 9, 370 und 877 eigenen Takten bis zu den ersten drei
Auswahlen erreicht über 0xdc1a den Richtungsvergleich bei 0xdc22.
Die [Eigentümerprüfung](solo_split_direct.md) hat an dieser Stelle
bereits den Wert 0xff bewiesen. Doch auf dem langen Weg müssten die
beiden früheren Vergleiche bei 0x1d9dc und 0x1d99e den Wert 1 für einen
Warteschlangenauftrag sehen. Der Eigentümer bleibt während der gesperrten
Entscheidung unverändert. Damit sind die Sprünge nach 0x1d9ea und
0x1d9c2 zwingend. Allein das verkürzt die betreffende Folge auf 9, 321
und 828. Mit dem alten COMPB-Einstieg von 73 Takten ergeben sich
`84 + 234 + 73 + 828 + 33 = 1.252`.

Im selben Aufruf bleiben die Masken für Scan und überwachte Bewegung
in r11 und r28 erhalten. Beide Z-Tests lesen dasselbe Richtungsbit 6.
Vier zwischenzeitliche Schreibstellen können nur Bit 4 oder 5 entfernen.
Für den indirekten Zugriff bei 0x37674 gilt die bisherige Trennung von
Pinregister und Bewegungsdaten. Der Prüfer trennt die acht Kombinationen
der drei Entscheidungen.

Alle Wege ohne die Kante 0xdc1a nach 0xdc1c werden separat erfasst.
Nur über einen bereits aktiven Warteschlangenauftrag bleibt die Sperre
zwischen den wiederholten Abfragen von Bremsstopp und Pause geschlossen.
Hier müssen beide Tests jeweils übereinstimmen. Das gilt auch für die
beiden Abfragen derselben Auftragsphase in r28. Der offene Leerlaufweg
bleibt ohne diese Einschränkungen.

| Wege ab 0xda94 | Zeitfolgen | Späteste UDR0-Lesungen | Letzte benötigte Auswahl | Ausreichende gemeinsame Timerphasen |
|---|---:|---|---:|---:|
| Laufende Direktfahrt über 0xdc1c | 31 | 1.145 / 1.229 | 1.196 | 11.536 |
| Übrige Wege | 42 | 1.140 / 1.233 / 1.316 | 1.283 | 11.188 |

## Wann ein früher COMPB zulässig ist

Vor 0xda94 gibt es bereits zwei Auswahlen bei 0xda90 und 0xda92. Ein
durchgehend ausstehender TX müsste dort einem anderen Dienst den Vorrang
lassen oder schon früher laufen. Ein neu fällig werdender TX bleibt
möglich. Eine bereits sichtbare, freigegebene COMPA hätte Vorrang vor TX.

Für die erste Auswahl nach neun eigenen Takten muss die E-Abfrage positiv
ausfallen. TX schreibt weder die Timermaske noch das Vergleichsziel.
Bis zu dieser Öffnung vergehen ab TX höchstens 84 + 9 Takte. Bei
Überlaufphase p = 4.033 erscheint das COMPB-Flag bei Takt 1. Ein
gleichzeitig freigegebenes COMPA-Flag kann im selben Timer0-Raster
bis dahin nur bei Takt 1 oder 65 neu erscheinen. Dafür müsste OCR0A
gleich OCR0B oder um eins größer modulo 256 sein. Das ist eine
notwendige Zeitbedingung. Ob der vorherige Betrieb die Kombination
erzeugt, bleibt offen.

Die 73 Takte der alten Gegenprobe umfassten nur den Einstieg. Selbst
der kürzeste Weg im [kurzen COMPB-Graphen](solo_split_pwm.md)
kostet 232 Takte. In der neuen Abschätzung erreicht die dritte Öffnung
im Direktzweig nach der E-Abfrage noch bis zu 796 eigene Takte.
`84 + 234 + 232 + 796 + 33 = 1.379` reicht für die strikte Grenze 1.280
weiterhin nicht. Eine tatsächliche Überschreitung ist damit nicht belegt.

**Ist OCIE0A bei TX gelöscht**, entfällt die E-Öffnung. Keine der
19 verbleibenden Direktfolgen erreicht eine Neufreigabe im untersuchten
Präfix. Für einen COMPB bis 322 Takte und einen Überlauf bis 85 reichen
alle 15.983 Phasen p von 402 bis 16.384. Das schließt p = 4.033 ein.
Dort ist der Überlauf noch fern. Selbst mit COMPB vor RX liegt die
erste Lesung spätestens bei `84 + 792 + 322 + 33 = 1.231`. Bei einem
COMPB bis 604 bleiben 13.483 Phasen ausreichend, p = 4.033 ist offen.
Beide Aussagen setzen jeweils die [geprüfte COMPB-Klasse](solo_split_pwm.md)
voraus.

## Wiederholung

Nach dem [lokalen Bau](solo_split.md#wiederholung) mit exportiertem OBJDUMP ausführen.

```sh
python3 -B "$R/solo_split_origin.py" "$CURRENT" "$g/double"
```

Der Befund gilt für das Versuchsbild bis zur ersten Empfangslücke.
`releaseProof=False`.
