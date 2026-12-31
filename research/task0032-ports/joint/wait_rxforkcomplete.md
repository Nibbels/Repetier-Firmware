# X44 · Vier bedingte Leserechnungen bis N273

**Je Referenzfahrt sind alle 5.666 V2-Bytes einer Lesefrist
zugeordnet.** Für Arduino #2995 kommen zu den [4.906 gemeinsamen
Bytes](wait_rxlastspan.md) pro Fahrt 760 weitere hinzu. Der
[Gesamtprüfer](wait_rxforkcomplete.py) verbindet die jeweiligen
Abschnitte, ohne eine bereits begonnene Wartezeit an der nächsten
Paketnummer neu zu starten. Die Obergrenzen gelten für die
gebundenen Zustände. Die Zustandsübergänge durch sämtliche
Sendelücken und abweichende Hostverläufe bleiben offen.

## Ergebnisse für N238 bis N273

| Pause vor N238 | Folgen | Kombinationen | Erste Lesung | Zweite | Dritte | Reserve der ersten | Größtes gemessenes Einzelalter |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 ms | 36 | 2.172 | 1.253 | 1.511 | 1.650 | 26 | 712 |
| 200 ms | 31 | 2.187 | 1.275 | 1.713 | 1.797 | 4 | 690 |
| 275 ms | 31 | 2.187 | 1.250 | 1.796 | 1.880 | 29 | 572 |
| 500 ms | 30 | 2.190 | 1.268 | 1.710 | 1.792 | 11 | 555 |

Die Zeiten sind CPU-Takte. Die Fristen 1.279, 1.919 und 1.919
laufen ab dem ersten Byteende derselben Wartezeit. Für m Bytes
je Folge gibt es m, m − 1 und m − 2 mögliche Positionen. Damit
ergeben die 3.040 Byteenden in 128 Folgen insgesamt 8.736
Kombinationen. N238–243 bei 200 und 275 ms sowie N238–244 bei
500 ms bleiben jeweils zusammen. N271, N272 und N273 enthalten
nur 10, 10 und 14 Bytes.

Die engsten ersten Lesungen fallen in N262, N269, die Folge
N238–243 bzw. N269. Die vier Takte bei 200 ms entsprechen
0,25 µs bei 16 MHz. Bereits im gemeinsamen Teil hatten N136
und N222 dieselbe Reserve. Die zwölf Takte bei N259 und 275 ms
betreffen dagegen die [Trennung zweier Timer1](wait_rxforkriserx.md).

## Zuordnung und Prüfung

- [Alle vier Anfänge](wait_rxforkspan.md) enthalten den Übergang
  von N237. Bei 500 ms folgt die Wartezeit bis N252. Für N245–252
  wird die durchgehende Viererfolge von Warteeinträgen geprüft.
- [Ohne Pause und bis N257 bei 200 ms](wait_rxforkflat.md)
  gelten die vermessenen Pfade mit konstanter Rate. Die beiden
  [Bremsfenster N258 und N262](wait_rxforkdecel.md) stehen getrennt.
- Bei 275 ms folgen [Abbremsen](wait_rxforkdown.md),
  [fünf Fenster vor Timer1](wait_rxforkclear.md) und
  [Beschleunigen](wait_rxforkriserx.md). In den fünf kurzen
  Fällen muss die letzte mögliche RX-Rückkehr vor dem nächsten
  Timer1 liegen. Der volle kalendarische Nachlauf von 1.919
  Takten dient hier nur der Trennung vom nächsten Paket.
- Bei 500 ms folgen [N253](wait_rxforkidlearm.md),
  [N254–255](wait_rxforkidleuprx.md) und
  [N256–257](wait_rxforkidlepeakrx.md). Die
  [letzten 44 Fenster](wait_rxforklater.md) schließen alle
  drei verzögerten Sendefolgen ab.

Der Prüfer vergleicht den gemeinsamen Präfix einschließlich aller
Lesungen und RX-Vektoren. Er rekonstruiert die 36 Paketgrenzen ab
N238 aus dem [Kalender](wait_rxforkgrid.md) und den vier
[Aufzeichnungen](wait_actual.py). Jedes Fenster benötigt genau
einen Satz von drei gültigen Schranken. Zwischen den Folgen müssen
der vorige Nachlauf und der neue leere Eingang in der richtigen
Reihenfolge liegen. Eine fehlende Lesung, ein doppeltes Paket oder
eine Überschreitung um einen Takt verwirft die Prüfung.

Die getrennte Gegenprobe prüft auch den Drahtinhalt, die Reihenfolge
aller Bestätigungen und den letzten RX-RETI. Über die gesamten
Fahrten beträgt das höchste gemessene Einzelalter 948 Takte
einschließlich der 68 ASCII-Bytes und 918 im V2-Teil. In den letzten
760 Bytes setzt sich eine Wartezeit zweimal bei 0 und zweimal bei
200 ms fort. Keine dieser vier Fortsetzungen überschreitet in der
Aufzeichnung eine Paketgrenze. Ein [künstlicher Gegenfall](wait_rxforkcomplete_test.py)
verlangt diese Fortsetzung ausdrücklich.

## Welche Annahmen bleiben

Es gelten die jeweiligen Eingänge, Timer- und Heizfristen, die
Z- und E-Zustände, der reguläre Betrieb und die festen Senderzeiten.
Die erste Rechnung bindet bei 275 ms die Bilder nach X8093 und
X8102 sowie die ausstehenden Meldungen B33626 und B34017 ein.
Bei 500 ms verwendet sie den beobachteten Veröffentlichungszeitpunkt.
Vier zusätzliche Rechnungen trennen diese Voraussetzungen.

| Teil | Weitere hinreichende Bedingung |
|---|---|
| [N238–243 bei 275 ms](wait_rxfork33626.md) | Temperaturdienst ab B33626 ist mit vier zusätzlichen Zeitbedingungen möglich. Die erste Lesung erreicht 1.279 Takte ohne Reserve. |
| [N269 bei 275 ms](wait_rxfork269.md) | Mit schon laufender Temperaturverwaltung reichen 1.201, 1.683 und 1.767 Takte. Der spätere Befund zu B34017 ist dafür entbehrlich. |
| [N245–252 bei 500 ms](wait_rxfork252.md) | Ab dem Eingang zu N245 bleiben 6.171 Takte bis zur frühesten Aktivierung über den Nachlauf hinaus. Die erste Veröffentlichung muss nicht datiert werden. |
| [M400](wait_rxforkm400.md) | Die Queue bleibt von N271 bis hinter N273 belegt, auch zwischen den Fenstern. Ein bereits begonnener Warteaufruf kann keine frühe Entleerung bewirken. |

Diese Ergänzungen ersetzen die jeweilige Annahme lokal. Sie ergeben
keine neue gemeinsame Ausführung mit verschobenen Eingängen. Die
Aussage gilt weder allgemein für Repetier-Server noch als Nachweis
auf einem anderen Binärstand oder als Hardwarefreigabe.

## Wiederholung

Die [automatische Wiederholung](wait_rxforkcheck.md) erzeugt die
benötigten Berichte. Für den abschließenden Vergleich genügen die
vier Aufzeichnungen und das Verzeichnis der Berichte.

```sh
python3 -B -m unittest joint.wait_rxforkcomplete_test
python3 -B -m joint.wait_rxforkcomplete observe4 reports
```

SHA-256 von WAIT_RXFORKCOMPLETE einschließlich LF
`b8cd1154699802531145b28bef1905fd26ee5d8966682a5adaecb1704b27e849`.
