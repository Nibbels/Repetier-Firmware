# X44 · Vom vorgemerkten ACK bis zum nächsten Hostpaket

**Im V2-Referenzlauf kann der Host Paket N20 bis N273 erst freigeben,
wenn der Vordergrund das Paket fünf Nummern zuvor vollständig aus
dem Empfangsring entnommen hat.** Die ersten fünf Pakete N15 bis N19
sind frei. Daraus folgen höchstens fünf Pakete und **110 Byte**
unverbrauchter V2-Eingabe. Die [Platzrechnung](wait_activeloss.md)
gilt damit schon für jedes erreichte Präfix, auch wenn der Sender
oder die Firmware später stehen bleibt.

Der Satz gilt für Arduino #2995 und den [Referenzhost Stream](../solo_endpoint_binary.py)
mit aktiven Assertions. Er setzt den [gesunden Anfang nach N14](wait_activeparse.md)
und das [geprüfte V2-Profil](wait_activedirect.md) bis zur ersten
Störung voraus. Der ASCII-Vorlauf ist intakt, ohne alte nummerierte
Antwort aus einem früheren Auftrag. Es gibt keine fremde Einspeisung,
keinen Neustart und keinen zweiten Vordergrund. Für Meldungen gelten
korrekte Zeiger auf ganze Textfragmente und gültige Zahlenformate,
insbesondere ein gültiger Nachkommarest. Auf den realen Repetier-Server
wird keine Aussage übertragen.

## Wann die Nummer feststeht

Der [Parser](wait_activeparse.md) merkt nach dem letzten Byte genau
ein ACK vor. Nur die vier Schreiber ab `0x36e52` belegen dessen
Nummer. Bis zur Freigabe bei `0xd436` bleibt ein weiterer Eintritt
in den Parser gesperrt. Ab `0xd3ee` erzeugt der Dienst die drei
Zeichen `ok `, die Dezimalzahl und CR LF. Eine erfolglose Platzprobe
bei `0x29ff4` hinterlässt die Vormerkung und veröffentlicht kein
Byte. Ein Erfolg veröffentlicht bei `0x2a02a` das gesamte ACK
von sieben oder acht Bytes mit genau einem Schreibindexwechsel.
Ein schon vor der Löschung der Vormerkung ausgesendetes Byte kann
keinen zweiten Dienst im alleinigen Vordergrund auslösen.

Im Ring mit 64 Positionen bleibt stets ein Platz frei. Für jeden
Schreibindex, jede Belegung und jede passende Länge von 1 bis 63
prüft der [Bildlauf](wait_activecredit.py) die Adressen und die
Reihenfolge. Während der Kopie kann TX beliebig viele alte Bytes
entnehmen. Die reservierten Plätze sind davon getrennt. Nach der
Veröffentlichung folgen die neuen Bytes unmittelbar auf den alten
Rest. Das gilt auch beim Einzelzeichen mit Veröffentlichung bei
`0x2a09e`. Die einzige direkte UDR0-Ausgabe bei `0x29f3c` übernimmt
den ältesten Platz, dann folgt der Leseindex bei `0x29f44`.
Spätere Veröffentlichungen können das ACK weder überholen noch auftrennen.

## Können andere Ausgaben Kredit erzeugen?

Der Referenzhost sieht den bisherigen Ausgabestrom einschließlich
des neuen Bytes. Bei LF entfernt er CR an beiden Enden der letzten
Zeile. Ein Anfang mit kleinem `ok` und Leerzeichen verlangt dann die
exakte nächste Nummer ab 15. Eine falsche Nummer beendet die Prüfung.
Ein einfaches `ok` mit CR LF, eine Leerzeile oder eine Statusmeldung
gibt kein Paket frei.

* Der Prüfer grenzt außerhalb der geprüften Parserübergänge neun
  Aufrufstellen des gemeinsamen Blockschreibers und 17 Stellen des
  Einzelzeichenschreibers ab. Die beiden übrigen Blockaufrufe gehören
  zur Wiederholung und zur Notfallantwort. Der RAM-Text des Befehls
  bei `0x34cce` erfordert ein gesetztes Textbit. Es ist in allen 259
  Paketen null.
  Der andere RAM-Aufruf liefert die Dezimaldarstellung. Die Erweiterungsbuchstaben sind groß. Status- und Protokollzeilen bestehen aus festen
  Texten, Zahlen und Trennzeichen.
* In 200 gebundenen Sketch-Dateien zählt der Prüfer 1.875
  Zeichenkettenliterale. Auch in den durch Nullbytes getrennten
  Tabellen beginnt kein Textfragment mit kleinem `k`. Die Sonderfälle
  mit `ok` am Ende oder `ok ` im Text gehören zu `Com::tOk` und
  `GCodeInput.cpp`. Die einfache Antwort bei M110 trägt zwingend
  CR LF. Die anderen Sondertexte setzen die Notfallbehandlung voraus.
  Das einzige wörtliche `ok ` im Flash bei `0x1811` gehört zur
  thermischen Notfallzeile.
* Ein Automat lässt alle übrigen Texte in beliebiger Reihenfolge,
  das vollständige einfache `ok` mit CR LF sowie jedes Einzelbyte
  außer kleinem `k` zu. Als möglicher Anfang des gesuchten Musters
  bleibt am Fragmentende höchstens ein einzelnes `o` übrig. Damit
  kann auch eine Verkettung keine nummerierte Antwort vortäuschen.
  Ein unvollständiger Zeilenanfang vor einem echten ACK
  kann es verdecken. Eine zusätzliche Freigabe entsteht dadurch nicht.

Der Host verbucht die Bestätigung beim **UDR-Schreiben des LF** mit
dem berechneten Ende seines Schiebevorgangs. Das nächste Paket
beginnt frühestens 640 Takte nach diesem Ende und frühestens nach dem
vorigen Paket. Das erste Byte endet nochmals 640 Takte später. Auf
die 259 ACKs entfallen 254 Folgefreigaben, die letzte bei ACK268
für N273. Die Zuordnung benötigt weder eine Annahme über die
ACK-Latenz noch eine gesonderte Obergrenze für Statuszeilen.

## Nachprüfung

Mit denselben [Eingaben](wait_activereplay.md#nachprüfung) ab
`research/task0032-ports`. Bei getrenntem Sketch-Verzeichnis folgt
dessen Elternpfad als drittes Argument.

```sh
python3 -B -m unittest joint.wait_activecredit_test
python3 -B joint/wait_activecredit.py "$SOURCE" "$W/2995.zip" | tail -1 | sha256sum
```

SHA-256 der letzten Ausgabezeile einschließlich Kennung und LF
`2b3d6c1597590fd4bad5db94b4dd92d510f2d62fbfca5ae9dc2296caf0ad4e0b`.

Der Bildlauf prüft 129.024 passende Reservierungen mit insgesamt
2.795.520 möglichen alten Entnahmeständen. Pro Nummer erzwingt er
zuerst einen Platz zu wenig, dann genau genug Platz, anschließend
einen weiteren Dienst ohne erneute Veröffentlichung. 16.576 simulierte
TX-Dienste liefern die Bytes an die originale Hostroutine. Neun
geänderte Operanden werden abgewiesen. Die [Gegenproben](wait_activecredit_test.py)
zeigen unter anderem, dass ein eingespeistes passendes `ok 15` mit LF
sogar vor Abschluss von N15 Kredit erzeugen würde. Keine Zeitgarantie
und keine Hardwarefreigabe.
