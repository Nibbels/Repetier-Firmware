# RF2000-X44 Solo · Gehaltener E-Schritt im veröffentlichten V1-Abschnitt

**Bis zur dauerhaften Deckung genügen die bis zur nächsten positiven
Grundbuchung angeforderten Primärperioden plus 32.215.277 CPU-Takte**
unter den folgenden Bedingungen. Die Zugabe beträgt bei 16 MHz rund
2,014 s. Das ist eine grobe Obergrenze für höchstens 375 Schrittintervalle.
Bei den [sechs gemessenen Konturen](reloc_cover.md) vergingen höchstens
26.157 Takte ab Buchung. Beim [früheren Mischversuch von B](https://github.com/Nibbels/Repetier-Firmware/blob/d9390045f541f077a711130020d97b95c3238bcf/research/task0032-ports/parallel/b/held.md)
waren es einmal 2.658.573. In der zweiten Variante fehlte die nächste
Buchung ganz.

## Voraussetzungen

* [Arduino #3006 und Native #1442](reloc_native_pair.md), 16 MHz.
  Reguläre vollständige V1-Linien mit den [Mengenfaktoren von B](https://github.com/Nibbels/Repetier-Firmware/blob/d9390045f541f077a711130020d97b95c3238bcf/research/task0032-ports/parallel/b/v1_flow.md).
  Nach der betrachteten Buchung fehlt ein Schritt gegen DIR. Die
  nächste positive Buchung gehört zu bereits verfügbarem, freiem
  Queue-Inhalt. Bereitschaft der Motoren und Profile, gültige Übergaben.
  Keine Aufwärmeinträge, Z-Aufholsperre, Pause, Bremsung, Überfahrt,
  Rücknahme, fremde Bewegung oder Fehler. CMP-Zwischenvergleiche erlaubt.
* [Advance-Dienst](reloc_credit.md) mit 20 ms, festem I von 36 bis 40,
  zugehörigem Anfangszustand einschließlich Rest und [Auswahl bis
  3.963](reloc_cooldown.md). Es gelten die [Timer- und ADC-Bedingungen
  von D](https://github.com/Nibbels/Repetier-Firmware/blob/c2775f75e1cf1b2a59b3c581f9e7024d47234277/research/task0032-ports/parallel/d/solo6.md)
  für die breite Rechnung ab 30. Getrennte Zeichenenden je Richtung
  mindestens 640 Takte auseinander. Gültige Register, Z-Phasenuhr,
  Eigentümer, Stack und Schleifengrenzen. Keine Heizabschaltung.
* Timer1 in CTC je CPU-Takt ab sauberem Vergleich. Für kurze alte Ziele
  ist **Auswahlverzug + 404 < alter TOP + 1** zusätzlich zu sichern.
  Für TOP + 1 über 2.904 folgt dies schon aus der folgenden Rechnung.

## Vom Flag bis RETI

Timer1 hat Vorrang. Ein schon laufender niedrigerer Dienst braucht bis
zu 1.402 Takte, der [Vordergrund einschließlich EEPROM](https://github.com/Nibbels/Repetier-Firmware/blob/c2775f75e1cf1b2a59b3c581f9e7024d47234277/research/task0032-ports/parallel/d/x_prior.md)
bis zu 994 + 2 × 6. Mit vier weiteren Takten reichen 2.500 bis zur
Auswahl. Vor der ersten Öffnung ist TOP 61.000 geschrieben, spätestens
nach 390 + 10 Takten ab Auswahl. Die Zusatzbedingung schließt auch bei
kurzen Zielen einen zweiten alten Treffer bis dahin mit Reserve aus.

Wäre dieser Timer1 ab Auswahl noch nach 40.000 Takten aktiv, müssten
sie vollständig durch folgende Arbeit belegt sein. Timer1 maskiert
sich selbst. Währenddessen läuft kein Vordergrund.

| Arbeit im Präfix | Höchstens | Takte |
|---|---:|---:|
| Timer1, eigener Rumpf und Eintritt | 12.896 + 10 | 12.906 |
| COMPA | 22 × 262 | 5.764 |
| COMPB | 1 × 1.402 + 10 × 690 | 8.302 |
| Überlauf | 4 × 87 | 348 |
| RX | 66 × 86 | 5.676 |
| TX | 66 × 90 | 5.940 |
| Summe | | 38.936 |

Für COMPA je eine freie erste Auswahl sowie bis zu drei durch Timer1
neu angestoßene Bedienungen für Grundschritt, Zusatz und Vorhalt.
Am Linienende tritt die Übergabe an die Stelle des inneren Vorhalts.
Jede andere Auswahl benötigt seit der vorigen aktiven Bedienung
mindestens 36 × 64 − 48 Takte für eine autonome Folge. Bei B und Überlauf
je ein Überhang und die aufgerundete Anzahl an Intervallen von 4.096 bzw.
16.384 Takten. Zwischen zwei Veröffentlichungen liegen mindestens
32 Übernahmen. Unter elf B kann daher höchstens eines veröffentlichen.
Je Richtung sind 63 neue Zeichenzeiten angesetzt, dazu drei für bereits
vorhandene Empfangsdaten bzw. Senderegister, Schieberegister und einen
abschaltenden Leeraufruf. Ohne Vordergrund wird TX danach nicht neu
eingeschaltet. Die Summe ist kleiner als 40.000. Also reichen **H = 42.500**
ab Flag. Bis dahin läuft auch der vorläufige TOP nicht ab. Der letzte
Zählerzugriff erhält mindestens 128 Takte Vorlauf bei höchstens 115
bis RETI. Der nächste Treffer gehört damit zum neu gesetzten Ziel.

## Kosten der Zwischenvergleiche

In HAL.cpp bezeichnet r die noch verlangten Takte einschließlich
Vergleich. Ohne anstehendes altes Flag verbraucht jede Unterteilung
durch `CompareDeadline` genau TOP + 1 und mindestens 129 davon.
Der letzte Vergleich kostet höchstens den verbleibenden Rest plus
H + 160, weil nur die Anhebung auf TCNT1 + 128 oder + 160 überziehen
kann. Auch der kurze Pfad erfüllt diese Grenze. Daher fällt die Zugabe
**einmal je Auftrag** an, unabhängig von der Zahl der CMP- und
Langzeitvergleiche. Bei klebendem OCF1A bleibt dagegen der ganze
Rest stehen. Ohne die Zusatzbedingung fehlt eine Grenze für die Zahl
solcher Wiederholungen.

Sei P jeweils der Wert aus `armQueuedEnergy` oder dessen Wiederverwendung
vor dem Phasenaufschlag. Der Startanker ist höchstens H. Die Kosten pro
Intervall betragen also höchstens P + 2H + 161. Der [375er-Fall](reloc_ewait.md)
enthält höchstens vier Übergänge und eine Z-Linie. Ein stehender Übergang
kostet zusätzlich den 1.000er-Auftrag bis zur neuen Aktivierung.
Bei Advance entfällt das Warten auf nominalen E-Rest. Die
[Saldoreserve](reloc_debt.md) trägt beide Buchungen eines Slots.

Beim ersten Z-Schritt kann `physicalRetryAt(512)` höchstens einmal
nachfordern. Die letzte physische Probe lag vor dem sauberen
Vergleich. Damit ist das Alter am Epochenanfang nicht negativ und
das Ziel höchstens 512. Bei aktivem Z kann kein CMP dazwischenpulsen.
Bei weiteren Z-Schritten liegt der Anker hinter der physischen Probe
und die Periode beträgt mindestens 32.000.000 / 62.500 = 512. Eine
ausgeglichene Z-Flanke ohne Puls setzt die Altersuhr nicht zurück.

Am Schluss werden noch H für den Aufruf mit der neuen Buchung und
19.585 für deren erste vorwärts gerichtete Deckungsflanke angesetzt.
Solange der alte Schritt fehlt, stehen dann mindestens zwei an.
Für die dauerhafte Deckung bleibt die kumulierte Grundmenge samt
ECMP ab hier mindestens so groß wie bei der folgenden Buchung,
der Vorhalt nichtnegativ. Ein Rückpuls setzt negative Restschuld
voraus und kann daher den Motorstand höchstens bis zur bereits
erhöhten Sollmenge absenken. Eine spätere negative Grundbuchung
würde diese Voraussetzung aufheben.

Damit beträgt die Zugabe in Takten

    375 × (2H + 161) + 4 × (1.001 + H + 160)
    + (513 + H + 160) + H + 19.585 = 32.215.277.

Beispielsweise genügen bei mindestens 256 Schritten/s an allen
inneren Profilgrenzen insgesamt 56.277.777 Takte, rund 3,52 s.
Bei höchstens fünf Linien gibt es höchstens zehn Randintervalle mit
Nenner ab 256. Im Inneren ist die Summe beider Wurzeln mindestens 512.
Der [Prüfer](reloc_held.py) rechnet auch die Fälle 64 und 512. Diese
Rate ist ein zusätzlicher Profileingang. Ohne engeren Wert gilt bei
gültigen Skalen bis 20.480 die sehr grobe Einzelgrenze 640.000.000 aus
`queuedRestPeriod` und `reductionRestFloor`.

## Gegenprobe und Reichweite

Der Prüfer kontrolliert die Eintrittsbedingung auch im Vorlauf der
sechs [gebundenen Spuren](reloc_six.md). Von der ersten Buchung bis
zum Abschluss der letzten Queue-Linie gibt es 111.763 Aufrufe, davon
3.192 mit altem TOP + 1 bis 2.904. Die kleinste Reserve gegenüber Auswahlverzug + 404 beträgt
528, der kleinste Abstand ab RETI 17, die höchste Antwort 5.328.
Dies prüft die Zeitlage in den Spuren. Für die Mischmengen gelten
weiterhin die expliziten Annahmen. Die Rechnung liefert weder
Empfangssicherheit noch eine Frist bis zum ersten Aufruf von
`drain()`. Fehlt die Folgebuchung, bleibt die getrennte Grenze
53.140 ab fortgesetzter Entleerung am stehenden Ende.

Auf #3007 und #1443 mit [identischen X44-Programmen](reloc_pair.md)
und dem gemeinsamen Spurensatz erneut bestätigt. Der Prüfer
akzeptiert jeweils nur ein vollständiges Archivpaar.

Nach den Paar- und Konturprüfungen in `parallel/a` mit aktiven
Assertions und derselben Python-Umgebung ausführen.

```bash
python reloc_held.py "$ARDUINO" "$NATIVE" "$PILOT_DIR" "$NATIVE_DIR"
```
