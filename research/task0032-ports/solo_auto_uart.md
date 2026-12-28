# Solo X44 · Welche Rückkehr nach einer Reset-Anforderung ist möglich?

**Im breiten Modell mit TX bis 84 bleiben 374 von 380 Adresspaaren offen.** Die sechs entfallenen Paare betreffen die Fortsetzung nach einem Notstopp oder einer seriellen Reset-Anforderung. Für jedes dieser Paare sind alle 10.196 bisher offenen Timerphasen der [ersten RX-Folge](solo_tx_chain.md) im regulären Betrieb abgedeckt. Das Bild aus #2995 bleibt unverändert.

**Die RX-Frist während eines tatsächlichen Resets bleibt ungeprüft.** Der gesperrte Watchdog-Wartezustand kann unbegrenzt dauern. Für ihn, den Neustart und eine danach fortgesetzte Übertragung gibt es hier keine Zusage. Es gelten weiterhin die Bedingungen des [Vorgängers](solo_tx_dms_zstage.py) zu Eintrittsklasse, Objektzugriffen, Registern, Takt, Queue und erster Empfangslücke. `releaseProof=False`.

## Warum sechs Paare entfallen

Die längste Sperre und ein späterer regulärer Timer1 können auf unterschiedlichen Wegen liegen. Der [Prüfer](solo_auto_uart.py) trennt die beiden Wege für die TX-Rückkehrstellen 0xec24 und 0xec26.

- **Rückkehr möglich.** In `Commands::emergencyStop()` führt 0x70ac für die Terminalwerte 1 bis 6 über die SREG-Wiederherstellung bei 0x70ce zum RET. Dieser gesamte Funktionskörper kostet einschließlich IN und RET 14 Takte. Für `resetFromSerial()` zählt der Aufruf bei 0x3353e mit diesem Wert. Der alternative Rückweg bei fehlgeschlagenem Transport bleibt erhalten. Der Prüfer berechnet die nächsten sieben Auswahlzeiten über alle zugehörigen Aufrufer neu. Neue Timer1 bleiben zulässig.
- **Abschaltung.** Der Zweig über 0x70ae erreicht unter CLI die Abschaltung von TIMSK1 und TIMSK0 bei 0x36e7e und 0x36e82. Der verknüpfte Graph endet hier nur in der Warteschleife 0x70c4 oder am Neustart 0x70ca. Die Rechnung behält die bisherigen Kosten bis zu diesen Endpunkten. Nach CLI entfällt der neue Timer1. Liegt vor CLI noch ein IN, bleiben dort beide Eintrittsarten möglich. Bei [leerem aktiven Zeiger](solo_tx_dms_null.md) kann ein solcher Aufruf vor der siebten Auswahl nicht zurückkehren.

| Vordergrund | Alte Zeit bis zur ersten Auswahl ab CLI | Neue Zeiten bis zu sieben Auswahlen bei Rückkehr |
|---|---:|---|
| 0x70a2 | 109 | 13, 18, 20, 21, 30, 31, 33 |
| 0x33534 | 152 | 62, 67, 72, 74, 79, 84, 86 |

Bei 0xec24 entfallen beide CLI-Paare. Bei 0xec26 entfallen zusätzlich die Kombinationen mit 0x70a0 und 0x33532 vor CLI. Bei TX bis 74 waren die drei Kombinationen in `emergencyStop()` bereits abgedeckt. Der Prüfer vereinigt die offenen Phasen beider Wege und schneidet sie mit der alten Maske je Paar. Für diese Trennung braucht er keinen weiteren Abzug bei einem neuen Timer1.

| Vordergrund | TX bis | Paare vorher | Paare danach | Kombinationen aus Paar und Phase danach |
|---|---:|---:|---:|---:|
| Breit | 84 | 380 | 374 | 2.882.764 |
| Breit | 74 | 351 | 348 | 2.673.983 |
| Fortgesetzte Fahrt | 84 | 295 | 289 | 2.302.230 |
| Fortgesetzte Fahrt | 74 | 272 | 269 | 2.136.279 |

Die Zahlen gelten bei sofort möglichem COMPA. Bei COMPA frühestens ab Takt 1.450 oder 2.531 verändern sich die Masken nicht.

## Zusatzbedingungen beim Eintritt des alten Timer1

[Die Prüfung der Interrupt-Schreibstellen](solo_pair_audit_admission.py) gilt auch für das identische X44-ELF und HEX aus #2995. Im laufenden Timer1 kann kein Interrupt UDRIE0 setzen oder den TX-Ring auffüllen. Das veröffentlichte Ende des Rings und der Markerindex bleiben erhalten. Nur UDRE verändert den Lesezeiger und kann das Markerbit löschen. RX erhält dieses Bit. Für eine beliebige Zahl vorheriger UDRE-Dienste genügt daher der Zustand bei Eintritt des alten Timer1.

Der Prüfer zählt ab der nächsten Position nach dem Lesezeiger bis einschließlich Schreibzeiger. Er betrachtet die 64 möglichen Füllstände mit je 64 Markerpositionen oder freiem Markerbit. Eine Veröffentlichung vor der Unterbrechung wird nicht vorausgesetzt. Für die aktuelle TX-Unterbrechung gelten so folgende **bedingten** Schranken.

| Eintrittsbedingung | TX bis | Offene Paare aus den 374 | Kombinationen aus Paar und Phase |
|---|---:|---:|---:|
| UDRIE0 aus | kein solcher TX | 0 | 0 |
| UDRIE0 an, leerer Ring | 61 | 334 | 2.551.270 |
| Nicht leer, Markerbit frei | 74 | 351 | 2.697.052 |
| Nicht leer, Markerbit gesetzt und Markierung außerhalb der noch auszugebenden Positionen | 78 | 358 | 2.738.800 |
| Markierung erreichbar oder Zustand unbekannt | 84 | 374 | 2.882.764 |

Der letzte Dienst, der das Markerbit löscht, kostet selbst bis zu 84 Takte. Die leere Queue des Bewegungsplaners sagt nichts über den TX-Ring aus. Der Fall UDRIE0 aus betrifft ausschließlich diese verschachtelten TX-Eintritte. Die lokale Neuberechnung aus dem 84er-Zweig kann mehr offen lassen als der vollständige 74er-Zweig mit allen vorherigen Verfeinerungen. Keine der engeren Bedingungen gilt automatisch für eine Vordergrundadresse.

## Zusatzbedingung für die Z-Korrektur

Beim [Z-Warten](solo_tx_cmp_wait.md) kann der aktivierte Ausgleich den Wartezweig nur über 0xecc0 erreichen. Dort ist der Betrag des Rückstands größer als die 16-Bit-Schwelle aus 0x0484 und 0x0485. Die gesperrte Fristberechnung verwendet denselben Rückstand. Die längere Folge nach 0x2842e erfordert dagegen, dass die Addition von 15 modulo 2³² einen Wert unter 31 liefert. Alle 31 Urbilder liegen zwischen −15 und +15. Ab einer Schwelle von 15 Schritten sind die beiden Bedingungen unvereinbar. Bei deaktiviertem Ausgleich führt 0xec8a schon vorher über 0xecc4.

| Richtung | Ausgleich aus | Ausgleich an und Schwelle mindestens 15 |
|---|---:|---:|
| Positiv | 603 | 617 |
| Negativ mit Softwaregrenze | 598 | 618 |

Die übrigen Fälle bleiben bei höchstens 592 Takten. Damit genügen unter der Zusatzbedingung 618 Takte ab 0xec26 und 619 ab 0xec24. Der Prüfer verwendet dafür keinen zusätzlichen Zeitgewinn beim folgenden Timer1. Aus den 374 Paaren bleiben so 369 mit 2.831.435 Kombinationen offen. Das ELF enthält anfangs 320 Schritte bei 1.280 Schritten/mm. Die Firmware kann die Schwelle bei 0x272a4 und 0x272a8 neu schreiben. Der Initialwert allein begründet daher keinen Abzug im allgemeinen Modell.

## Wiederholen

Der kurze Test zählt alle Ringpositionen nach, prüft beide Timer1-Eintritte und erzwingt als Gegenprobe die frühere Zusammenlegung der beiden Rückwege. Der vollständige Lauf prüft zusätzlich jeweils vier veränderte Befehle für UART, Reset und Z sowie die bisherigen Kontrollen von UDRIE0.

```sh
python3 -B solo_auto_uart_test.py
python3 -B solo_auto_uart.py /pfad/zu/1b16d032 /pfad/zu/0e71ea8a /pfad/zu/2995.zip
```

Für die [gespeicherten Zwischenergebnisse](solo_auto_cache.py) baut `prepare(archive, root)` die benötigten Teilgraphen einmal auf. `audit.refine(*case)` liefert die verbleibenden Masken und die getrennten bedingten Zahlen je Modell. Beim vollständigen Neulauf kann `prepare(archive)` mit `with audit.observe():` die ohnehin aufgebauten Graphen nutzen.
