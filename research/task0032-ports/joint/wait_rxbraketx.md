# X44 · Zahl der TX-Dienste ab X986

**Bis vor B27761 reichen 1.198 Auswahlen von Vektor 26 und
86.855 eigene Takte.** Die Grenze schließt den vollständigen
letzten Dienst ein, auch wenn sein RETI hinter B27761 liegt.
Wie viele Meldungen die Firmware erzeugt, bleibt offen.

Der [Prüfer](wait_rxbraketx.py) beginnt am
[äußeren Schleifenkopf nach X986](wait_rxlatercuts.md)
bei C + 3.195.133. Zu diesem Zeitpunkt läuft weder ein Interrupt
noch ein Produzent im Vordergrund. UDRIE0 darf schon gesetzt sein.
Der Software-Ring und die beiden Hardwareplätze dürfen bereits
belegt sein. Mit C = 120.474.342 und
[B27761](wait_rxcruisegrid.md) bei C + 3.576.538 umfasst das
halboffene Fenster 381.405 Takte.

## Baudrate und Ring

Auf Arduino #2995 gilt nach der Initialisierung U2X0 = 0, UBRR0 = 3,
UCSR0C = 6 und UCSR0B = 0x98 oder 0xb8. Ein Rahmen mit Startbit,
acht Datenbits und einem Stoppbit benötigt 10 × 16 × 4 = 640 Takte.
Im Fenster können ein angefangener Rahmen und höchstens
⌊381.405 / 640⌋ = 595 weitere Rahmen enden. Im Schieberegister
und in UDR können am Ende zwei Bytes verbleiben. Jedes Schreiben
erfolgt bei freiem UDR. Damit sind **höchstens 598 Schreibzugriffe**
möglich. Zwei aufeinanderfolgende Zugriffe müssen für diese
Rechnung keinen Abstand von 640 Takten haben.

Die einzige Entnahme aus dem Software-Ring bei `0x29f44` folgt dem
Schreiben nach UDR0 bei `0x29f3c`. Mit maximal 63 belegten Plätzen
können daher insgesamt höchstens 661 weitere Bytes veröffentlicht
werden. Beide Produzenten prüfen den freien Platz vor dem
Fortschreiben des Kopfes. Bei Belegung q und Erfolg mit n Bytes
gilt 1 ≤ n ≤ 63 − q. Bis zur Veröffentlichung darf der Interrupt
noch u der q alten Bytes entnehmen. Die neue Belegung q − u + n
liegt stets zwischen 1 und 63. Der Prüfer erfasst alle 43.680
Kombinationen einschließlich der Einzelausgabe und des Ringumlaufs.

## Alle Schreiber von UCSR0B

| Adresse | Zugriff | Wirkung auf UDRIE0 |
|---|---|---|
| `0x35aa2` | STS beim Start | löscht |
| `0x2a0d2`, `0x2a10a` | ST über Z bei UART-Initialisierung | schreiben 0 und 0x98, beide Male aus |
| `0x2a040` | STS nach Veröffentlichung bei `0x2a02a` | setzt bei ausgeschaltetem Bit und Rest im Ring |
| `0x2a0c8` | STS nach Veröffentlichung bei `0x2a09e` | setzt mit derselben Prüfung |
| `0x29f18` | STS im leeren Sendezweig | löscht vor RETI |

Der Vordergrundgraph ab `0x36304` erreicht nur die beiden
Freigabestellen. Der Prüfer kontrolliert die direkten Schreiber
im Listing, die beiden festen indirekten Portzugriffe und die
indirekten Zielmengen sämtlicher Interrupts. Er übernimmt die
übrigen [X44-Objektgrenzen](../solo_auto_inventory.py), die
Stapelgrenzen und den initialisierten UART-Betrieb ohne Reset.
Einzige Quelle neuer Ringdaten bleibt der Vordergrund.
Für Vektor 26 gibt es genau vier Wege bis RETI. Der leere Zweig
braucht 61 Takte, die drei Datenzweige 74, 78 oder 84 Takte
einschließlich Auswahl und Eintritt.

## Warum zwei leere Dienste ein Datenbyte erfordern

Jede Freigabe erfordert eine eigene Veröffentlichung. Schon
daraus folgen einschließlich einer alten Freigabe höchstens
662 leere Dienste. Ein zusätzlicher Datenzweig könnte bei
B27761 seinen Schreibzugriff noch vor sich haben. Diese erste
Rechnung ergibt 662 + 598 + 1 = 1.261 Dienste.

Die [beiden Freigabeprüfungen](wait_xdrain.md) liefern eine
engere Grenze. Die Rechnung umfasst 16.384 Fälle aus beiden
Schreibwegen, allen Kopf- und Endpositionen und beiden Bitwerten.

* Liest der Produzent UDRIE0 als gesetzt, schreibt er das Bit
  nicht zurück. Das gilt auch, wenn der leere Interrupt es noch
  vor dem folgenden Sprung löscht.
* Liest er es als gelöscht, kann bis zu seiner eigenen Freigabe
  kein TX-Dienst mehr dazwischentreten. Er vergleicht den
  veröffentlichten Kopf mit dem aktuellen Ende. Bei Gleichheit
  bleibt die Freigabe aus. Andernfalls liegt noch ein Byte vor.

Nach einem leeren RETI ist UDRIE0 aus. Eine neue Freigabe erfolgt
nur bei positiver Belegung. Bis zum nächsten UDR-Schreiben können
weitere Veröffentlichungen den Ring ausschließlich füllen. In den
127 erreichbaren Kombinationen aus Belegung und Freigabe ohne
weiteres UDR-Schreiben fehlt der Zustand „leer und freigegeben“.
Damit genügen 599 leere und 599 nichtleere Dienste.
`budget(t)` liefert dieselbe Abschätzung für kürzere Präfixe.

Die vier Referenzfahrten enthalten jeweils sieben Datenzweige
zu 74 Takten und einen leeren Dienst, zusammen 579 Takte.
Diese Beobachtung dient nur der Gegenprobe. Die Schranke beweist
weder eine RX-Antwortzeit noch die Freigabe am Gerät.

Ab `research/task0032-ports` mit aktiven Assertions und der
einzelnen Ergebniszeile `WAIT_RXLATERCUTS` samt LF.

```sh
python3 -B -m unittest joint.wait_rxbraketx_test
python3 -B joint/wait_rxbraketx.py "$W/source" "$W/2995.zip" "$TRACES" "$LATERCUTS" | sha256sum
```

SHA-256 der Ergebniszeile samt LF
`cfcc3155c5b23e751451e925577275ca1bc6dd98ed68946f4fd0cb2ece644666`.
