# X44 · Timer1 nach der dritten Z-Flanke

**Beim Leerlaufvergleich +32.999 bleiben zwei Folgetermine.** Ist die
Z-Frist beim Abfragen des oberen Endschalters freigegeben, entsteht
bei +34.861 eine Fortsetzung. Bei gesperrtem Schalter läuft der
Leerlauf bis +36.000. Die letzte Zählerprobe kann den ersten Termin
hier um keinen Takt verschieben.

Bezugszeit ist das erste Byteende des zweiten ASCII-Blocks auf Arduino
#2995. Es gelten der [gebundene Vorlauf](wait_rxepoch.md), das
[CTC-Modell](wait_rxorigin.md), die [Annahmen über UART und die
Leerlaufkette](wait_rxpair.md) und die dort referenzierten Grenzen für
Vordergrund und Timer0. Die genaue Phase gilt für den gemeinsamen
Simulatorvorlauf. Alle Zeiten nach dem Schnitt sind Schranken unter
diesen Bedingungen. Der Leerlaufzweig endet mit der ersten belegten
Queue bei der Entnahmeentscheidung.

## Schnitt vor Auswahl von Timer1

Der [Prüfer](wait_rxphase.py) kontrolliert im Modus `replay` zuerst das
[Speicherbild nach G28](wait_rxstop.md). Bei 114.631.715 steigt STEP
zum dritten Mal. Bei 114.631.740 erreicht der Simulator den Befehl
`0x3121c`. Der Abstand zum letzten Vergleich beträgt dort 544 Takte.
Die effektive Zählerprobe liegt einen Takt später. Das nachfolgende
Speicherbild bestätigt den Unterschied unmittelbar.

Bei 114.638.884 ist das Flag bei −12 fällig. Vor dessen Bedienung
steht der Programmzähler auf `0x90d6`. Seit der letzten Epoche bei
114.635.882 ist noch keine weitere Periode gutgeschrieben.
`ageAtEpoch_` beträgt 4.141, also 114.635.882 − 114.631.740 − 1.
`skipCompare_` und `stepperWait` sind null. Der Motor steht bei 3,
das Ziel bei 13, die angewandte Korrektur bei 3 und die Softwaregrenze
bei 256.000. Die gespeicherte Stufe ist 12. Der DIR-Ausgang ist auf
positiv gesetzt. Bit 1 von `0x0100` ist ein Eingang. Die Rechnung lässt
bei jeder Abfrage beide Werte zu, ebenso beide DIR-Lesewerte.

Die [Leerlauffolge](wait_rxtimeline.md) und der
[Nachweis bis zur ersten Fortsetzung](wait_rxorigin.md) schließen
einen weiteren Vergleich vor der jeweiligen Rückkehr aus. Das
vorläufige TOP von 61.000 schützt auch die Proben in der ISR. Damit
bleiben die Vergleichsflags bei den Zwischenprüfungen gelöscht.
Bis einschließlich +32.999 folgen zwölf Gutschriften zu 3.001.
Das Alter ist jetzt 40.153. Zehn positive Restschritte bringen eine
Bremsstufe von 6, wirksam bleibt 12. 42.014 − 40.153 ergibt TOP 1.861
und 1.139 Resttakte. Bei gesperrter Frist liefert `0x31004` den
Weg zur Nullrückgabe. Dort ändert sich die Stufe noch nicht.

## Warum der Zuschlag bei +32.999 nicht gewinnt

Bei +32.074 ist ein vor Zeichen 51 begonnener TX fertig. Das Ende
von Zeichen 49 liegt bei +30.720. Selbst mit 1.279 bis zur Lesung
und weiteren 49 Takten bis RETI ist es bereits erledigt. Wartet
Zeichen 51 noch, kann kein TX hinzukommen. Der [Vorgänger](wait_rxpair.md)
endet spätestens bei +32.232. Ab dem späteren Schnitt zählen höchstens
Zeichen 50 und 51, ein COMPB und drei Vordergrundöffnungen samt
Anschnitt. 32.232 + 2 × 82 + 339 + 212 + 6 = 32.953. Somit kann
selbst bei vorheriger Zweierfolge kein RX bis Zeichen 51 in den
Leerlauf bei +32.999 hineinreichen.

Die zehn Öffnungen reichen bis zum eigenen Takt 440. Mit 214 für
den Vordergrund, einem laufenden Dienst und neun Verdrängungen
liegt die letzte spätestens bei 32.999 + 440 + 214 + 10 × 82 = 34.473.
COMPB bei 32.145 ist bereits erledigt. Der nächste Timer0-Dienst
ist erst ab 36.177 möglich. Als RX bleiben die Enden 32.640, 33.280
und 33.920.

Die erste mitgerechnete TX-Auswahl liegt frühestens bei 32.999 − 74.
Alle Schreibzugriffe liegen bei Auswahl + 42. Schieberegister und UDR
erlauben einen vierten Schreibdienst frühestens bei Auswahl 34.205.
Vor ihm kann nur ein leerer TX als anfänglicher Überhang vorkommen.
Ein leerer TX innerhalb von Timer1 schaltet UDRIE0 bis zur nächsten
Vordergrundfreigabe ab. Vor dem vierten Schreibdienst stehen daher
höchstens 32.999 + 440 + 214 + 3 × 82 + 3 × 74 + 61 = 34.182 Takte
zur Verfügung. Der vierte Schreibdienst entfällt.

Für die endgültige Rechnung zählen beide leeren TX vorsorglich mit.
Der Zuschlag aus fremder Arbeit ist 214 + 3 × 82 + 3 × 74 + 2 × 61
= 804. Selbst mit den 937 eigenen Takten des breiteren Vorgängergraphen
und vier Takten Abgrenzung bleibt die erneute Z-Probe vor 34.860.
Der Zweig mit bereits erreichtem Termin entfällt deshalb. Mit dem
engeren Graphen kann die Mindestfrist aus der letzten Zählerprobe
höchstens 32.999 + 804 + 914 + 133 = **34.850** erreichen.
Der reguläre Termin bleibt mit elf Takten Abstand erhalten.

## Vierter Versuch und weitere Leerlaufvergleiche

Die ersten fünf Öffnungen im Leerlauf liegen bei 165, 166, 167,
225–228 und 226–229 eigenen Takten. Die Fortsetzung öffnet zunächst
siebenmal bei 194–197, 195–198, 196–199 und viermal fortlaufend von
210–213 bis 213–216. Die übrigen Öffnungen folgen jeweils direkt
aufeinander. Die Tabelle enthält eigene Takte ab Auswahl einschließlich
Vektorsprung. Die letzte Spalte zählt ab der letzten Öffnung.

| Aufruf | Erste späte Öffnung | Letzte späte Öffnung | Probe spätestens | RETI spätestens | Rest bis RETI |
|---|---:|---:|---:|---:|---:|
| Leerlauf vor Termin | 433–436 | 437–440 | 914 | 1.027 | 587 |
| Leerlauf gesperrt | 499–502 | 503–506 | 980 | 1.093 | 587 |
| Leerlauf mit Flanke | 599–611 | 603–615 | 1.089 | 1.202 | 587 |
| Fortsetzung gesperrt | 526–529 | 528–531 | 897 | 1.010 | 479 |
| Fortsetzung mit Flanke | 626–638 | 628–640 | 1.006 | 1.119 | 479 |

Sowohl bei +34.861 als auch bei +36.000 ist die Z-Frist erreicht.
Bei gesperrtem oberen Schalter springt `0x311b2` über `0x310f2`
zur Rücksetzung auf 15. Das Alter bleibt erhalten. Der nächste Termin
liegt frühestens bei 32.999 − 40.153 + 51.017 = 43.863. Bei freier
Flanke setzt `0x31294` die Stufe auf 11. Für neun Restschritte
beträgt die Bremsstufe 7. Von der neuen Zählerprobe an sind mindestens
39.013 weitere Takte nötig, also bis mindestens 73.874. Eine spätere
Umkehr des Endschalters hebt keine dieser Grenzen auf. Die automatische
Rücksetzung nach 102.034 Takten bleibt außer Reichweite. Der Prüfer
führt die verknüpften Befehle mit 16 Kombinationen aus den drei
unabhängigen Schalterabfragen und DIR aus. Gegenproben verschieben
die letzte Zählerprobe um einen Takt über die Anhebungsgrenze und
lassen eine Periodengutschrift aus.

Nach einer Fortsetzung bei +34.861 bleibt der nächste reguläre
Termin +36.000. Die letzte Probe darf ihn jetzt anheben. Mit einem
Überhang und zehn möglichen Einschüben genügen 214 + 11 × 82 +
(493 − 82) = 1.527 Takte. Der Überlauf kostet höchstens 80.
Ein zweiter COMPB kommt erst bei 40.337. Damit liegt das nächste Flag
spätestens bei 34.861 + 1.527 + 1.006 + 133 = 37.527. Im ungeteilten
Fall bei +36.000 reichen 1.527 + 1.089 + 133 < 3.001, es folgt
+39.001. Im weiteren Leerlauf bleibt die Periode 3.001, selbst wenn
noch ein zweiter COMPB mit 381 statt 82 angesetzt wird. Auch
1.527 + 299 + 937 + 133 bleibt darunter. Das letzte Flag vor der
Lesefrist +41.599 liegt folglich zwischen +39.001 und +40.528.
Selbst dessen ungeteiltes Ende +43.529 liegt vor der frühesten
neuen Z-Frist.

## Wiederholung

Wie bei [wait_rxstop](wait_rxstop.md), mit aktiven Assertions ab
`research/task0032-ports`. Zuerst den gemeinsamen Vorlauf prüfen,
dann die davon abhängige Rechnung.

```sh
python3 -B joint/wait_rxphase.py replay "$FW2992" "$ZIP2992" "$BOOT" "$OBJDUMP" "$APP2995" "$ZIP2995" | tail -1 | sha256sum
python3 -B -m unittest joint.wait_rxphase_test
python3 -B joint/wait_rxphase.py "$SOURCE" "$ZIP2995" "$RUN" | sha256sum
```

SHA-256 der Ergebniszeilen jeweils mit LF

* Vorlauf `d40143c301af0670c80c52d173c826772310a4e8a6df6fa7caea2bf202455727`
* Rechnung `9779eab8b8f7162bfdc41c614c739a7123039b108973c42de0fdbcc6720c85d8`

Die [Tests](wait_rxphase_test.py) prüfen Änderungen am Schnitt,
den Kosten und den Folgegrenzen. Kein allgemeiner Nachweis gegen
Transportfehler und keine Freigabe am Gerät.
