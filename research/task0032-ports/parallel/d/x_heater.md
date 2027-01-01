# Produktiver X-Schritt ohne Preisvorgabe für Heiz-CLI und PWM-Phase

**Beim ersten durchgehenden Rückstand aus höchstens zwei Byteenden
reichen 4.084 CPU-Takte ab TX bis zur RX-Rückkehr.** Auf einer
[regulären aktiven E-Linie](x_stores.md) reichen 3.876.
Die neue Rechnung lässt alle Zweige der Heizfreigabe und jede
COMPB-Phase zu. Sie benötigt weder G ≤ 537 noch die engeren
COMPB-Preise des warmen Betriebs. Die kürzeren Zeiten aus
[x_gap](x_gap.md) behalten ihre dortigen Zusatzbedingungen.

Der [Prüfer](x_heater.py) liefert gleiche Ergebnisse auf RF2000-X44
[Arduino #3002 und Native #1438](current.py) sowie
[#3005 und #1441](revisions.md). Die erste Paarung dient der
Diagnose. Der Nachweis betrifft die verknüpften Programme unter den
folgenden Voraussetzungen. Er enthält keine neue Druckfahrt.

## Heizfreigabe und COMPA

Zeitnull ist die TX-Auswahl vor der CLI 0xe802 im alten Timer1.
Dieser hat die Heiz-CLI unmittelbar vor 0xe438 unterbrochen.
Geprüft wird die CLI bei `HAL::setHeaterDuty` + 0x5a nach dem IN
aus SREG in r10. Das gesicherte I-Bit war gesetzt. Es gelten
gültige Zeiger und Register, korrekte Rückkehr und intakter Stack.
Die [alte Timer1-Fortsetzung](arm_current.md) lässt nach TX bis
RETI keine Auswahl zu. Nach diesem RETI muss ein Vordergrundbefehl
ausgeführt werden. Genau dieser Befehl ist die CLI.

Der Prüfer verfolgt alle Verzweigungen und Aufrufe einschließlich
ihrer Rücksprungadressen. Die 393 Befehlsadressen ergeben 651
Zustände. Kein Pfad öffnet vor der alleinigen Wiederherstellung
von SREG bei 0xe454. Die untersuchten Befehle verändern r10 nicht
und führen keine erneute Freigabe über TIMSK0 aus. Der folgende
RJMP benötigt zwei Takte und erreicht bei 0xe414 sechs POP mit
je zwei Takten. Damit gibt es dort genügend aufeinanderfolgende
Öffnungen. Jede Rückkehr setzt zunächst einen Befehl fort.

| Aufrufe von synchronizeHeaterSamples | 0 | 1 | 2 | 3 |
|---|---:|---:|---:|---:|
| Eigene Takte ab CLI bis vor den ersten POP | 442 | 582 | 722 | 862 |

Alle vier Spalten gehen ins Maximum G ein. Auch zeitlich oder
inhaltlich unverträgliche Zweige bleiben enthalten. Die Zahl der
Aufrufe ist keine Messung der tatsächlich quittierten TOV3-Flags.

## Kosten von COMPB

Der unverfeinerte COMPB-Graph mit Konstantenverfolgung enthält
17.013 Zustände und keine offene Stelle. Mit acht Takten Eintritt
einschließlich JMP, den Kosten der jeweiligen Zweig- und
Übersprungkanten und fünf Takten RETI ergeben sich **232 bis 1.402**
Takte. Bei zusammenfallenden Verzweigungszielen gilt für die
Untergrenze der günstigere Preis und für die Obergrenze der teurere.
Die Untergrenze gehört auch zur [Mindestarbeit vor TX](x_wire.md).
Der Vergleich mit 1.567 setzt den gröberen Graphpreis und zehn
Eintrittstakte für COMPB an.

## Warum G nur einmal zählt

Es gelten die [Bedingungen am TX-Schnitt](x_gap.md) an den
produktiven alten Weg, die Uhr und die übrigen Vektoren. Insbesondere
wacher AVR, kein älteres B- oder Überlaufflag und kein Empfangsrückstand,
mindestens zwei freie Ringplätze, erstes Ende während TX ab +1.
Bis zur jeweiligen Frist höchstens zwei fertige Bytes bei intaktem
Empfang. Die gemeinsame [Drahtlage](x_wire.md) oder ein entsprechender
Beleg von C bleibt erforderlich. Für die breite Zeile muss der neue
Timer1 zur X-Flanke führen. Die reguläre Zeile verlangt stattdessen
die in [x_stores](x_stores.md) geprüfte aktive Linie oder Wartezeit.
Nur Timer1 kann unterbrochen werden und maskiert sich selbst.

Sei D(k) die Grenze aus [x_gap](x_gap.py) für k vorherige Dienste,
also das Maximum von 2k und allen 2h + f[k−h] für h von 0 bis k.
Hier zählt f die ersten fünf Öffnungen eines neuen Timer1 ab Index
null. Vor RX2 sind höchstens A, B, Überlauf und RX1 zu bedienen.
Es gilt D(4) = 724 bzw. 516. Ein späterer Timer1-Eintritt nach h
Diensten und der Fall ohne Timer1 sind damit ebenfalls abgedeckt.

Für I = 36 mit Rest 0, 36 oder 40, ohne erneute Aktivierung, folgt
aus der [Zählerprobe und dem A-Endstück](wrap18.md) der Mindestabstand
`d = 37 × 64 + 1 − 48 = 2321` **ab RETI des ersten A nach TX** bis
zur nächsten autonomen Auswahl. Bleibt A gesperrt, entfällt sie.
Vor diesem A muss der gesperrte Heizweg schon beendet sein. Selbst
bei einer Auswahl direkt nach dem OUT bleiben davon höchstens zwei
Takte für den RJMP. Läuft A bereits verschachtelt im neuen Timer1,
ist ein Teil der Öffnungen schon verbraucht. D(4) zählt trotzdem
auch diesen Teil vollständig. Die Rückkehr führt zum unterbrochenen
Befehl. Weder ein zweiter Heizweg noch ein zweiter neuer
Timer1 kann vor dem fünften Tor beginnen.

Betrachte das erste Ereignis, das den Ansatz eines einzigen A,
B und Überlaufs vor der letzten benötigten RX-Auswahl verletzen
könnte. Bis dahin reichen mit B-Preis P folgende Obergrenzen.

* Ab A-RETI verbleiben höchstens `2 + 82 + P + 85 + D(4)`.
  Liegt das Ergebnis strikt unter d, scheidet ein zweites A aus.
* Ab TX vergehen bis zur Auswahl höchstens
  `84 + 501 + G + 262 + 82 + P + 85 + D(4)`. Strikt unter
  4.096 scheiden auch ein zweiter B und ein zweiter Überlauf aus.
  Voraussetzung sind das fortlaufende Timer0-Raster und intakte
  Freigaben. Der nicht verschachtelte RX läuft anschließend bis RETI.

| Folge-Timer1 | P | Ab A-RETI bis RX2-Auswahl | RX1-RETI ab TX | RX2-Auswahl ab TX | RX2-RETI ab TX |
|---|---:|---:|---:|---:|---:|
| X-Flanke, alle Vorgänger | 1.402 | 2.295 | 3.867 | 4.002 | 4.084 |
| Regulär | 1.402 | 2.087 | 3.659 | 3.794 | 3.876 |
| Regulär, grober B-Preis | 1.567 | 2.252 | 3.824 | 3.959 | 4.041 |

Für den breiten Weg mit P = 1.567 reicht diese Rechnung nicht.
Die Grenze endet mit der ersten RX-Rückkehr ohne anstehendes
weiteres Byte. Ein später eintreffendes zweites Byte liegt dann
außerhalb des Fensters. Keine Freigabe und keine Aussage über
einen unbegrenzt fortlaufenden Empfang.

## Wiederholung

Ab `research/task0032-ports`, Python 3.11 oder neuer mit aktiven
Assertions, NetworkX 3.4.2 und SOURCE auf
`1f6acee1620b7bbcfa29eea233b76f39011e60a2`. Der Prüfer vergleicht
die benutzten Instruktionsbytes mit dem jeweiligen ELF.
`linked(z,irq)` nimmt ein offenes ZIP und den geladenen
`irq-mask-cfg.py`-Namensraum entgegen. Für andere Programme sind
sämtliche Preise, die Pfadzuordnung und das A-Endstück neu zu prüfen.

```sh
python3 -B -m unittest parallel.d.x_heater_test parallel.d.x_gap_test
python3 -B -m parallel.d.x_heater "$SOURCE" 3002.zip 1438.zip 3005.zip 1441.zip
```

SHA-256 der sortierten JSON-Zeile mit LF
`b3cdb7463dfe56a2057f6a5a5676bc57820c1d089dbbb0a8d72fe80cb329d01d`.
