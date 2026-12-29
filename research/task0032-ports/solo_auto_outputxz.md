# Solo X44 · Ausgaben über UART und Bedienfeld

[Der Prüfer](solo_auto_outputxz.py) ordnet die Lesestellen `0x29ff6`
und `0xc880` den Puffern der Aufrufer zu. Die vorherige [Prüfung der
Ausgabezeiger](solo_qual_xzports.py) behandelt die Zielseite des TX-Rings.

## Lebensdauer der Sendedaten

`tryWriteSpan` hat neun direkte Aufrufer und zwei Eingänge durch einen
abschließenden Sprung. Die letzten beiden geben den Zeiger ihres
Aufrufers weiter. Der Puffer überlebt dadurch die Rückgabe des lokalen
Stackrahmens. Bei Länge null, fehlender Kapazität, einem Nullzeiger
oder einer Länge ab 64 wird das erste Byte nicht gelesen. Jeder
Schleifendurchlauf liest ein Byte und zieht eins von der Länge ab.

| Aufrufer | Unterschiedliche Rahmen | Höchstens gelesene Bytes je Rahmen |
|---|---:|---:|
| Ereignisprotokoll | 2 | 63 |
| Temperaturregelung | 1 | 63 |
| Fehlerantworten über `0x3394a` | 3 | 63 |
| Druckende über `0x2b066` | 1 | 63 |
| Bestätigung | 1 | 15 |
| Wiederholungsanforderung | 1 | 25 |

Bei den beiden kürzeren Zeilen wird die [Ziffern- und
Suffixprüfung](solo_auto_writes.py) wiederholt. Drei bzw. neun feste
Bytes, eine bis zehn Ziffern und zwei bzw. sechs Abschlussbytes
bestimmen die Länge vor der Verengung auf ein Byte. Alle neun Puffer
beginnen bei Y+1 im jeweiligen Aufrufer. Insgesamt umfasst die
Zielmenge des Lesebefehls 481 Paare aus Rahmen und Byteposition.

## M117

Die [Zuordnung der Befehlsfelder](solo_auto_memory.py) belegt beide
möglichen Kommandoplätze und die beiden Zeigerbytes bei Offset 42
und 43. Die [ASCII- und Binärprüfung](solo_auto_rest.md) grenzt die
Textpositionen im statischen Empfangsrahmen ein. Der Ausgabeprüfer
verknüpft diese Positionen mit dem Textbit und der Sperre bei `0x728`.

| Parserpfad | Ablage des Zeigers | Nullbyte | Sperre setzen |
|---|---|---|---|
| ASCII M117 | `0x52fc`, `0x52fe` | `0x530e` | `0x5310` |
| Binär, früher M117-Zweig | `0xfd06`, `0xfd08` | `0xfd10` | `0xfd14` |
| Binär, reguläres Textfeld | `0xfd54`, `0xfd56` | `0xfd5e` | `0xfd14` |

ASCII löscht das Textbit beim Einstieg. Nur M117 setzt es nach der
Ablage des Zeigers und der Kürzung am Stern oder am ursprünglichen
Nullbyte. Bei Binärdaten kommt das Bit aus dem Paket. Die beiden
erfolgreichen Ausgänge ohne Zeigerablage verlangen ein gelöschtes
Textbit. Bei einem Parsefehler bleibt der Platz unveröffentlicht.

## Lebensdauer des Textes

Der Prüfer verfolgt beide Veröffentlichungen bei `0x1009c` und
`0x1029c`. Der Erfolgstest bei `0xf9da` verlangt ein von null
verschiedenes r11. Die Aufrufe bis zur zweiten Prüfung bei `0x10348`
erhalten diesen Wert. Damit entfällt auf diesen Wegen die scheinbare
Freigabe bei `0x10340`. Auch die übrigen Stellen, die die Sperre
löschen, liegen außerhalb der Wege vom erfolgreichen Parsen über
die Veröffentlichung bis zur Rückkehr.

Ein endliches Modell verfolgt Leseindex, Schreibindex, Belegung,
Sperre und den Platz mit Textreferenz. Es erreicht 14 Zustände
einschließlich abgewiesener Befehle und einer noch gesetzten
Sperre nach der Entnahme. Solange ein Befehl Text aus dem
Empfangsrahmen benötigt, sperrt die Prüfung bei `0xf542` den
nächsten Schreibzugriff auf diesen Rahmen. Das gilt auch, wenn
zuerst ein älterer Befehl aus der Zweierwarteschlange entnommen wird.

Vom Auswählen des Befehls bis zur Anzeige prüft das Modul die
betroffenen Wege samt Unteraufrufen auf erneuten Empfang und Entnahme.
Es prüft außerdem die direkten Schreibstellen in Vordergrund und
Interrupts. Für indirekte Zugriffe gelten die bisherigen Annahmen
über getrennte Speicherobjekte, Stack und Interrupts.

Die Schleife liest vor der Spaltenprüfung. Nach 20 sichtbaren Zeichen
kann sie somit noch ein 21. Byte lesen. Für alle Start- und Endpositionen
der 96 Nutzbytes prüft das Modul, dass die Schleife höchstens bis
einschließlich des Nullbytes liest.

Die 20 Gegenproben betreffen Verzweigungen, Zeiger, Aufrufer,
Kommandoplätze, Textablage, Sperre und Veröffentlichungen. Die
Laufzeit des UART-Dienstes und der tatsächliche Empfangsverlauf haben
eigene Nachweise.
