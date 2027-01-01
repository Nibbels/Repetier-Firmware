# TX unmittelbar vor der CLI im produktiven X-Weg

**Genau eine solche Auswahl vor 0x2c07a**, bei S = 144.812.601
und t = 146.424.939. Der [Prüfer](current_x.py) durchsucht die
16 [Ausschnitte](current.md) von #3006 ab der ersten Verzweigung.
Unter 5.012 TX-Auswahlen liegen 982 innerhalb von Timer1. Die
gemeinsamen Präfixe zählen je Versuch. Keine Auswahl vor 0x2c49e.
Das ist eine Suche in den Aufzeichnungen. Es handelt sich nicht um
Wahrscheinlichkeiten für einen Druckauftrag.

## Die zugehörige Fahrt

N59 ist die aktive Bewegung, die Belegung beträgt 26. Der X-Schritt
beginnt bei t − 642 und endet bei t − 394. E-Netto 172, Saldo null,
Vorhalt 5, Richtung positiv, Wartewort null, Intervall 36. COMPA
ist gesperrt. Motor-Z und nominales Z stehen auf 717. Keine
ausstehende Korrektur oder E-Grundbuchung in diesem Timer1.
Der nächste Reglereintritt folgt erst bei t + 58.539.
Im Intervall bis +4.084 ist kein Heiz-CLI-Eintritt verzeichnet.

Die UART-Hardware für RX ist leer. Die 76 ungelesenen Bytes sind
N86 bis N89 einschließlich. N85 wurde bei −2.860 in die Befehls-FIFO
aufgenommen. Das Zeichen 8 von ok 85 liegt im Schieber. Der TX-Ring
enthält die Ziffer 5, CR und LF. Die TX-Interrupts sind daher
unterschiedlich zu bewerten.

| Vorgang | Auswahl ab t | UDR | RETI | Ende des Zeichens |
|---|---:|---:|---:|---:|
| TX 5 | 0 | 42 | 74 | 1.280 |
| TX CR | 640 | 682 | 714 | 1.920 |
| TX LF | 1.282 | 1.324 | 1.356 | 2.560 |
| TX leer | 1.920 | – | 1.981 | – |
| RX N90 Byte 1 | 3.840 | 3.873 | 3.922 | 3.840 |
| RX N90 Byte 2 | 4.480 | 4.513 | 4.562 | 4.480 |

Der erste Timer1 kehrt bei +287 zurück. N90 darf sein erstes
Startbit bei +3.200 setzen. Das erste Ende liegt also innerhalb von
4.084 Takten. Es gab **keinen alten Empfangsrückstand** und während
des ausgewählten TX kein neues Ende. Somit sind die Voraussetzungen
für die [Rechnung von D](https://github.com/Nibbels/Repetier-Firmware/blob/012266020c78108b7f858612a3e8d1c61a6ea9de/research/task0032-ports/parallel/d/next_ack.md)
hier nicht gemeinsam erreicht. Insbesondere wäre es falsch, den
gesamten Abstand von 4.084 Takten für den Sender zu sperren.

Der Prüfer bestätigt die drei CLI-Stellen im jeweiligen ELF. Die
[Paarprüfung](current_check.py) gibt den Treffer unter `txSites`
einschließlich alter Inhalte, Intervallen und Empfangsdaten aus.
SHA-256 `ceb50ba396619276223a957e06f3b6718066c979c7f6ac789419858112782ef9`.
