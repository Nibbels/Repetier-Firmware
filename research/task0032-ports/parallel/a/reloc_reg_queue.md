# X44 · Welche Bewegungen kann der Temperaturdienst noch antreffen?

**Beginnt die Regelung nach Leerstand ohne bereits veröffentlichte
Bewegung, kann im selben Heizdurchgang kein produktiver Queue-X-Schritt
mehr hinzukommen.** Das trennt die [fünf Fälle nach Leerstand von C](https://github.com/Nibbels/Repetier-Firmware/blob/8602cc7fa1dae243e10ff3ad468abf8cb02908a9/research/task0032-ports/parallel/c/current_reg.md)
mit 4, 11, 17, 20 und 9 Restenden vom [produktiven X-Weg von D](https://github.com/Nibbels/Repetier-Firmware/blob/cba02d1b960f84ca32a2f83df1a748c66e188fcc/research/task0032-ports/parallel/d/x_pair.md).
Auch ein bereits bestätigter G1 in der Befehls-FIFO ändert das nicht.

## Nachweis auf #3007 und #1443

Der [Prüfer](reloc_reg_queue.py) verfolgt aus beiden ELF ab R
bei 0x3516a alle direkten Zweige des Reglers vor dem Aufruf
von `tryThermalWatchdogFeed` bei 0x3543c. Diese Grenze liegt hinter
beiden Kanalprüfungen, vor der späteren Berichtsausgabe. Der
Regler darf also insbesondere den folgenden Fehlerbericht senden.
Die Aussage endet vorher. Die sieben IRQ-Einstiege werden ohne
diesen Schnitt geprüft.

Je Bild 4.584 erreichbare Befehlspositionen in der Überapproximation
des Vordergrundes, 8.646 in den IRQs, 407 gemeinsame. Bei Aufrufen
zählen Ziel und Fortsetzung, bei bedingten Sprüngen und Überspringen
beide Möglichkeiten. Kein indirektes Sprungziel in diesen Mengen.
Vorausgesetzt sind intakter Stack, gültige indirekte Speicherzugriffe
ohne fremde Schreiber, ABI einschließlich Nullregister, normaler
Queue-Besitz und ausschließlich die sieben gebundenen Vektoren.

| Feld | Direkte Zugriffe zum Schreiben im betrachteten Regler | In den Interrupts | Ausgeschlossene Veröffentlichung |
|---|---|---|---|
| Bewegungsbelegung 0x1697 | Nullsetzen bei 0x30e30 | Entnahme bei 0x31eaa | Erhöhung bei 0x151ba |
| Befehlsbelegung 0x16f4 | keine | keine | Aufnahme bei 0x2db14 |
| TX-Kopf 0x0672 | keine | keine | Block bei 0x33a54 oder Zeichen bei 0x33ac8 |

Die Eingänge von G-Code-Ausführung, Planung und serieller
Vordergrundabfrage liegen ebenfalls außerhalb der beiden Mengen.
Direkt angesprungene Veröffentlichungen sind als vier Gegenproben
je Bild sichtbar. Bei regulärer Entnahme gibt es keinen Unterlauf.
Ein bereits ausstehender E-Dienst, CMP, Leerlauf-Timer1 und RX/TX
bleiben möglich. Keine Direktbewegung, kein Stop oder Reset.

## Folgerung für das Fünferfenster

In [Cs Tabelle](https://github.com/Nibbels/Repetier-Firmware/blob/8602cc7fa1dae243e10ff3ad468abf8cb02908a9/research/task0032-ports/parallel/c/current_reg.md) folgen in den fünf Fällen auf das letzte
vollständige ok bereits 63 bis 67 gesendete Statusbytes. Mit TX-Ring
und den zwei Hardwarebytes ergeben sich jeweils 84. Bei der zweiten
Folge ist N59 bereits bestätigt und der nächste Kredit hängt von N60
ab. Bei den übrigen vier hängt er von N59 ab. Vor dem Aufruf von N59
und nach Entnahme von N57 ist kein weiterer X-Platz veröffentlicht.
Veränderte Auswahlen **innerhalb** dieses Reglerabschnitts können
diese Kombination daher nicht herstellen.

Ist die nächste Quittung bei R vollständig unveröffentlicht, kann
sie auch bis zur Unterbrechung der Heiz-CLI nicht erscheinen.
Ab der dort verschachtelten TX-Auswahl s benötigt das erste
Byte des neu freigegebenen Pakets mindestens sieben Antwortbytes
(`ok 59\r\n` oder `ok 60\r\n`), eine Zeichenzeit Reaktion und eine
Zeichenzeit Übertragung. Das sind 5.760 Takte, mehr als 4.084.
Dafür muss die ganze nächste Quittung noch fehlen. Aus der bloßen
Zahl wartender Bytes oder einem noch fehlenden LF folgt das nicht.

In den drei Z-Fällen mit 71 bzw. 69 bereits übertragenen Statusbytes
ist der frühere Kredit bei R verbraucht. Solange dieselbe Bedingung
zur nächsten Quittung gilt und RX bei R frei ist, trifft bis zum
genannten Schnitt kein weiteres Ende ein. Der Fall R = S liegt
vor der Statusausgabe. Hier treffen bereits freigegebene Bytes ein.

**Restfrage.** Beim Schnitt vor Aufruf von N59 kann eine produktive
X-Flanke nur aus einer schon bei R vorhandenen Bewegung kommen,
etwa N57. Bei einem späteren R ist auch die bereits veröffentlichte
Fortsetzung zu berücksichtigen. Für die Kombination aus neuer
E-Anforderung, offenem Z, aktivem Sender und eingehenden Bytes sind
daher zuerst die bei R noch verfügbaren X-Wege und Sendekredite
zu prüfen. [Die Rechnung für 20 Enden](reloc_twenty.md) bleibt
für andere entsprechende Eingangslagen bedingt gültig.

Die Aufnahmen von C werden durch deren veröffentlichte Auswertung
eingebunden. Kein weiterer Drucklauf. Python 3.12 mit aktiven Assertions.

```bash
python3 -B "$A/reloc_reg_queue.py" "$DUMP" "$Z/3007.zip" "$Z/1443.zip" "$C/current_reg.md"
```
