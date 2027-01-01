# Vor der Heiz-CLI mit 16 verbleibenden Byteenden

**Für die Drahtlage von C genügen ein vorheriger regulärer Timer1
und der Anfang des unterbrechenden Timer1.** Beide zusammen brauchen
mindestens 504 eigene Takte. Damit sind drei weitere Abschlüsse
hinter der betrachteten offenen Stelle auch ohne jeden angerechneten
TX ausgeschlossen. Mit zwei früheren vollständigen Leerlaufaufrufen
gilt der Ausschluss für jede erste Phase von 1 bis 640.

## Voraussetzungen am selben Schnitt

* Zeitnull am Eintritt in die Temperaturregelung. Bis zur ersten
  unterbrochenen Heiz-CLI 0xe438 mindestens 6.698 reine
  Vordergrundtakte wie im [Vergleich von A auf b714b0ed](https://github.com/Nibbels/Repetier-Firmware/blob/b714b0ede9354745024061aa04d510eb72ee56d7/research/task0032-ports/parallel/a/grant_bound.md).
  Die 16 Enden entstammen dem [früheren Verlauf von C auf b11710a5](https://github.com/Nibbels/Repetier-Firmware/blob/b11710a5aea7b376d91e70b502fd03f94952ecaf/research/task0032-ports/parallel/c/early_b.md).
  Im neuen Pilot von A sind nur zehn übrig. Keine neue Messung
  eines gemeinsamen Verlaufs mit 16 Enden.
* Sei s die Auswahl vor 0xec26 im Timer1, der genau diese
  Heiz-CLI unterbricht. Der Empfang ist bei s frei. Alle k
  bisherigen Byteenden seit Null wurden intakt für je 82 Takte
  bedient, inklusive RETI. Der nächste Abschluss liegt strikt nach s.
  Kein vorzeitiges ACK59 und kein weiterer Hostnachschub in das
  untersuchte Fenster. Waches AVR-Modell mit acht Takten Eintritt
  einschließlich JMP. Alle Zeiten in CPU-Takten.
* Zähle nur vollständige frühere Timer1 nach Zeitnull, nicht den
  Timer1 bei s. Ein regulärer Aufruf erreicht 0xe7a8, ein hier als
  Leerlauf gezählter erreicht 0xec26. Jeder Aufruf zählt nur einmal.
  Der laufende Timer1 wird bis zur offenen Stelle gezählt. Etwaige
  verschachtelte RX- und B-Dienste werden jeweils getrennt addiert.
* Laufender Timer0, intaktes 4.096er-Raster, B bleibt freigegeben
  bis zur Bedienung. Ab k = 8 muss ein B vollständig beendet sein.
  Das achte Ende liegt frühestens bei 4.481. Bis 4.096 wird mindestens
  ein B fällig und gewinnt bei offener Auswahl vor dessen RX.
  Der frühe B **nach** s trägt zur Untergrenze nichts bei.

## Gemeinsame Rechnung

Der [Graphprüfer](grant_min.py) minimiert die eigenen Kosten auf
allen vier verknüpften Bildern. Bei zusammenfallenden Zweigzielen
zählt die günstigere Kante. Die beiden Abschnitte eines Aufrufs
dürfen unabhängig den kürzesten Weg verwenden. Einschließlich
Eintritt und bei fertigen Diensten RETI ergeben sich 219 bis zur
Auswahl bei 0xec26, 285 für einen regulären früheren Timer1,
397 für einen früheren Leerlauf-Timer1 und 232 für B.

**RX bis RETI kostet bei erfolgreicher Aufnahme exakt 82 Takte.**
Der Prüfer verfolgt alle vier Wege durch Vektor 25 bis zur Rückkehr.
Auf jedem Weg endet das Lesen von UDR0 nach 33. Genau ein Weg
schreibt bei 0x29fca das Zeichen und bei 0x29fcc den neuen
Schreibindex. Nur er benötigt die 82 Takte. Zwei Fehlerwege
mit 66 und die abgewiesene Aufnahme bei vollem Ring mit 79
liefern keinen Eintrag. Vorausgesetzt sind also gültige Statusbits,
freier Platz und die tatsächliche Veröffentlichung aller k Zeichen.
Der Preis stammt aus der gemeinsamen Uhr im wachen Ausführungsmodell,
einschließlich der acht Eintrittstakte. Eine kürzere Fehlerbehandlung
darf die 82 nicht als Untergrenze nutzen.

Bei n Enden, r früheren regulären und i früheren Leerlaufdiensten gilt

`s ≥ 6698 + 285r + 397i + 219 + 82k + 232 · [k ≥ 8]`.

Sei x das erste Ende nach Reglereintritt, g eine Obergrenze für
die Summe zusätzlicher Drahtpausen bis einschließlich des jeweils
nächsten Endes. Dieses liegt spätestens bei x + 640k + g. Für
mindestens m verbleibende Enden ist k ≤ n − m nötig. Der
[Prüfer](grant_wire.py) minimiert die Untergrenze für s minus 640k
über diesen Bereich. Bei x + g bis zu diesem Minimum ist die
Annahme des nächsten Endes **nach** s widersprüchlich.

| Frühere Aufrufe | k am engsten Schnitt für 3 von 16 | s mindestens dort | x + g bis |
|---|---:|---:|---:|
| Einer regulär | 13 | 8.500 | 180 |
| Einer Leerlauf | 13 | 8.612 | 292 |
| Zwei regulär | 13 | 8.785 | 465 |
| Je einer | 13 | 8.897 | 577 |
| Zwei Leerlauf | 13 | 9.009 | 689 |

Bei x = 170 und g = 0 aus aligned lautet die erste Gegenrechnung
8.500 ≥ 8.490. C brauchte 494 Takte über Vordergrund, RX und B
hinaus. Die Mindestkosten 285 + 219 liefern zehn Takte Reserve.
Für zwei frühere Leerlaufaufrufe und x = 640 bleiben 49.
Die TX-Untergrenze von A ist eine alternative Erklärung. Beide
Untergrenzen dürfen nicht unbesehen addiert werden.

Ein Nachweis der früheren Aufrufe braucht keine genaue Timerphase.
Beispielsweise genügen zwei getrennt bedienbare Timer1-Anforderungen
bis +6.002, eine jeweils fortbestehende Freigabe und eine
Auswahlgelegenheit im Vordergrund danach vor der unterbrochenen
CLI. Die erste Anforderung muss vor Entstehen der zweiten am Vektor
quittiert sein. Sonst können sich zwei Anforderungen noch während
des Eintritts auf ein Flag reduzieren.
Wegen Vorrang und Selbstsperre sind beim Erreichen der CLI beide
früheren Aufrufe beendet. Für den Preis 397 muss zusätzlich der
Leerlaufweg beider Aufrufe feststehen. Ansonsten reichen auch
die direkt gezählten früheren Aufrufe. Aus zwei Sollperioden allein
folgt wegen möglicher Zusammenfassung von Flags keine solche Zahl.

## Gegenproben und Reichweite

Bei 17 statt 16 Restenden reichen zwei Leerlaufaufrufe nur bis
x + g = 131. Bei drei Takten weniger je RX reicht der Beleg mit
nur einem regulären Vorgänger für 170 nicht mehr. Die [Tests](grant_wire_test.py)
prüfen jeden Schnitt einschließlich Gleichheit und den ersten
offenen Takt. Eine offene Rechnung belegt keine Störung.
Der Ausschluss betrifft den [frühen B](early_current.md) mit
drei weiteren Enden. Zwei verbleibende Enden genügen dafür nicht.
Damit ist noch keine strikte Lesefrist für ein einzelnes Byte bewiesen.

Ab `research/task0032-ports`, Assertions aktiv, Python 3.12,
NetworkX 3.4.2, SOURCE auf 1f6acee1, Programme c48c392c und
1f6acee1. Keine Gerätefreigabe.

```sh
python3 -B -m parallel.d.grant_min "$SOURCE" 3000.zip 1436.zip 3002.zip 1438.zip
python3 -B -m parallel.d.grant_wire
python3 -B -m unittest parallel.d.grant_wire_test
```

SHA-256 der sortierten ersten Ergebniszeile mit LF
`7b8fa210e2af40fd3f6ccf15cfbed94daa97edf6bb2d18343cfbb4e7a3f141fb`.

## Schärfere Grenze mit dem gesamten COMPB-Raster

**Bei zwei regulären Vorgängern reichen alle 640 ersten Phasen**
und zusätzlich 57 Takte Drahtpause, wenn an s kein früherer B
mehr offen ist. Das gilt auch bei einem erst nach s fälligen
frühen B wie im vorbereiteten Gegenbeispiel, sofern alle seine
Vorgänger zeitgerecht bedient wurden. Ohne diese Zusatzbedingung
bleibt die einfachere Rechnung oben gültig.

Sei W die obige Mindestsumme einschließlich k RX, zunächst ohne B.
Aus dem [laufenden Raster](wrap_current.md) folgen vor s mindestens
⌊(s − 1) / 4096⌋ fällige B seit Reglereintritt. Der erste kann
spätestens bei 4.096 liegen. Bei Gleichheit mit s wird er hier
nicht berechnet. Sind alle diese Dienste beendet, liefert
`s₀ = W` und `sⱼ₊₁ = W + 232 · ⌊(sⱼ − 1) / 4096⌋` durch
Monotonie auf jeder Stufe eine Untergrenze. Der ganzzahlige
Anstieg endet, weil der Dienst weniger als eine Periode kostet.
Bei W = 7.960 ergibt sich noch 8.192. Ein weiterer Takt erzwingt
zwei Dienste und damit mindestens 8.425.

Auch bei offenem B an s müssen vor der Auswahl für das k-te
Byte bei k ≥ 1 schon mindestens ⌊640 · (k − 1) / 4096⌋ der
B-Dienste durch sein. Der früheste Abschluss ist 1 + 640 · (k − 1).
Die Rechnung nimmt das **Maximum** der beiden Untergrenzen, um
keinen Dienst zweimal zu zählen. Ohne Nachweis des freien B an s
nur die zweite Grenze benutzen.

| Frühere Aufrufe bei freiem B | s mindestens bei k = 13 | x + g bis für 3 von 16 |
|---|---:|---:|
| Keiner benötigt | 8.447 | 127 |
| Einer regulär | 8.732 | 412 |
| Einer Leerlauf | 8.844 | 524 |
| Zwei regulär | 9.017 | 697 |
| Je einer | 9.129 | 809 |
| Zwei Leerlauf | 9.241 | 921 |

**Bei 17 Enden und zwei Leerlaufvorgängern genügen sogar bei
offenem B an s bis zu 363 Takte für x + g.** Der engste Schnitt
ist k = 14. Bereits der 14. Abschluss liegt frühestens bei 8.321,
damit nach dem zweiten B. Bei k ≤ 13 genügt die alte Zeile bis 689.
Diese Verfeinerung erweitert die hinreichende Grenze 131 oben.
Bei unbekannten früheren Timer1 und x = 170 reichen die 127
der ersten Zeile für 16 Enden nicht. Die [Tests](grant_grid_test.py)
zählen die Fälligkeiten unabhängig vom Fixpunkt über alle Schnitte
mit 3 bis 24 Enden und prüfen den ersten ungedeckten Takt der
Rechnung. Keine Aussage über die gemeinsame Erreichbarkeit.

```sh
python3 -B -m parallel.d.grant_grid
python3 -B -m unittest parallel.d.grant_grid_test
```
