# X44 · Wann der letzte E-Dienst für den RX-Nachweis genügt

Bei festem E-Intervall 36 darf die letzte autonome COMPA-Auswahl
bei der Auswahl von TX nach einem Schritt bis zu **1.146 Takte**
zurückliegen. Nach einem Richtungswechsel sind es 1.346. Der bisherige
Wert von 1.072 gilt auch nach einem Wartedienst. Diese drei Grenzen
sichern den Anteil A ≥ 1.398 der [gemeinsamen Frist](../solo_auto.md#wie-viele-zeitkurven-müssen-wir-wirklich-prüfen)
für die fortgesetzte Fahrt. T ≥ 1.398 für den nächsten Timer1 bleibt
gesondert nachzuweisen. Alle Zeiten sind CPU-Takte.

## Zwei mögliche Zeitstempel

[Der Prüfer](spacing.py) liefert je eine Grenze für die Zeit seit der
letzten Auswahl oder seit dem Ende ihres RETI. Ein einziger geeigneter
Zeitstempel genügt. Alle zwischenzeitlich verstrichenen Takte bis
zur TX-Auswahl zählen mit, auch die anderer Dienste.

| Voriger COMPA bei I = 36 | Mindestabstand ab Auswahl | Mindestabstand ab Ende RETI | Alter seit Auswahl höchstens bei A ≥ 1.398 | Alter seit Ende RETI höchstens bei A ≥ 1.398 |
|---|---:|---:|---:|---:|
| Rest abgewartet | 2.470 | 2.322 | 1.072 | 924 |
| E-Schritt | 2.544 | 2.321 | 1.146 | 923 |
| Richtung geändert | 2.744 | 2.577 | 1.346 | 1.179 |

Ist der vorige Dienst unbekannt, reichen damit höchstens **923 Takte
ab Ende RETI**. Für die breitere Bedingung A ≥ 1.415 sinken die beiden
Altersgrenzen je Zeile um 17 Takte. Dort deckt der gemeinsame Eckpunkt
mit T ≥ 1.415 nur 316 von 328 Paaren ab. Die zwölf weiteren Paare
bleiben separat. Der Prüfer weist für alle gemeinsamen Eckpunkte
auch den um einen Takt älteren Grenzfall nach. Dieser überschreitet
die betrachtete hinreichende Grenze. Ob der tatsächliche Ablauf
die Lesefrist verletzt, folgt daraus nicht.

## Vom Programm zur Zeitgrenze

Beide HEX-Dateien ergeben dieselben Interruptbefehle. Der Prüfer
verfolgt im Handler ab `0xd8cc` die 34 Wege zu den drei möglichen
Zählerproben. Eintritt und Vektorsprung zählen vorsichtshalber mit
null. Er bindet das Laden von acht nach r18 und alle Einsprünge
in die Pulsschleife an die Befehle bei `0xda4a` bis `0xda4e`.
Damit sind acht Durchläufe nötig. Für die beiden Vergleiche mit
255 gelten die [bereits geprüften Restwerte](interval.md) und
das feste Intervall. Auf dem Pulsweg ist das Intervall ungleich null.

| TCNT0-Probe | Bis vor IN mindestens | Ab Beginn IN bis einschließlich RETI | Neuer Abstand im Zähler |
|---|---:|---:|---:|
| Warten bei `0xd990` | 101 | 47 | Rest + 1 |
| Schritt bei `0xda80` | 175 | 48 | I + 1 |
| Richtung bei `0xdae8` | 119 | 48 | 41 |

Ab dem gemeinsamen Schreiben von OCR0A bei `0xd996` verbleiben
44 Takte einschließlich Flaglöschung und Rückkehr. Ab Beginn
der Lesung kommen drei bzw. vier Takte hinzu. Bei Abstand d bis
zur Gleichheit kann das neue Flag frühestens nach 64 × d + 1
Takten anstehen. Der Prüfer rechnet alle 256 Zählerstände und
64 Vorteilerphasen einschließlich Überlauf durch. Für den Abstand
ab Auswahl kommt die linke Zeitspalte hinzu. Für den Abstand ab
Ende RETI wird die mittlere abgezogen. Nach einem E-Schritt sind
das bei I = 36 also 37 × 64 + 1 − 48 = 2.321 Takte.

Die Wartezeit kann auch 40 betragen. Der kleinere mögliche Rest I
liefert die kürzere Frist. Bei festem I von 37 bis 40 steigen
die Mindestabstände für Warten und Schritt je zusätzlichem Tick
um 64 Takte. Die Richtung behält ihren Abstand. Die Ausgabe für
I über 36 zeigt die Umrechnung derselben A-Vorgabe. Für die Übertragung
des gesamten RX-Ergebnisses müssen alle anderen Intervallbedingungen
erneut geprüft werden.

## Geltungsbereich und Wiederholung

Es gelten die [Timerbedingungen](../solo_tx_balance.md#abstand-zum-folgedienst),
die [Schreiberprüfung](../solo_auto_cooldown.md) und ein abgeschlossener
Reset oder ein belegter gültiger Startzustand. Der vorherige Dienst
muss den nächsten Vergleich selbst programmiert und das alte Flag
rechtzeitig gelöscht haben. Die Rechnung ab RETI verlangt die
ungestörte Befehlszeit ab IN. Eine fremde Neuprogrammierung,
erneute Freigabe mit altem Ziel, ein unbekannter kurzer Rest oder
ein Intervallwechsel erlauben diese Umrechnung nicht. Eine tatsächliche
Vorgeschichte wird nicht vorausgesetzt oder als geprüft gezählt.

Im [Arbeitsordner der gemeinsamen Prüfung](../solo_auto.md#wiederholen)
mit einem per `--verify` erstellten RX-Bericht oder einem der beiden
kombinierten Berichte ausführen. Für die Codeprüfung sind immer die
beiden ursprünglichen Archive vom selben Stand erforderlich.

```sh
python3 -B advance/spacing.py "$W/source" "$W/2995.zip" "$W/1431.zip" "$W/pruefung.json"
```

Der Lauf bindet die zwölf Modelle einschließlich der getrennten
Z-Bedingung an ihre gemeinsame Prüfsumme. Für die vier Modelle ohne
zusätzliche Mindestwartezeit vor COMPA prüft er je Variante an allen
gemeinsamen Eckpunkten die ursprünglichen Einzelkurven. Er löst bei
festem T jede Kurve nach dem kleinsten A auf. Das Maximum muss genau
dem gemeinsamen A entsprechen. Leere Kurven bleiben unverändert
sichtbar. Beide Bauwege bestehen jeweils 84 Ausführungen und zehn
Gegenproben. Die 930 Prüfungen der Altersgrenzen liefern mit dem
seriellen RX-Bericht, dem Referenzpaar und dem aktuellen Vergleich
dieselben Werte. Es gilt `releaseProof=False`.
