# Solo X44 · Fehlerübergang und der nächste reguläre Timer1

**Innerhalb der bereits geprüften Eintrittsklasse bleiben 602 der [650 offenen Paare](solo_tx_fg_lease.md).** Das Ergebnis gilt für den regulären neuen Timer1 mit und ohne gespeicherte Restzeit. Der tatsächliche Timer1 nach einem Fehler kann einen anderen Eintritt nehmen. Seine Laufzeit und der Empfang in diesem Fall bleiben offen.

## Welcher Eintritt ausgeschlossen ist

Die [bisherige Zeitrechnung](solo_tx_spacing.md) verwendet für jeden neuen Timer1 die Zweige 0xe610 nach 0xe61e und 0xe638 nach 0xe63a. Das gilt auch beim sofortigen Eintritt mit positiver Restzeit. Bei Terminalwerten von 1 bis 6 schlägt der erste Test fehl. Bei allen übrigen Werten ungleich null scheitert der zweite. Der [Prüfer](solo_tx_fg_terminal.py) kontrolliert beide Tests vor dem Laden der Restzeit und sämtliche direkten Schreibstellen des Terminalbytes bei 0x0aa2. Sie schreiben jeweils einen Wert ungleich null. Ein Neustart oder ein fremder Schreiber liegt außerhalb der Rechnung.

Bei den fünf untersuchten Sperren bleiben alle Fortsetzungen ohne Veröffentlichung eines Terminalwerts erhalten. Der Prüfer berechnet ihre eigenen Kosten unabhängig von den langen Fehlerwegen. Bei 0x27744 führt jeder Weg zur Veröffentlichung. Die dort bisher mögliche lange Zeit zusammen mit einem späteren regulären Timer1 entfällt.

| Beginn mit CLI | F(1) ohne Terminalschreibzugriff | F(1) ohne Aufruf zur E-Abschaltung |
|---|---:|---:|
| 0x1168a | 17 | 17 |
| 0x246d0 | 10 | 16 |
| 0x27812 | 100 | 107 |
| 0x33072 | 9 | 9 |
| 0x27744 | kein Weg | 150 |

Bei Fortsetzung an einem oder zwei vorhergehenden Befehlen bleiben neue Timer1 vor CLI nach den bisherigen Regeln möglich. Der Prüfer berücksichtigt auch die Auswahlen in diesen Aufrufen und alle erlaubten Rückkehrzeiten. Erst nach der Veröffentlichung entfällt der reguläre Eintritt. Für jeden ausgewerteten Vordergrundverlauf reproduziert die Gegenprobe ohne diesen Ausschluss die bisherigen Aufrufreihenfolgen.

## Abschaltung von E

Bei unmittelbarer Rückkehr auf CLI und alter Timer1-Rückgabe vor der ersten Auswahl bleibt bis zum Ende der Sperre kein Platz für einen ersten COMPA. Der Prüfer kontrolliert das auch für verzögerte Interruptfreigaben. Der Aufruf von 0x246ba oder 0x1ec84 löscht in dieser Sperre OCIE0A bei 0x1ec6e. Unter den bisherigen Bedingungen ohne erneute Freigabe im Vordergrund entfällt COMPA dann für die erste Empfangsfolge. Alle Wege ohne diesen Aufruf behalten ihre volle Konkurrenz. Für andere Rückkehrfälle bleibt COMPA ebenfalls möglich.

## Offene Paare bis zur ersten Empfangslücke

| Vordergrund | TX bis | Ohne Zusatz | COMPA ab 1.450 | COMPA ab 2.531 |
|---|---:|---:|---:|---:|
| Breit | 84 | 602 | 53 | 44 |
| Breit | 74 | 554 | 48 | 39 |
| Fortgesetzte Fahrt mit regulärem ADC-Vorlauf und zweitem Widerruf | 84 | 474 | 21 | 15 |
| Fortgesetzte Fahrt mit regulärem ADC-Vorlauf und zweitem Widerruf | 74 | 424 | 16 | 10 |

Die Zeilen mit TX bis 74 setzen den [freien Marker](solo_tx_marker.md) voraus. Die drei Eingaben und aktiven Assertions entsprechen dem [vorigen Prüfer](solo_tx_fg_lease.py). Die 10.196 Timerphasen, die alte Timer1-Laufzeit und die Kosten jedes zugelassenen neuen Timer1 bleiben unverändert. Eine ungeprüfte Fehlerbehandlung darf aus dieser Tabelle keine Freigabe ableiten. `releaseProof=False`.
