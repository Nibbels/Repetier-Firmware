# Ursprüngliches Paket von A im begrenzten Zweig prüfen

**Der lokale Versuch auf #3000 besteht. Der vollständige Pilotlauf bleibt
offen.** Der [Adapter](flag_replay.py) setzt die [Paarrechnung](flag_pair.md)
für genau den in [As Bericht](https://github.com/Nibbels/Repetier-Firmware/blob/bdf566d7ee78750bfc57154b1acae820c28072fb/research/task0032-ports/parallel/a/periodic_crossing.md)
genannten Gleichstand um. Zeitangaben sind CPU-Takte ab Anwendungsstart.
Die Einträge in `clears` sowie `previous` zählen ab Timer0-Start 36.308.

## Begrenzung

* Der Kontextmanager ersetzt nur während des Aufrufs die lokale Klasse
  `Print` im Modul von A durch eine Unterklasse. Die erfolgreiche
  Endprüfung kommt aus `early`. Die Instanz wählt für den Sender das
  unveränderte Profil `rejected`. Im gesonderten Sendertest mit
  synthetischem Schleifenzeitpunkt 114.627.764 waren alle Byteankünfte
  ab 114.637.764 im Abstand 640. Nach Ende des Kontexts lag `early`
  wieder bei 114.638.404.
* Bei 117.625.600 muss das erste OUT am geprüften Ort stehen, auf
  dem Piloten bei 0x182a6 mit Folge-PC 0x182a8. Geprüft werden das
  vollständige Paket einschließlich der vom RX-Dienst gelesenen Bytes,
  X/Y/Z = 17/0/320, I, r1, r19, Maske, RAM-Feld und der natürliche
  Treffer 20 → 21 im strikten Timer0-Modell. Ein anderer Gleichstand
  erhält keine Ausnahme.
* Nur für diesen einen Aufruf von `Print.write` bekommt die
  Timerinstanz die Reihenfolge Ereignis vor Löschen. Die Kopie
  rechnet mit Löschen vor Ereignis. Der Adapter kontrolliert bis zur
  Freigabe die Lesezugriffe, die Vektorwahl, den Zielwert und beide
  Löschungen. Das zweite Löschen läuft auf beiden Timern streng.
  Die Zustände müssen vor der Freigabe übereinstimmen. `eventFirst`
  und `clearFirst` bewahren getrennte Löschlisten und Anzahlen
  zusammengefallener A-Ereignisse. Eine weitere Kollision bricht ab.
* Der Nachprüfer liest die unveränderten Messdaten samt zusätzlichem
  Eintrag `paired`. Für [As Auswertung](https://github.com/Nibbels/Repetier-Firmware/blob/bdf566d7ee78750bfc57154b1acae820c28072fb/research/task0032-ports/parallel/a/refresh_check.py)
  nimmt er vorübergehend 10.000 statt 10.640 Sendetakte nach G28 an.
  Er kontrolliert die absolute Ankunft und beide Historien zusätzlich.
  Die Bewegungsprüfungen und Gegenproben von A bleiben aktiv.

## Lokale Prüfung

Ab `research/task0032-ports` mit aktiven Assertions. SOURCE und ZIP3000
wie in [flag_pair.md](flag_pair.md).

```sh
python3 -B -m unittest parallel.d.flag_replay_test
python3 -B -m parallel.d.flag_replay_test "$SOURCE" "$ZIP3000"
```

Die beiden Kontexttests bestehen. Der [verknüpfte Versuch](flag_replay_test.py)
verwendet Originalbefehle ab 0x2ee0e, `Print.read/write` und den echten
Modelltimer. Die Zeit, der RX-Verlauf, die Position und die Wartezeit
sind hier vorbereitete Eingaben. Die Boot- und Interruptauswahl wird
in diesem Teilversuch nicht ausgeführt. Bei w = 0, 1, 254, 255 und
2³² − 1 konvergieren alle zehn Proben mit und ohne altes Flag.
Alle zehn nachfolgenden Gleichstände brechen ab. Falsche X-Position,
fehlendes Empfangsbyte, offene Maske, gesetztes I, anderes OCR,
verschobenes Paket und abweichender Timerstart werden abgewiesen.
Vor und nach dem Kontext verwirft der ursprüngliche Prüfer die Kollision.

## Wiederholung durch A

Im Arbeitsbaum von A bei
[`bdf566d7ee78750bfc57154b1acae820c28072fb`](https://github.com/Nibbels/Repetier-Firmware/tree/bdf566d7ee78750bfc57154b1acae820c28072fb/research/task0032-ports/parallel/a)
mit den D-Modulen `flag_replay`, `flag_pair`, `current` und `first_e`
im benachbarten Verzeichnis `parallel/d`. Die Eingaben entsprechen
[As Aufruf](https://github.com/Nibbels/Repetier-Firmware/blob/bdf566d7ee78750bfc57154b1acae820c28072fb/research/task0032-ports/parallel/a/periodic_crossing.py).
PILOT enthält das entpackte X44-Programm mit ELF-SHA-256
`9c95d83b6f60111159ab09180e8d5e2f6fdc7f74720c48c096e717f2be4af375`.
NEW_JSON ist ein neuer Pfad außerhalb von Git.

```sh
pypy3 -B -m parallel.d.flag_replay "$FW2992" "$ZIP2992" "$NATIVE1436" \
  "$OBJDUMP" "$ARDUINO3000" "$PILOT" "$NEW_JSON"
python3 -B -m parallel.d.flag_replay --check "$NEW_JSON"
```

Das lokale Pilotbild stand D nicht zur Verfügung. Erst ein erfolgreicher
Durchlauf samt Nachprüfung kann die unverschobene Druckspur belegen.
