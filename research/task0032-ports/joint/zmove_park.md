# X44 · Welche Bewegungsfehler vor der ersten E-Auswahl möglich sind

[Die Prüfung](zmove_park.py) klärt für Arduino #2995 die beiden Paare
`0xe7f4 × 0x246d0` und `0xe7f6 × 0x246ce`. Im breiten Modell entfallen
bei TX bis 84 ebenso wie bei TX bis 74 jeweils **20.392 Paar-Phasen**.
Die Rechnung gilt mit und ohne die zusätzliche Z-Schwelle 15.
Bei fortgesetzter Fahrt waren beide Paare bereits abgedeckt.

Der [bisherige Nachweis](../solo_auto_faultclock.md) verwendet die
Pausenphase. Die beiden Timer1-Stellen sind davon ausgenommen. Hier
prüfen wir, wann die zwei Fehleraufrufe der Pause überhaupt stattfinden
können. Maßgeblich sind die **zuletzt gespeicherten Millimeter und die
jeweils aktuelle Kalibrierung**. Sie können aus verschiedenen
Einstellvorgängen stammen.

## Eingänge und Umrechnungen

Wie bei den [Timerperioden](zpath_retry.md) gilt die Quellprüfung für
die erfasste Fassung mit gültigen Objekten, Rechenoperationen und
Speicherbesitz. Die Zuordnung der folgenden Schreibwege wurde in
19 über eine gemeinsame Prüfsumme gebundenen Dateien nachvollzogen.
Die Prüfung der Wertebereiche nutzt die Monotonie der positiven
binary32-Operationen an den Grenzen.

* Beim Start haben X und Y die Auflösung 152,38, Z hat 1.280 und E
  zunächst eins. Das einzige Werkzeug enthält 280 Schritte/mm.
  `applyCurrentSettings` übernimmt dessen Auflösung erst nach der
  Initialisierung von `Extruder::current`.
* `LiveSettings::applyBlock` verlangt `validBlock`. Das gilt auch
  nach dem Neuladen von Einstellungen. Bei M206, der
  Mikroschrittumschaltung und der Werkzeugbearbeitung am Bedienfeld
  läuft die Veröffentlichung über `patchAndPublishOwned`. Die
  konsumierten Daten selbst kommen aus `readCheckedOwned`, das erneut
  den gesamten Block prüft. Eine reine Prüfung des ursprünglichen
  Änderungsvorschlags würde dazu nicht genügen.
* Für XY verlangt `cartesianGeometry` ein Produkt mit 0,1 von mindestens
  0,5 und unter 65.535,5. Das schließt Skalen unter eins oder ab 2²⁰ aus.
  Für Z gilt direkt 1 ≤ Skala < 2¹⁶. Bei E erzwingt der Handvorschub
  mit 0,25 in `toolCalibration` eine Skala ab eins und unter 2¹⁸.
  Diese Grenzen umfassen auch die Startwerte.
* Die Softwaregrenzen der drei Raumachsen starten bei null. Die
  Berechnung ab `0x271c2` verwendet bei X44 nur Auflösung mal
  Achslänge. Die Längen sind beim Start null, dann 230, 245 und 200
  mm und bei späteren Veröffentlichungen positiv. Die Umwandlung
  des Produkts in eine darstellbare vorzeichenbehaftete Schrittzahl
  ergibt daher eine nichtnegative Grenze. Hier gilt ausdrücklich die
  bisherige Voraussetzung gültiger Arithmetik auch bei Änderungen
  der Mikroschritte. Eine außerhalb von int32 liegende Umwandlung
  ist nicht Gegenstand dieses Nachweises.

## Parken nach einem Kalibrierwechsel

Die vier Parkwerte sind zu Beginn null und bei beiden Rücksetzungen
0, 200, 30 und 1 mm. `configureParking` prüft alle ausgewählten Achsen,
bevor es die Werte derselben Maske in die vier Felder kopiert. Ein
Fehlschlag dort bricht die Eingabe ab. Die Parkwerte bleiben erhalten.

* Für E begrenzt die Eingabe auf 0 bis 5 mm. Bei jeder späteren
  Auflösung ergibt das höchstens **1.310.720 Schritte**. Selbst
  negatives Null erfüllt den Sonderfall von `timerTicks`.
* Für XYZ begrenzt die Eingabe den Betrag auf die Softwaregrenze
  geteilt durch die aktuelle Auflösung. Schon die Umwandlung von
  INT32_MAX nach binary32 kann 2³¹ liefern. Mit dem kleinsten
  zugelassenen Nenner eins bleiben höchstens 2³¹ mm. Eine spätere
  Multiplikation bleibt mit 2⁵¹ endlich. Bei XYZ lässt
  `clampTruncated` auch solche Produkte zu und wählt vor einer
  unzulässigen Ganzzahlumwandlung direkt die jeweilige Grenze.

Der vollständige Block `0x27952…0x27a8b` hat fünf Wege zur Rückgabe
null. Ausgeschlossen sind eine ungültige Skala, nicht endliche
Millimeter, ein unzulässiges E-Produkt, eine negative Softwaregrenze
oder ein nicht endliches XYZ-Produkt. Die Prüfungen bei `0x1c862` und
`0x1c9fe` führen daher an den beiden Fehleraufrufen vorbei.

## Zeitrechnung und Gegenproben

Als dritter Aufrufer bleibt `0xa9c8` mit E-Intervall null. Die
[Uhrprüfung](../solo_auto_faultclock.py) belegt dafür ein gelöschtes
OCIE0A auch bei anstehendem Vergleichsflag. Ausschließlich im langen
Fehlerweg entfällt die einzige COMPA-Auswahl. Nach der ersten
Öffnung bei Takt 1 bzw. 506 liegt die nächste in beiden Fällen bei
1.095. Mit TX und Lesen sind es bis dahin höchstens
`84 + 1.095 + 33 = 1.212` Takte. Ein zusätzliches COMPA mit 231
Takten würde die Grenze von 1.280 überschreiten. Die kurzen Wege
behalten alle bisherigen Auswahlmöglichkeiten. Die [Tests](zmove_park_test.py)
vergleichen die Präfixsuche mit allen 210 Reihenfolgen.

Die Archivprüfung erfasst 94 direkte Schreibstellen, die acht
Interruptvektoren, die drei Aufrufe der Schrittberechnung und 14
veränderte Operanden zusätzlich zur Uhrprüfung. Sie baut auf der
[Speicherzuordnung](../solo_auto_inventory.py) auf. Der Schalter
`--inventory` wiederholt auch die indirekten Adressprüfungen. Dabei
treffen die Kopien ab `0x350c0` die Achslängen, ab `0x1c6ee` kann das
Bedienfeld die Werkzeugauflösung ändern. Die Parkkopie ab `0xbaa4`
prüft [der direkte Bewegungsteil](../solo_qual_xzdirect.py) bei
jedem Lauf. Ab `research/task0032-ports` ausführen.

```sh
python3 -B joint/zmove_park.py "$W/source" "$W/2995.zip" --inventory
python3 -B -m unittest joint.zmove_test joint.zmove_park_test
```

`0xec26 × 0x246d0` bleibt offen. Dort reicht bereits die alte
Timer1-Rückkehr mit der langen Abschaltung ohne COMPA bis zur
Schranke von 1.331 Takten. Die neue Rechnung macht keine Aussage
über einen stets darstellbaren E-Takt oder spätere Empfangsfolgen.
`releaseProof=False`.
