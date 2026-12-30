# X44 · Der erste G1 kann die frühen Timer1-Entscheidungen nicht ändern

Auf Arduino #2995 kann im festen ASCII-Block nach G28 bis einschließlich
**+41.599** noch kein Warteeintrag der Bewegungsqueue veröffentlicht
sein. Zeit null ist das M von M104. Beim letzten möglichen ersten
Empfangsfehler liegt die untere Zeitgrenze für den ersten Aufruf
der Veröffentlichung bei **+41.724**. Die Differenz von 125 Takten ist
eine Reserve der Rechnung. Sie sagt nichts über die übliche Wartezeit
beim Drucken aus.

## Welche Arbeit unvermeidlich ist

Es gelten das [ASCII-Profil](wait_activeascii.md), der [gebundene
Schleifenkopf](wait_rxstop.md), [die Vordergrundbedingungen](wait_rxfeed.md)
und die gültigen Register, Rückkehradressen, Stack- und Objektgrenzen
des Modells. Keine Bedienaktion, kein Jog, kein Terminal, keine
Fremdschreiber. Ein Fehler im vorangehenden Start oder ein anderes
Druckprogramm ist damit nicht abgedeckt.

Der [Prüfer](wait_rxenqueue.py) bindet das Speicherbild und den
Stackzeiger am Schleifenkopf. Er hält die bei G1 vor dem ersten
Schreibzugriff gelesenen Planungsdaten fest. Bis zum ersten G1 sind
G28, M104 und M105 die einzigen regulären Befehle. G28 ist bereits
abgeschlossen. Nur für die beiden M-Befehle wird der Dispatcher
weiterverfolgt. Die Bewegungsfreigabe bei `0x1607c` schreibt die
bereits vorliegende Eins. Die E-Nachlaufzeit bei `0x0a39` steht
auf null, daher entfällt das Dekrement bei `0xec08`. Der Jog-Eintrag
bleibt 255. Die Schreiberprüfung umfasst direkte Zugriffe und die
bekannten Objektbereiche unter den genannten Zeigerannahmen.

Das LF von `G1 Z0.2 F300` ist Zeichen 28 bei +17.280. Selbst wenn
alle früheren Arbeiten kostenlos wären, blieben folgende Eigenzeiten.

| Teil | Von | Bis vor | Takte |
|---|---|---|---:|
| ASCII-Zeile auswerten | `0x5110` | `0xf964` | 2.648 |
| Ersten G1 ausführen | `0x341e8` | `0x22ed6` | 15.271 |

Der Prüfer führt beide Befehlsplätze im verknüpften Programm aus.
Für die Auswertung werden alle Stacklagen oberhalb der statischen
Daten und einige zusätzliche Randlagen geprüft. Für die Ausführung
gilt der Stack des äußeren Schleifenkopfs. Vorbelegte Arbeitsregister
dürfen gesichert und restauriert werden. Der Prüfer verfolgt die
tatsächlichen Eingaben und prüft die Zeit jeder ausgeführten Kante.
Die erste Zeitgrenze ist damit +35.199.

## Warum die Rechnung keinen späteren Empfang voraussetzt

Für jede der 64 möglichen Positionen einer ersten verspäteten Lesung
darf nur das streng frühere Präfix als Zeuge dienen. Gezählt werden
nur vollständig vor der bisherigen Untergrenze beendete Dienste.
Kein solcher Dienst kann innerhalb der Eigenzeiten des Vordergrunds
liegen. Ein eingeschobener RX zählt getrennt von Timer1.

* Die fünf Timer1 ab +17.994 bis +29.998 kehren nach der
  [Leerlaufrechnung](wait_rxtimeline.md) jeweils innerhalb von 2.667
  Takten zurück. Vor +35.199 ist noch keine Veröffentlichung möglich.
  Jeder dieser Dienste kostet mindestens 499 eigene Takte.
* Ein erfolgreiches früheres RX speichert das Byte. Der kürzeste
  vollständige Weg über `0x29fca` kostet 82 Takte. Das Ende wird mit
  Byteende + 1.279 + 49 nach oben begrenzt. Für das LF selbst zählt
  der vollständige RX, weil er frühestens beim LF beginnen kann.
* Jeder gezählte COMPB benötigt mindestens 232 Takte. Als Zeuge für
  seine Rückkehr dient ein [früherer RX nach dem Flag](wait_rxpoll.md).
  Seine höhere Priorität sichert die Reihenfolge.

Bei den letzten beiden Positionen genügen zwei Verfeinerungen.

| Ausgangsgrenze | Timer1 | COMPB | RX | Neue Untergrenze |
|---:|---:|---:|---:|---:|
| 35.199 | 5 | 4 | 26 | 40.754 |
| 40.754 | 5 | 5 | 35 | 41.724 |

Beide Zeilen rechnen ab +35.199. Es wird kein Dienst doppelt gezählt.
Für frühere Positionen genügen bereits die Ausgangsgrenze oder die
erste Zeile. Damit gilt die leere Queue bis zur jeweils betrachteten
Frist, auch wenn gerade diese Lesung untersucht wird.

## Wiederholung

Wie bei [wait_rxphase](wait_rxphase.md), mit aktiven Assertions.

```sh
python3 -B joint/wait_rxenqueue.py replay "$FW2992" "$ZIP2992" "$BOOT" "$OBJDUMP" "$APP2995" "$ZIP2995" | tail -1 | sha256sum
python3 -B -m unittest joint.wait_rxenqueue_test
python3 -B joint/wait_rxenqueue.py "$SOURCE" "$ZIP2995" "$RUN" | sha256sum
```

SHA-256 der Ergebniszeilen jeweils mit LF

* Vorlauf `146396574a51ed082693312b5b0603551c7d1cae4a41eb5604646605a738034c`
* Rechnung `4c54ad126095265d3d12795ab613251eb3c225fc4dd051e56fce797195049cac`

Die [Tests](wait_rxenqueue_test.py) prüfen Zeitgrenzen, Eingabebytes
und gesicherte Arbeitsregister. Keine Hardwarefreigabe.
