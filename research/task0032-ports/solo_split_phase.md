# Solo X44 · Welche Timerphasen double abdeckt

**COMPB und Überlauf dürfen ab Takt 1.365 ausgewählt werden.** Das genügt
im lokalen [Versuch double](solo_split.md) gemeinsam für alle 4.030 möglichen
TX-Stellen im alten Timer1 bis zur ersten Empfangslücke. Die Zeit zählt ab
Auswahl des TX. Die [Voraussetzungen für den Empfang](solo_split_direct.md)
bleiben bestehen. Die Mindestabstände von COMPA werden unten präzisiert.

| Maximale COMPA-Dauer | COMPB und Überlauf frühestens | Gemeinsame Phasen von 16.384 | UDR0-Lesungen spätestens | Letztes RX-Ende |
|---|---:|---:|---:|---:|
| 248 wie bisher | 1.532 | 10.196 | 1.244 / 1.328 / 1.411 | 1.460 |
| 248 | 1.379 | 10.808 | 1.244 / 1.328 / 1.411 | 1.460 |
| 234 mit Heizungsprüfung | 1.365 | 10.864 | 1.230 / 1.314 / 1.397 | 1.446 |

## Wo die Grenze liegt

Der [Prüfer](solo_split_phase.py) wiederholt die verknüpfte Rechnung für
795 Zeitfolgen und 5.893 Verteilungen von COMPA. In einem gesperrten
COMPA-Aufruf setzt 0xcbec die abgelaufene Heizfreigabe auf Fehler. Bei
Erreichen von 0xcc20 ist der Fehler noch gesetzt und der Rücksetzpfad
über 0xcc22 zwingend. Einschließlich Eintritt und Rückkehr dauern diese
Aufrufe höchstens 162 Takte. Für alle übrigen genügen 234.

Im Modell ohne bezahlten COMPB oder Überlauf muss nur die letzte
benötigte Auswahl vorher liegen. Während RX selbst sind die Interrupts
gesperrt. An 0xdeea, 0xdeec und 0xda94 beträgt die letzte Auswahl mit
234 Takten für COMPA höchstens 1.364. Beispielsweise ergeben sich an
0xdeea für COMPA, RX, RX, RX nacheinander 85, 575, 1.271 und 1.364.
Die ersten beiden RX-Enden bei 657 und 1.353 erlauben im Modell jeweils
ein weiteres Byte. Die dritte RX-Auswahl ist erforderlich. Eine
Freigabe schon bei 1.364 kann damit konkurrieren. Die Grenze ist die
kleinste gemeinsame für diese Abschätzung mit ausgeschlossenen
Konkurrenten. Bei zusätzlicher Verrechnung ihrer Kosten oder weiteren
Zustandsinformationen können andere Grenzen gelten.

## Warum der Timer die Voraussetzung nicht allgemein garantiert

Im laufenden Normalbetrieb zählt Timer0 alle 64 CPU-Takte. OCR0B beginnt
bei 64 und wird bei 0xd1d8 um 64 weitergeschaltet. Vorausgesetzt sind
rechtzeitige Fortschaltung, durchgängige Freigabe und ein intaktes Raster
ohne verlorene Ereignisse. Eine bereits sichtbare ältere Anforderung von
COMPB oder Überlauf hätte bei der TX-Auswahl Vorrang. Wenn das nächste
Überlaufflag bei p zwischen 1 und 16.384 sichtbar wird, folgt das nächste
COMPB-Flag bei `1 + ((p + 63) mod 4096)`. Der Prüfer zählt die Lagen, in
denen beide Flagzeiten die gemeinsame Untergrenze einhalten.

Für die letzte Tabellenzeile genügt p in den geschlossenen Bereichen
1.365–4.032, 5.397–8.128, 9.493–12.224 oder 13.589–16.320. Diese
hinreichenden Mengen beschreiben keine Häufigkeiten im Betrieb.

Als Gegenprobe lässt p = 4.033 das erste COMPB-Flag bereits bei Takt 1
zu. Im Modell an 0xdeea darf zuerst COMPA und dann COMPB gewinnen.
Selbst mit nur den 73 Takten bis 0xd1c4 für COMPB ergäbe sich als erste
Leseschranke `84 + 871 + 234 + 73 + 33 = 1.295` bei einer strikten Grenze
von 1.280. Das schließt eine allgemeine Phasenaussage mit dieser Rechnung
aus. Die gleichzeitige Erreichbarkeit aller Einzelmaxima und ein
tatsächlicher Byteverlust sind damit nicht belegt.

Die [Prüfung des aktiven Auftrags](solo_split_slot.md) schließt inzwischen
genau diese Folge an 0xdeea und die entsprechende Folge an 0xdeec aus.
Mit einer ungesperrten Bewegung ohne Z-Warten und COMPB bis 604 Takte
bestehen beide Stellen in allen 16.384 Phasen. Auch die getrennte
Gegenprobe mit 1.301 Takten an 0xda94 entfällt durch die
[Prüfung der beiden früheren Richtungstests](solo_split_origin.md).

## Wann der autonome COMPA-Abstand genügt

Bis zur letzten benötigten Auswahl vergehen nach einem früheren COMPA-RETI
höchstens 1.045 Takte. Die Rechnung zieht aus der jeweiligen Summe die
Kosten von TX und einem COMPA sowie einen zwingenden Timer1-Takt ab.
Sie kürzt damit bereits gebuchte Summanden. An 0xdeea ergibt sich
`882 − 1 + 2 × 82 = 1.045`. Ein autonomer Folgedienst braucht daher
**mindestens 1.046 Takte ab RETI**. Ab der vorigen Auswahl wären
als selbständige Bedingung 1.294 bzw. 1.280 Takte ausreichend.

Die drei TCNT0-Proben in COMPA erfolgen frühestens nach 101, 160 und
119 Takten ab Beginn des Rumpfs. Bis RETI bleiben ab diesen Proben
47, 48 und 48 Takte. Ein Stück c programmiert das Ziel auf den Zähler
plus c plus eins. Das Löschen des alten Flags ist vor dem ersten
vollständigen Timer-Tick abgeschlossen. Mit Flagbildung einen Tick nach
Gleichheit verbleiben ab RETI mindestens `1 + 64 × (c + 1) − 48` Takte.
Bei c = 17 sind es 1.105, bei c = 16 nur 1.041.

Eine hinreichende Eintrittsklasse ist ein wirksames E-Intervall von
17 bis 254 Timer-Ticks und eine Restwartezeit von null oder ebenfalls
17 bis 254 beim TX. Das schließt I = 36 ein. Vorausgesetzt sind die
regulären Zugriffe des E-Eigentümers ohne fremde oder indirekte
Änderungen. Im laufenden Timer1 bleibt das Intervall erhalten. Ein
Rücksetzen schreibt das Intervall oder 40 und sperrt COMPA. Ein
Richtungswechsel plant 40. Ein positives Stück in dieser Klasse wird
vollständig verbraucht. Die Übernahme eines nahen alten Ziels kann die
Wartezeit unverändert lassen. Eine erneute Freigabe durch Timer1 bleibt
wie in der [Vollrechnung](solo_split_direct.md) zusätzlich erlaubt.
Kurze Schlussstücke längerer Wartezeiten sind gesondert zu prüfen.

## Wiederholung

Nach dem [lokalen Bau](solo_split.md#wiederholung) mit exportiertem OBJDUMP ausführen.

```sh
python3 -B "$R/solo_split_phase.py" "$CURRENT" "$g/double"
```

Der Prüfer verändert als Gegenproben das COMPB-Raster, die Flaglöschung,
den Heizungsfehler, die Richtungswartezeit und den Stückvergleich.
Die Prüfung endet mit der ersten Lücke. `releaseProof=False`.
