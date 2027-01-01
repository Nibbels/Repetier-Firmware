# X44 · Ausstehender Lower nach M400

Ein am [Ausgang von M400](reloc_drain_bound.md) noch ausstehender
Lower wird im regulären ersten Vordergrundbesuch vor dem nächsten
G-Code übernommen. Bei gültiger Offsetumrechnung geht der Sense-Anteil
dabei auf null. **Die Veröffentlichung des daraus neu berechneten
Motorziels hat eine eigene Zeitgrenze.** Sie folgt aus diesem Besuch
allein noch nicht.

## Voraussetzungen

RF2000-X44 Solo, 64cd6eef, beide Programme. Es gelten die
[regulären Betriebsbedingungen](reloc_drain_progress.md) mit
ausbleibendem Schutzablauf und Rückkehr der aufgerufenen Dienste.
Der normale Hostbefehl M400 ist ausgeführt, die Queue ist abgearbeitet.
Kein Terminalzustand, Scan, manueller Eingriff, Startline,
Abschlussbetrieb, Offset-Editor oder neue Basisbewegung. Der
abgeglichene Offset einschließlich der Einstellung für Z lässt sich
mit null Mikrometern Sense-Anteil darstellen. Ein negativer
Umrechnungsbescheid geht in ZOffset::publish vor den Stores ab.
Ohne gültige Umrechnung folgt aus dem Löschen des Pending-Bits
allein keine Änderung des Offsets.

## Von der Rückkehr zur Übernahme

Der [Befehlsvergleich](reloc_drain_lower.py) prüft die beiden
Rückwege ab 0x20910 und 0x1fcc2 bis RET. Auf den Aufruf von
executeGCode bei 0x64e8 folgen popCurrentCommand und ohne Hostscan
der Aufruf 0x6506 mit Processing. Ein bereits im FIFO stehender
Folgebefehl ändert diese Reihenfolge nicht. In der regulären
Aufrufmenge und den Interrupts kommt kein weiterer Aufruf von
executeGCode vor.

Für sieben Abfragen von serviceTransportFailure wird jeweils der
Rückgabewert falsch eingesetzt. Bei allen übrigen Entscheidungen
bleiben im lokalen Vordergrundgraphen beide Nachfolger erhalten.
Alle Wege der 110 Befehlsadressen erreichen 0x11416 vor einer
Rückkehr. Dies ist der Aufruf von serviceStrainGauge. Die
Kompensationsabfrage bei 0x11336 und der optionale Neuberechnungsaufruf
0x11390 liegen davor. Nach der Rückkehr aus serviceStrainGauge
erreichen die verbleibenden regulären Wege dieses Besuchs weder
die Neuberechnung noch einen zweiten DMS-Dienst.

* Unter der Sperre ab 0x105b8 führt ein nicht im Editieren
  befindlicher Zustand über 0x105c6 zum Lesen des Lower bei
  0x10906. Der Store 0x1090a löscht das Bit im selben Sperrbereich.
* Bei gesetztem Bit widerruft 0x10914 die Beobachtung.
  revokeObservationLocked kann den Zustand von 3 nach 2 ändern,
  erzeugt dabei keinen Editorzustand 0. Der Weg erreicht den
  gesperrten Wechsel in den Editierzustand und nach Freigabe den
  Aufruf bei 0x10660 mit Sense gleich null. Beide Wege der
  Fensterbereinigung sind eingeschlossen.
* Bei erfolgreicher Umrechnung schreiben 0x1d690 und 0x1d694 den
  Sense-Anteil. Danach übernimmt der Controller die effektive
  Schrittzahl bei 0x1067c bis 0x10688. Der [Hosttest](reloc_drain_variation.md)
  prüft den Wert am echten Owner bei leerer Queue.

## Zeitliche Bedeutung

Der Rückweg und popCurrentCommand erneuern Timer5 nicht. Im
regulären Processing-Besuch bleibt es bei höchstens einer
[wirksamen Erneuerung](reloc_drain_progress.md). Ab 0x20910
genügen daher unter der gleichen Bedingung eines durchgehend
ausbleibenden Timer5-Vergleichs **zusätzlich höchstens 6400512
Takte** bis zur Übernahme. Dies ist keine gemessene Wartezeit.

Das zu diesem Zeitpunkt gültige Z-Ziel kann noch den vorigen
Sense-Anteil enthalten. Offen bleibt der Abstand bis zur
nächsten wirksamen Neuberechnung und physischen Zustellung,
insbesondere wenn schon der nächste Befehl eine Fahrt anlegt.
Dieser Befund ändert die Bedeutung von M400 nicht und beweist
keine reale Fehlfahrt.

## Wiederholung

Wie [beim Timer5-Test](reloc_drain_progress.md) unter CPython mit
NetworkX. Beide Programme ergeben 7, 110, 89 und 50 lokale
Befehlsadressen für Außenweg, Processing, Weg bis zum Lesen und
Weg ab dem Lesen. Fünf Änderungen pro Bild werden zurückgewiesen.

```sh
python3 -B parallel/a/reloc_drain_lower.py "$FW" "$OBJDUMP" 3006.zip 1442.zip 3007.zip 1443.zip
```

SHA-256 der Ausgabe mit LF
`1a4846f8ce4b618d51da216c817d2a9ce031520768d9c35d715b34afb6736a71`.
