# Solo X44 · Die letzten sieben TX-Stellen im Versuch mit vier Tests

**Für 2.650 der 2.653 TX-Stellen genügt die laufende Queue. Für die übrigen drei genügen die unten genannten Schrittbedingungen.** Das erste Byte darf in allen Fällen bereits bei TX-Auswahl enden. Es gelten weiterhin die [Eintritts- und Betriebsbedingungen der Queue](solo_guard.md), insbesondere RXC0 bis TX-RETI, mindestens 640 Takte pro Byte, COMPB und Überlauf frühestens bei 1.532 sowie kein zweites autonomes COMPA. Die Rechnung endet an der ersten Empfangslücke.

| TX-Rückkehr | Frühestes zulässiges COMPA ohne Schrittbedingung, in Takten ab TX | Wann auch COMPA ab Takt 1 genügt |
|---|---:|---|
| 0x26cfa, 0x26cfc, 0x30d7e, 0x30d82 | 1 | Immer in dieser Queue |
| 0x268a4 | 260 | Gemeinsam geprüfte Fälle, E aktiv, kein Wechsel auf Z-bereit oder kein Z-Korrekturimpuls |
| 0x30d86 | 87 | Gemeinsam geprüfte Fälle |
| 0x30d8a | 1.388 | Gemeinsam geprüfte Fälle, kein Wechsel auf Z-bereit oder die unten genannte zusätzliche Alternative |

Jede der folgenden Bedingungen genügt für alle drei Stellen. Ein Zweig ist nur bei Erreichen des Tests vorgeschrieben.

- Ein X- oder Y-Schritt laut Schrittrechnung vor der Ausgabe, nominales Z aktiv oder reines E ohne XYZ.
- Kein Aufweckversuch bei 0x36c8c und die Korrekturzeit bei 0x36d1e noch nicht erreicht. Das schließt die ausgeglichene Korrektur ohne Aufwecken ein.
- Die Bereitschaftsprüfung bei 0x36c94 führt beim erneuten Test zum Rücksprung, es gibt keinen Z-Korrekturimpuls über 0x36d38 und zusätzlich bleibt entweder X oder Y inaktiv oder der zweite Aufruf von startTimer bei 0x30f58 entfällt.

Bei 0x30d8a reicht als weitere Alternative die noch nicht erreichte Korrekturzeit mit inaktivem X, inaktivem Y oder ausgelassenem zweiten startTimer-Aufruf. Die Tabelle enthält hinreichende Schranken. Der [Prüfer](solo_guard_axes.py) kontrolliert alle drei um einen Takt knapperen Gegenproben. Eine fehlgeschlagene Gegenprobe belegt keine tatsächliche Überlast.

## Wie die Grenzen zustande kommen

- Der leere Slot vor 0x26cfa und 0x26cfc bleibt bis zum erneuten Test bei 0x36f5c leer. Dazu prüft das Skript 674 Zustände von Timer1 und alle sechs verschachtelten Vektoren mit 1.218 Befehlen. Für die 21 indirekten Schreibstellen gelten die bisherigen Annahmen zu gültigen Objekten, Indizes und Stack.
- Bei 0x30d7e und 0x30d82 liegen vor jeder möglichen erneuten Freigabe zwei garantierte Auswahlen nach zwei und vier eigenen Takten. Selbst mit COMPA ist RX dann spätestens nach 84 + 234 + 4 + 82 = 404 Takten beendet.
- Alle 13 Freigaben erfordern ein zuvor gelöschtes OCIE0A. Nach erfolgreicher erster Freigabe bleibt das Bit bis zum zweiten Test über 65 gesperrte Zwischenzustände gesetzt. Bei 0x30d8a sinkt das Maximum bis zur ersten Auswahl dadurch von 1.178 auf 1.127 eigene Takte. Ohne COMPA kostet die erste Lesung höchstens 84 + 1.127 + 33 = 1.244 Takte. Die bisherige Zusatzfrist von 16 Takten für das Byte entfällt.
- Bei 0x30d86 kann nur ein erster, abschaltender COMPA vor einer erneuten Freigabe stehen. Eine in diesem Dienst gesetzte Heizfehlersperre verhindert im selben Dienst den langen Pulszweig. Das ergibt maximal 168 Takte für den abschaltenden ersten Dienst und 234 für einen beliebigen Dienst. Der Prüfer vergleicht die rekursive Entscheidung an jeder Auswahl mit der Aufzählung aller zulässigen Dienstpositionen.

Wie bei [solo_guard_paths.py](solo_guard_paths.py) den sauberen Stand 1b16d032 und das lokale four-Bauverzeichnis verwenden. Im Verzeichnis der Prüfer ausführen.

```sh
python3 -B solo_guard_axes.py /pfad/zu/1b16d032 /pfad/zu/four
```

Die Prüfung verwendet das experimentelle X44-ELF. Andere Eintrittsklassen, die tatsächlichen Zeitlagen und die Fortsetzung nach der Lücke bleiben offen. `releaseProof=False`.
