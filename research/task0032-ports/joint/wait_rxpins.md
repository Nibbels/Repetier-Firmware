# X44 · Alle Z-Schalterentscheidungen im festen ASCII-Block nach G28

**73.728 vollständige Pfade mit je 64 gelesenen Bytes.**
Im verknüpften Simulator für Arduino #2995 blieb jede Lesung unter
1.280 Takten. Die größte Verzögerung betrug **954 Takte** bei Zeichen
44. Zeit null ist das erste Byteende bei 114.638.895. Der
[Prüfer](wait_rxpins.py) lässt ab dem Timer1-Flag bei −12 das gelesene
obere Z-Endschaltersignal bei jeder Korrekturprüfung neu wählen.
Dasselbe gilt für den Richtungsvergleich vor dem STEP-Impuls.

## Was variiert wird

Der Simulator durchläuft den Start und das einzige G28 bis zum
[Schleifenkopf](wait_rxstop.md). Das zweite Prüfmerkmal ist der
[Speicherstand direkt vor Timer1](wait_rxphase.md), einschließlich
des dritten positiven Korrekturschritts. Die Pins werden nur bei den
beiden im Programm tatsächlich erreichten Lesezugriffen variiert.

| Befehl | Gelesene Stelle | Auswahl |
|---|---|---|
| `0x1fe80` | `0x0100`, Bit 1 | Z begrenzt oder frei |
| `0x311c2` | `0x0109`, Bit 1 | DIR abweichend oder passend |

Vor dem Befehl kopiert der Prüfer den Interpreterzustand. Auf jedem
Zweig ersetzt er ausschließlich das betreffende Bit im Rückgabewert.
Die Firmware entscheidet selbst über die Flanke. Tastenscan und
übrige Bits bleiben gleich. Ein abweichender DIR-Lesewert ist eine
Testeingabe und keine Aussage über den elektrischen Ausgang.

Das Fenster endet nach +41.599. Die UART erhält denselben
[64-Byte-Block](wait_rxshift.md) mit Abstand 640 ohne Versatz. Anfang
und Timer bleiben fest, die sonstigen Modellwerte ebenfalls. Damit
sind weder alle Phasen des UART noch beliebige Vorgeschichten von G28
kombiniert. Der [separate ADC-Nachweis](wait_rxsum.md) behandelt die
Abhängigkeit von den Wandlergebnissen.

## Vollständigkeit

Zwölf bis zum Leerlaufvergleich bei +32.999 getroffene Entscheidungen
liefern 4.096 Präfixe. Die tatsächliche Zahl weiterer Abfragen hängt
vom Pfad ab.

| Abfragen insgesamt | Blätter |
|---:|---:|
| 15 | 8.192 |
| 16 | 32.768 |
| 17 | 32.768 |

Kein Bitwort kommt zweimal oder als Anfang eines anderen vor.
Das Verlängern aller Wörter auf 17 Stellen mit allen freien
Endungen ergibt genau 131.072 Wörter. Der Prüfer fordert beide
Bedingungen. Der Pfad mit durchgehend gesetzten Bits stimmt für
alle 64 Lesungen mit den vier gebundenen Referenzfahrten überein.
Die Teilbäume der beiden äußeren Präfixe werden nochmals aus dem
unveränderten gemeinsamen Schnitt begonnen.

Auf jedem Pfad stimmen Inhalt und Reihenfolge im RX-Ring. Kein
Verlustbit, kein Terminalbyte, keine aktive Bewegung und kein
belegter Bewegungsring werden akzeptiert. Der Prüfer vergleicht die
Ablage ab G28, die Anzahl der Interruptentscheidungen und die
letzte ADC-Veröffentlichung. Das Maximum der 4.718.592 Lesungen
ist ein Ergebnis des gewählten Modells. Die ersten langen Präfixe
sind bei dieser Zählung in mehreren Pfaden enthalten.

## Schnitt für Zeichen 57

Bei freier zwölfter Abfrage ist Timer1 bei +34.861 fällig. In
sämtlichen **2.048 Präfixen** hat RX bis zu seiner Auswahl genau
die Zeichen 1 bis 55 gelesen. Die TX-Indizes sind gleich. In
24 Fällen ist UDRIE0 noch gesetzt. Ein leerer TX kann dann bis
zu 61 Takte kosten. Das Maximum aus Auswahlverzögerung zuzüglich
dieses möglichen TX beträgt **62 Takte**. Für diesen Schnitt liest
der Prüfer keine spätere Verzögerung als Voraussetzung ein.

| Zeichen ab M104 | 56 | 57 | 58 | 63 | 64 |
|---|---:|---:|---:|---:|---:|
| Höchstes gemessenes Alter in Takten | 394 | 321 | 732 | 527 | 424 |

## Wiederholung

Wie bei [wait_rxshift](wait_rxshift.md) mit aktiven Assertions,
vorbereiteten Referenzfahrten und Prozessstart über `fork`.

```sh
python3 -B -m unittest joint.wait_rxpins_test
python3 -B joint/wait_rxpins.py "$FW2992" "$ZIP2992" "$BOOT" "$OBJDUMP" "$APP2995" "$ZIP2995" "$RUN" --jobs 7 | grep '^WAIT_RXPINS ' | sha256sum
```

SHA-256 der Ergebniszeile samt LF
`c46e0ab2c0fe425bd195a304b8a1b271aeba8008cbec8a484defae786e60e3a4`.
Die Zeile enthält einen weiteren Prüfwert über jede Wahlfolge, den
zugehörigen Timer1-Schnitt und alle 64 Lesealter in fester Reihenfolge.
Keine Freigabe am Gerät.
