# X44 · Die beiden direkten Sperren im V2-Auftrag

**Für den Referenzauftrag entfällt die direkte Einstellungssperre.
Für den Transportstopp reicht selbst mit geteiltem Auftrag ein nächster
Timer1 ab Takt 1.247.** Die erste UDR0-Lesung erfolgt dann spätestens
bei 1.279, einen Takt vor der konservativen Grenze. Die Frist ist eine
Voraussetzung. Der Aufrufernachweis liefert keine Timerphase.

| Stelle des von Timer1 unterbrochenen Vordergrunds bei TX an `0xe802` | Ergebnis bis zur ersten abgebauten Empfangslücke |
|---|---|
| `0x1168a` | Kein Weg von den [tatsächlichen Aufrufern](wait_activedirect.md) zur [Einstellungssperre](wait_activesettings.md) im Profil |
| `0x27812` | Nur `0x711a` kann voll abschalten. Kurzer Ausgang bis zur zweiten RX-Rückkehr höchstens 1.094 Takte. Für die volle Abschaltung gilt die Tabelle unten. |

## Welche Fahrt abgedeckt ist

[Referenzprofil](wait_activedirect.md#geprüftes-v2-profil) ab dem ersten äußeren
Schleifenkopf mit leerer Queue, Sollwert und Leistung des Betts null,
keiner laufenden Selbstkalibrierung, keiner ausgeführten Bedienaktion
bei `0x15700` und keinem aktiven Scan ab `0x321fa`. ASCII-Vorlauf und
259 V2-Pakete. Am Dispatcher sind nur die M-Codes 104, 105, 110, 114
und 400 zulässig. Die G-Zweige bleiben erhalten. Die Bettleistung bleibt
null, das Hotend darf heizen. Bytefolge und tatsächlich ausgeführte
Befehle sind getrennt zu belegen.

Es gelten die [Betriebsbedingungen](wait_activecut.md#geltungsbereich)
für den langen inneren X-Schritt mit D ab 3.000, intakten Objekten,
Registern und Stapel, warmen Diensten und normalen Uhren. Erstes Byteende
während TX ohne älteren Rückstand, mindestens 640 Takte zwischen Byteenden,
10.196 gemeinsame Phasen, COMPB und Überlauf frühestens ab 1.532,
E-Intervall 36 und höchstens ein COMPA bis 231 Takte ohne Neufreigabe.
Kein weiterer Störfall. Bei voller Abschaltung ist COMPA bei der ersten
Öffnung gesperrt. Der [Ausschluss eines ersten TX](wait_activefirst.md)
benötigt zusätzlich die dortige Frist für das Senderegister.

## Rechnung ab TX-Auswahl

Die [Heizuhr und der geschützte Widerruf](wait_activelease.md) begrenzen
die direkte Sperre einschließlich des ersten Befehls nach SREG auf 675.
Ohne diesen Nachweis sind es 677. Nur bei 675 gilt
84 + 487 + 675 + 33 = 1.279 für den größten hier betrachteten Rest.
T ist die früheste erlaubte Auswahl des nächsten Timer1. Hinreichende
Werte für T liefern die beiden Spalten mit TCNT1 bei TX (C) und
vorzeichenbehafteter Z-Zeitbasis (B) unter den
[CTC- und Flagbedingungen](wait_activereturn.md#uhr-und-z-korrektur).
Sie setzen rechtzeitig wirksames TOP, zwei freie Abschlussflags und
keinen verdeckten Treffer voraus.

| D | Alter Rest bis | C bis | B + C bis | T ab | RX-Auswahlen bis | Letzte Rückkehr bis |
|---|---:|---:|---:|---:|---|---:|
| Alle | 487 | 1.749 | 4.751 | 1.247 | 1.246, 1.479, 2.309, 2.392 | 2.474 |
| Unter 65.280 | 483 | 1.753 | 4.755 | 1.243 | 1.242, 1.475, 2.305, 2.388 | 2.470 |

Die Auswahlen sind einzelne Obergrenzen. Der [Terminaldienst](wait_terminal.md)
darf einmal mit 149 Takten eingreifen. Ein Takt weniger für T genügt in
keiner der 10.196 Phasen bei diesen übrigen Obergrenzen. Daraus folgt
kein erreichbarer Byteverlust. Ist seit dem vorherigen TX ein
[COMPB belegt](wait_activegrid.md), reichen bei T ab 1.247 drei
Rückgaben bis 1.648. Bei T ab 1.179 braucht diese Alternative zusätzlich
ein drittes Byteende ab 1.430.

Bei der gemeinsamen Frist 1.465 für Timer1 und COMPA aus der
[breiten Tabelle](wait_activeall.md) endet die dritte RX-Rückkehr
bei direktem Transportstopp spätestens bei 1.494. Für den
[vorangestellten IN](wait_activecut.md) behält der Prüfer den Preis
677 und die eigene COMPA-Frist ab 587 bei. Damit sind alle drei dort
ausgenommenen Kombinationen innerhalb des Profils erfasst.
Der [Bildvergleich](wait_activeimages.md) überträgt die lokalen Aussagen
von Arduino #2995 auf Native #1431, Arduino #3000 und Native #1436.
Andere Aufträge, eine andere Vorgeschichte, frühere Timer und die
Fortsetzung nach der Lücke brauchen eigene Nachweise. Die allgemeinen
Paarlisten und die Hardwareentscheidung bleiben unverändert.

## Nachprüfung

Ab `research/task0032-ports` mit aktiven Assertions und denselben
Eingaben wie beim Aufrufernachweis. Der [Prüfer](wait_activepair.py)
bindet die letzte Ausgabezeile beider Einzelnachweise samt LF. Die
[Gegenrechnung](wait_activepair_test.py) läuft über die Phasen einzeln.

```sh
python3 -B joint/wait_activedirect.py "$SOURCE" "$W/2995.zip" > "$W/direct.log"
python3 -B joint/wait_activelease.py "$SOURCE" "$W/2995.zip" > "$W/lease.log"
python3 -B -m unittest joint.wait_activepair_test
python3 -B joint/wait_activepair.py "$W/direct.log" "$W/lease.log" | sha256sum
```

SHA-256 der sortierten JSON-Zeile mit LF
`900dec6764f1454d1acb0411d13cce890e8094a1da459f7d6006fead46324800`.
