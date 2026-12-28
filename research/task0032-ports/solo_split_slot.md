# Solo X44 · Früher COMPB bei einem freien aktiven Slot

**Bei 0xdeea und 0xdeec reichen im Versuch double alle 16.384 Timerphasen
aus, wenn eine ungesperrte Bewegung ohne Z-Warten zur Ausführung ansteht
und COMPB höchstens 604 Takte braucht.** Das erste COMPB-Flag darf schon
bei Takt 1 liegen. Für diese beiden TX-Stellen lässt sich der teure
Weg der [ersten Phasenrechnung](solo_split_phase.md) ausschließen.

## Was an den beiden Stellen feststeht

Der [Prüfer](solo_split_slot.py) bindet beide TX-Stellen an den Test des
aktiven Auftrags bei 0xdea6. Nur der Nullzeiger führt über 0xded4 dorthin.
Bis zu den erneuten Tests bei 0x1d996 und 0x1deee bleibt er null. Der
Prüfer verfolgt 669 bzw. 670 Timer1-Zustände und 1.218 Befehle in den
verschachtelten Interrupts. Für die 21 indirekten Schreibstellen gelten
wie bisher getrennte, gültige Objekte, Indizes und Stack. Auch der
Auftragszähler kann sich zwischen den Tests bei 0xdeb6 und 0x1def6
nicht ändern. Ein leerer aktiver Slot lässt wartende Aufträge zu.

Damit entfällt bei 0xdeea die Folge mit 871 eigenen Takten bis zur
dritten Öffnung. Bei einer zur Ausführung anstehenden Bewegung
sind es höchstens 233 Takte. Das betrifft auch die Gegenprobe mit
frühem COMPB bei Überlaufphase 4.033. Dieser Fall besteht an beiden
Stellen bereits mit einer ungesperrten Bewegung und 604 Takten für
COMPB. Die allgemeine Frage bleibt offen. An 0xda94 liefert die
getrennt betrachtete laufende Direktfahrt selbst mit den zugehörigen
Entscheidungen bei 0xdbd8 und 0xdbec im Modell noch 877 eigene Takte.
Mit COMPA und allein dem COMPB-Einstieg ergäbe sich als erste
Leseschranke `84 + 234 + 73 + 877 + 33 = 1.301`. Das ist eine
Gegenprobe der Abschätzung, kein beobachteter Byteverlust.
Die [verfeinerte Prüfung des Richtungseigentümers](solo_split_origin.md)
schließt diese Kombination inzwischen aus. Für den vollständigen
COMPB-Dienst gelten dort eigene Grenzen.

## Welche Phasen ausreichen

Die Spalten geben jeweils die Zahl der bestandenen Phasen an.
Die [COMPB-Prüfung](solo_split_pwm.md) bestimmt beide Kosten im
verknüpften Programm. Für 604 Takte verlangt sie beim ersten Heiztest
keinen maskierten Fristablauf und bei einer gelesenen ADC-Probe vor
dem Inkrement einen Zähler von höchstens 30. Für 322 gelten weitere
Bedingungen an Heizrahmen, Kompensation und Tastenscan.

| Bedingung, jeweils bei Erreichen des Tests | 0xdeea mit 322 | 0xdeea mit 604 | 0xdeec mit 322 | 0xdeec mit 604 |
|---|---:|---:|---:|---:|
| Aktiver Slot frei, sonst beliebig | 12.260 | 12.260 | 15.554 | 13.000 |
| Warteschlange ganz leer | 12.380 | 12.380 | 15.634 | 13.320 |
| Auftrag vorhanden, kein Bremsstopp, keine Pause | 15.560 | 13.024 | 15.554 | 13.000 |
| Dazu vorderster Auftrag eine Bewegung | 16.384 | 15.718 | 15.712 | 13.632 |
| Dazu Bewegung ungesperrt | 16.384 | 15.910 | 15.904 | 15.904 |
| Dazu keine Verzögerung durch die Z-Korrektur | 16.384 | 16.384 | 16.384 | 16.384 |

Die letzten vier Zeilen setzen aufeinander auf. Die letzte Zeile
entspricht dem Weg über 0xdeb8, 0xdfb6 und 0xdfbe zum Bewegungsauftrag
mit Kennung null und freiem Bit 7 am Test 0x1df38. Wird der Grenztest
für die Z-Korrektur erreicht, muss 0xdf9c nach 0xdf9e führen.

Der Prüfer lässt COMPA und RX wie bisher zu und bezahlt zusätzlich
bis zu einen COMPB und einen Überlauf in jeder möglichen Reihenfolge.
Für jede Auswahl prüft er, welche Timerphasen das jeweilige Flag bereits
sichtbar machen könnten. Nach einer erneuten Freigabe darf eine zweite
COMPA folgen. Vom TX an der CLI bei 0xdeec bis zu einer Freigabe vor der
ersten Öffnung sind alle 291 Zwischenzustände gesperrt. Dort kann keine
frühere COMPA zwischen TX und Freigabe liegen. Der Abstand von mindestens
1.105 Takten ab einem vorherigen COMPA-RETI wird unter den Bedingungen
der [Phasenrechnung](solo_split_phase.md) mit den zusätzlichen Diensten
erneut geprüft. Alle übrigen Empfangsbedingungen bleiben bestehen.

In der letzten Tabellenzeile reichen sechs Öffnungen für alle Verteilungen
von COMPA, COMPB, Überlauf und bis zu drei RX. Bei 604 Takten für COMPB
liegen die Leseschranken bei 1.275, 1.359 und 1.444 für 0xdeea bzw.
1.276, 1.361 und 1.445 für 0xdeec. Die letzte RX-Rückkehr liegt bei
1.493 bzw. 1.494. Die größte zulässige COMPB-Dauer im Modell beträgt
608 bzw. 607. Mit einem Takt mehr erreicht die erste Lesung die
ausgeschlossene Grenze von 1.280.

## Wiederholung

Nach dem [lokalen Bau](solo_split.md#wiederholung) mit exportiertem OBJDUMP ausführen.

```sh
python3 -B "$R/solo_split_slot.py" "$CURRENT" "$g/double"
```

Der Nachweis gilt bis zur ersten Empfangslücke an genau diesen beiden
TX-Stellen. `releaseProof=False`.
