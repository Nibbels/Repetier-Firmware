# X44 · Die beiden Takte beim Widerruf des Hotends

**Beim Transportstopp mit Bettanforderung null reichen 675 Takte
ab der direkten CLI `0x27812`.** Damit besteht `0xe802 × 0x27812`
auch mit geteiltem Auftrag, TX bis 84 und Z-Probe, wenn der nächste
Timer1 frühestens bei 1.247 gewählt wird. Die späteste erste Lesung
liegt einen Takt vor der bisherigen Grenze 1.280. Eine abgelaufene
Heizfrist bleibt in dieser Rechnung ausdrücklich möglich.

## Voraussetzung und Ablauf

Arduino #2995, [langer innerer X-Schritt](wait_activecut.md) und
[Zeitbedingungen der direkten Sperren](wait_activewire.md) mit
intakten Objekten, Stapel, Zeigern, Registern und Uhren. Es gilt
die [Eigentümerschaft der Heizausgänge](../solo_auto_thermal.md).
Beide Widerrufe erfolgen ohne reservierte Messung. Timer3 läuft
durchgehend im Normalmodus mit Teiler 256. Die Vergleichsregister
und der Zähler werden nicht umprogrammiert. Kein verdeckter Treffer
oder älteres, unbemerkt gesetztes Flag. Zwischen dem Test beim
Eintritt in den alten Timer1 und TX vergehen höchstens 65.536
CPU-Takte. Ein durchlaufender Timer1 ohne zwischenzeitlichen
Vergleich oder Überlauf reicht dafür.

Bei der Abfrage `0xe5f8` muss jede noch positive Heizanforderung
das zugehörige Freigabebit in TIMSK3 besitzen. Alternativ genügt
ein dort nachweislich freies Vergleichsflag für den betreffenden
Kanal. Beim normalen Betrieb mit abgeschlossener Initialisierung
und den geschützten Schreibern ergibt sich die Zuordnung wie folgt.

* Die positive Veröffentlichung bei `0xe56a` und das Setzen des
  zur Kanalnummer gehörenden Bits bei `0xe572` liegen innerhalb
  der Sperre `0xe438` bis `0xe454`. Die aufgerufenen Helfer müssen
  ihre Register- und SREG-Zusagen einhalten.
* Die drei Zugänge zum Widerruf bei `0xdc1e` stehen unter CLI.
  Nach dem Löschen des Bits bei `0xdc66` setzt der gleiche Aufruf
  den Tastgrad bei `0xdc7c` auf null. Die Abschaltungen bei `0xd914`
  und `0xdb64` löschen beide Tastgrade vor TIMSK3. Die beiden
  anderen Nullschreiber gehören zur Initialisierung.
* Ein gesetztes, freigegebenes Flag führt im alten Timer1 über
  `0xe604` zur Abschaltung beider Kanäle. Kein beteiligter Interrupt
  veröffentlicht bis zur direkten CLI eine neue positive Leistung.

## Warum der längste Fehlerzweig ausscheidet

Der [Prüfer](wait_activelease.py) lässt den Fehleraufruf bei `0xdc16`
weiter zu, wenn die Subtraktion mit Überlauf einen zu kurzen oder
ungültigen Abstand ergibt. Nur nach bestandenem Zahlenvergleich
verbleiben bei der Zählerprobe 5 bis 12.500 Timer3-Schritte.

Bis zur Probe können ab dem Eingangstest einschließlich TX, altem
Rest und ganzer Abschaltung höchstens 65.536 + 84 + 501 + 795
CPU-Takte vergehen, also 262 Timer3-Schritte. Der frühere Treffer
desselben Vergleichs läge mindestens 65.536 − 12.500 = 53.036 Schritte
vor der Probe. Auch mit einem zusätzlichen Schritt bis zur Sichtbarkeit
des Flags reicht der Abstand. Vom Lesen des Zählers bis zum Flagtest
genügen selbst für beide Widerrufe 296 CPU-Takte oder zwei Schritte.
Bei mindestens fünf verbleibenden Schritten kann kein neuer Treffer
hinzukommen.

Damit fällt beim Hotend der Umweg `0xdbf0 → 0xdbf2 → 0xdc16` weg.
Der frühere Fehlerzugang bei `0xdbee` bleibt. Für das Bett entfällt
der entsprechende Fehler am Flagtest `0xdc12`. Auch ein erst bei der
zweiten Bettprüfung zu kurzer Abstand bleibt enthalten.

| Angeforderte Leistung | Einstellungen | Transport | Diagnose | HeatWait |
|---|---:|---:|---:|---:|
| Unbeschränkt | 711 | 717 | 718 | 794 |
| Bett null | 669 | 675 | 676 | 752 |
| Hotend null | 699 | 705 | 706 | 782 |
| Beide null | 647 | 653 | 654 | 730 |

F1 enthält den ersten Befehl nach SREG. Die Tabelle gilt am erreichten
Vergleich. Aus der Auswahl des Druckers allein folgt keine Nullleistung.

## Transport mit Bettanforderung null

Bei nächstem Timer1 ab 1.247 und den [CTC-Bedingungen](wait_resume.md)
genügen TCNT1 ≤ 1.749 und Z-Zeitbasis + TCNT1 ≤ 4.751.
Dann bleiben [bis RETI](wait_activereturn.md) höchstens 487 Takte.
84 + 487 + 675 = 1.246. RX liest nach weiteren 33 Takten.
Die zweite Auswahl liegt auch mit dem einmaligen
[Terminaldienst](wait_terminal.md) bis 1.246 + 149 + 82 + 2 = 1.479,
vor COMPB und Überlauf bei 1.532. Die weiteren Auswahlen wurden
über alle 10.196 gemeinsamen Phasen bis zum ersten abgebauten Rückstand
geprüft. Ein um einen Takt früher zugelassener Timer1 genügt bei
diesen Obergrenzen in keiner dieser Phasen. Das ist eine Gegenprobe
zur Rechnung und kein gemessener Byteverlust. Bei D unter 65.280
genügen 1.243 Takte, die erste Lesung erfolgt bis 1.275.

## Nachprüfung

Mit aktiven Assertions ab `research/task0032-ports` nach dem
[verknüpften Rückweg](wait_activereturn.md).

```sh
python3 -B -m unittest joint.wait_activelease_test joint.wait_activewire_test
python3 -B joint/wait_activelease.py "$W/source" "$W/2995.zip" | tail -1 | sha256sum
```

SHA-256 der letzten Zeile mit LF
`530a424dff5ea4cefc08a9e415327c2a1b2a290fdb30deeee899252567e419fc`.
Die [Gegenrechnung](wait_activelease_test.py) prüft den umlaufenden
Vergleich, die Grenztakte und die getrennten Dienstfolgen. Keine
bedingungslose Kürzung der Paarliste und keine Hardwarefreigabe.
