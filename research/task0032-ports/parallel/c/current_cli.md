# Die erste Auswahl vor der zweiten CLI

Für den Anschluss N57 → N59 muss der Planer **vor der Fälligkeit F
des letzten N55-Dienstes** erstmals die Befehlsgrenze direkt nach
`IN r25,SREG` bei `0x15724` erreichen. Alle Zeiten in CPU-Takten
ab Reset. Es gelten der [unveränderte Vorlauf und die Timerbedingungen](current_cut.md)
mit F = 144.113.997 und S + 640 > 144.067.920. S ist das erste
Startbit von N58. Die Spalten mit Folge-RX verlangen zusätzlich
lückenlosen Versand bis zum jeweils angegebenen Byte.

| Zwischenbytes | Früheste Grenze ab S | Kein Anschluss ab S | Bezahlte Folge-RX | Früheste Grenze mit Folge-RX ab S | Kein Anschluss mit Folge-RX ab S |
|---|---:|---:|---:|---:|---:|
| 66 | 20.841 | 144.093.156 | 5 | 21.251 | **144.092.746** |
| 84 | 30.109 | 144.083.888 | 2 | 30.273 | **144.083.724** |

Alle Ausschlüsse gelten einschließlich der angegebenen Startzeit.
Über die Erreichbarkeit eines Anschlusses davor sagen sie nichts aus.
Statuslänge und tatsächliche Reihenfolge der Antworten bleiben Bedingungen.

## Erste Auswahl oder Ausführung der CLI

Vor der zweiten LDS steht `CLI` bei `0x15726`. Sei A die erste
Auswahlmöglichkeit an dieser CLI unmittelbar nach dem IN. Das IN
verändert das I-Bit nicht. Auch wenn IN selbst der Pflichtbefehl
nach RETI war, kann Timer1 bei A gewinnen. Bei A ≥ F geschieht
dies im Modell zwingend. Der danach zum Vordergrund zurückkehrende
Dienst hat N55 bereits entnommen. Eine positive Prüfung ist dann
ausgeschlossen.

Wurde bei A < F noch ein anderer Dienst gewählt, kann er erst nach
F zur CLI zurückkehren. Diese CLI darf dann vor Timer1 laufen.
Deshalb muss A < F gelten, die tatsächliche Ausführung der CLI
kann später liegen. Die [Bedingung LDS2 ≤ I − 19](current_guard.md)
verwendet die tatsächliche Auswahl I des entnehmenden Timer1.

## Mindestarbeit auf beiden Bildern

Der [Prüfer](current_cli.py) verfolgt die verlinkten Pfade von
`updateLookahead` ab `0x151d6` bis einschließlich IN. Er lässt
beide Verzweigungsausgänge zu, berücksichtigt die Breite übersprungener
Befehle und ordnet jedem RET seinen eigenen Aufruf zu. Er schließt
einen Sprung direkt zur zweiten CLI aus. Einschließlich CALL bei
`0x294c6` und der Helfer sind mindestens **2.132 eigene Takte** nötig.

Vorausgesetzt sind Eintritt mit gesetztem I-Bit, reguläre Rückkehr,
korrekte Register- und Stackwiederherstellung durch Interrupts und
gültige Adressen für indirekte Speicherzugriffe. Der Prüfer verfolgt
die SREG-Sicherungen in r0 bzw. r14 bis zum zugehörigen OUT. Am IN
ist jede Sperre aufgehoben. Zwei Gegenproben mit Timer1 genau am
Ende des IN wählen ihn vor der CLI, einmal nach einer Rückkehr
direkt zum IN, einmal im normalen Verlauf.

* **66 Bytes.** Der [gesunde ACK59-Pfad](current_floor.md) mit
  erfolgreichem erstem Sendeversuch veröffentlicht frühestens bei
  S + 18.709. Erst danach wird der G1 aufgerufen.
* **84 Bytes.** Unter den [Bedingungen für den 35. TX-Dienst](current_cut.md)
  liegt seine Auswahl frühestens bei S + 27.788. Er benötigt
  74 Takte einschließlich RETI. Der erfolgreiche Aufruf von
  `tryWriteSpan` für ACK59 muss das Freigeben des 35. Platzes beim
  Lesen des Leseindex bereits sehen. Andernfalls wäre für die sieben
  Zeichen zu wenig Platz. Ab dieser LDS bei `0x33a12` bis einschließlich
  TX-Kopf bei `0x33a54` benötigt er 115 Takte. Erst danach darf
  N59 aufgerufen werden. Alle 64 Ringlagen werden geprüft.

## Folgebytes während der Mindestarbeit

Die Zusatzrechnung beginnt im ersten Fall bei S + 16.640, im
zweiten bei S + 27.788. Bis A werden nur strikt dazwischen liegende
Byteenden gezählt. Zwei dürfen noch in der Empfangshardware stehen.
Am Vordergrundpunkt A läuft kein Interrupt mehr. Jedes übrige Byte
hat daher im gesunden Pfad 82 weitere RX-Takte benötigt. Diese
überlappen weder die Vordergrundarbeit noch den nicht verschachtelten
TX-Dienst. Ein RX nach der Untergrenze und vor der tatsächlichen
Auswahl von TX35 zählt ebenfalls.

Bei 66 Zwischenbytes reichen 20.841 Takte bis zu sechs weiteren
Byteenden. Vier Dienste verschieben A mindestens auf S + 21.169,
damit ist schon das siebte Byte von N60 fällig. Fünf Dienste
ergeben die Tabellenzeile. Bei 84 Zwischenbytes liegen zwischen
27.788 und 30.109 die Drahtenden 44 bis 47 ab N58. Hierfür muss
der Host durchgehend bis Byte 2 von N61 senden. Zwei Dienste
genügen für die schärfere Untergrenze.

Ab `research/task0032-ports` mit CPython 3.12, NetworkX 3.4.2
und aktiven Assertions. Die Eingaben von [current_floor](current_floor.md)
und [current_cut](current_cut.md) separat wie dort beschrieben prüfen.

```sh
python3 -B -m parallel.c.current_cli /pfad/18417850806.zip /pfad/18417686577.zip
```
