# Solo X44 · Vordergrund nach TX in Timer1

**An 2.605 der 2.661 TX-Rückkehrstellen kann das Hauptprogramm während einer bestandenen RX-Folge gar nicht mehr zum Zuge kommen.** An den übrigen 56 Stellen ersetzen die tatsächlichen Vordergrundkosten die pauschalen sechs Takte je Auswahl. Bei belegter Queue bleiben für die vollen 10.196 gemeinsamen Phasen zunächst **2.598 Adresspaare** offen.

Der [Prüfer](solo_tx_foreground.py) verbindet [die Achsenprüfung](solo_tx_axes.md) mit dem Vordergrund von #2995. Weiter gelten die nominale Drahtzeit, keine ältere Empfangslast, die dokumentierten PWM-, Heiz- und Schrittbedingungen, die fortgesetzte RX-Folge bis zur ersten Lücke und gegebenenfalls ein einziger [frischer Timer1 der zugelassenen Klasse](joint_prefix.py). Ein solcher Eintritt darf vor der letzten benötigten Öffnung nicht wieder zurückkehren. Die erste Auswahl von B und Überlauf ist durch deren Flagzeiten ab jeweils 1.532 Takten begrenzt. Ein neuer RX-Beginn nach einer Pause braucht eine eigene Einordnung.

## Kann der Vordergrund überhaupt fortgesetzt werden?

Der Prüfer zählt ab der Fortsetzung nach TX die mindestens notwendigen weiteren Auswahlen bis zum alten RETI. Der wiederaufgenommene Befehl zählt nicht als Auswahl. Befehle mit möglicherweise verzögerter Zulassung zählen ebenfalls nicht. Bei mehreren Aufrufkontexten gilt die kleinste Zahl.

| Auswahlen bis RETI mindestens | 0 | 1 | 2 | 3 | 4 | 5 | 6 | Ab 7 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| TX-Rückkehrstellen | 8 | 8 | 7 | 6 | 8 | 11 | 8 | 2.605 |

Jede zugelassene Folge endet spätestens mit der siebten Auswahl. Alle 19 Stellen mit einer im Zeitfenster erreichbaren E-Freigabe durch den alten Timer1 gehören zur letzten Spalte. Eine neue E-Freigabe im Vordergrund kann daher keine dieser Folgen verlängern.

## Laufzeit bei einer Rückkehr

Aus 107.545 Zuständen ergeben sich 84.515 verschiedene Vordergrundadressen mit gesetztem I. Die Rechnung verfolgt Aufrufe und Rückwege aller Kontexte, die bis zu sieben offenen Befehle ab der Fortsetzung sowie alle angrenzenden gesperrten Abschnitte. Sie bewertet die einzelnen Verzweigungen und alle 60 vollständig gesperrten Unterprogramme, einschließlich aller Synchronisierungszweige. Die fünf EEPROM-Stellen kosten jeweils vier zusätzliche Takte. Für diese Zeitrechnung entfällt kein Pfad wegen des Betriebszustands der Queue.

Für jede Adresse wird die maximale eigene Laufzeit nach einem bis sieben offenen Befehlen berechnet. Die globalen Maxima liegen bei 862, 864, 866, 868, 870, 872 und 874 Takten. Die 5.094 verschiedenen Zeitfolgen lassen sich nach Einrechnung des möglichen frischen Timer1 zu 389 Folgen von Zuschlägen zusammenfassen. An 83.618 Adressen ist der Zuschlag immer null.

Bei k verbleibenden Auswahlen wird der Vordergrund entweder bis k berechnet oder nach j offenen Befehlen für den frischen Timer1 unterbrochen. Der Prüfer maximiert für j von eins bis k über beide zugelassenen Timer1-Wege. Der Zuschlag ist der positive Überschuss dieser oberen Schranke gegenüber **derselben Rechnung** mit sechs Takten je offenem Befehl. Die alte Timer1-Rechnung enthält für jeden möglichen Rückweg bereits dessen bisherige Fortsetzung. Deshalb genügt pro Auswahl der größte Zuschlag über alle noch möglichen Restlängen. Vor der ersten möglichen Rückkehr bleibt der Zuschlag null. Es wird keine Laufzeit eines Teilstücks aus der Differenz zweier oberer Grenzen abgeleitet.

## Gemeinsame Prüfung

Die 224.894.415 Paare sind das kartesische Produkt der Adressen. Sie sind weder gezählte Ankünfte noch eine Verteilung. Bei 40 der 56 TX-Stellen genügt sogar der globale Zuschlag von 856 Takten. Für die anderen 16 prüft das Skript die 389 Zuschlagsfolgen einzeln mit beiden RX-Verfahren. 2.598 Paare verfehlen mindestens eine der 10.196 Phasen, darunter 824 ohne hinreichende Phase im gesamten Raster. Der größte Einzelposten ist 0x28454 mit 844 Paaren.

Separat verfolgt der Prüfer die [Aufrufstellen einer E-Neufreigabe](solo_adc_rearm.md) rückwärts bis zu den möglichen Vordergrundadressen. Schon das Erreichen des Aufrufs zählt als mögliche Freigabe. Die Tabelle enthält jeweils die Vereinigung mit den offenen Zeitfällen.

| Zugelassene Aufrufer | Adressen mit möglichem Aufruf | Paare mit möglichem Aufruf | Davon bereits zeitlich offen | Offene Paare insgesamt |
|---|---:|---:|---:|---:|
| Alle sechs Aufrufstellen | 48 | 1.421 | 235 | 3.784 |
| Reguläre Fahrt, höchstens Warten auf Ausgänge | 11 | 280 | 41 | 2.837 |
| Reguläre Fahrt, Queue beim geschützten Test belegt | 0 | 0 | 0 | 2.598 |

Die letzte Zeile verlangt die Belegung beim zusammengehörigen maskierten Test. Eine ältere Beobachtung genügt dafür nicht. Auch die erste Zeile prüft nur die Erreichbarkeit möglicher Freigaben unter den sonstigen Eintrittsbedingungen. Fehler- und Moduswechsel sind nicht allgemein freigegeben.

Nach [solo_adc_rearm.py](solo_adc_rearm.py) und [solo_tx_axes.py](solo_tx_axes.py) mit den drei Argumenten von [solo_tx_grid.py](solo_tx_grid.py) ausführen. Die Ausgabe nennt für jede der 16 Stellen die kleinste Zahl von Auswahlen bis RETI, die offenen Paare und die Teilmenge ohne Phase. `releaseProof=False`.
