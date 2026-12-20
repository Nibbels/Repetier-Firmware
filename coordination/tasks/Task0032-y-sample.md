# Task0032 · Beobachteter Y-Versatz bei ungefähr halber Druckhöhe

Der Betreiber meldet am 20. Dezember 2026 bei einem realen Druck einen Y-Versatz ab ungefähr halber Höhe. Installierte Firmware, präzise Schicht, Vorzeichen und Größe sind unbekannt. Die Zuordnung zu einem bestimmten Entwicklungsstand oder einer Ursache ist offen.

**Eingabe.** Die unveränderte private Beispieldatei liegt im Ordner RFx000 unter `Force Limiter for Fall Door - Force Limiter for Fall Door.gcode`. 9.619.795 Byte, 339.150 Zeilen mit CRLF, SHA-256 `c01ce83a51090674146ebf474d54bdb9867490f546144a82e45d7a74fdcebeb3`. Simplify3D 4.1.2, RF2000-Profil, 44 Schichten zu 0,18 mm. Die 6.742 G92 betreffen nur E. Nach dem anfänglichen Homing stehen die XY-Ziele absolut im Programm. Das Original enthält Start-, Heiz- und Endbefehle. Der Prüfer liest die Datei ausschließlich als Daten.

## Warum Schicht 20 mit untersuchen

Die geometrische Mitte liegt bei 3,96 mm. Der Slicer hat mit `useDiaphragm,1` und `diaphragmLayerInterval,20` eine massive Zwischenlage vorgesehen. Zwischen Schicht 7 und 38 hat ausschließlich Schicht 20 Bereiche mit der Kennzeichnung `solid layer`. In der gesamten Tabelle reicht Y unverändert von 110,074 bis 160,926 mm.

| Schicht | Z in mm | Erste Dateizeile | XY-Ziele | XY unter 0,05 mm | Y-Schritte im Modell | Y-Richtungswechsel |
|---|---:|---:|---:|---:|---:|---:|
| 19 | 3,42 | 142093 | 6724 | 68 | 400460 | 384 |
| 20 | 3,60 | 149114 | 7445 | 144 | 654497 | 740 |
| 21 | 3,78 | 156899 | 6797 | 69 | 405151 | 390 |
| 22 | 3,96 | 163997 | 6711 | 70 | 400178 | 378 |
| 23 | 4,14 | 171007 | 6727 | 71 | 400470 | 384 |

Die drei Füllbereiche in Schicht 20 reichen von der jeweiligen Markierung bis zum letzten XY-Ziel über die Dateizeilen 151075–151595, 153624–154197 und 156258–156898, jeweils ab eins gezählt. Auf sie entfallen 1.643 XY-Ziele, 334.462 nominelle Y-Schritte und 432 Richtungswechsel einschließlich der Anfahrten. Ein Wechsel wird beim ersten Y-Schritt mit anderem Vorzeichen gezählt. Schicht 40 ist ein weiterer Vergleichsfall mit 906 Wechseln bei 7,20 mm. Bewegungshäufigkeit allein belegt keinen Schrittverlust.

## Reproduktion des Rechenwegs

[Prüfer mit Eingabe- und Headerprüfsummen](https://github.com/Nibbels/Repetier-Firmware/blob/c0e5df7121e17a43a27ee98a592e9a36502369c2/tools/task0032-y-sample.py). Im Verzeichnis mit dem Prüfer kann eine separate Kopie der geprüften Firmwarequellen angegeben werden.

```sh
python3 tools/task0032-y-sample.py "$SAMPLE" "$SOURCE/Repetier"
```

Der lokale Lauf verwendet die identischen Dateien `MotionNumericDomain.h` und `StepExecutor.h` aus #2943 und dem [Testmerge](https://github.com/Nibbels/Repetier-Firmware/commit/bab44f808aac1b41ac08cf2ff8ed40b404997d8f). Nach dem ersten XY-Ziel werden 318.805 Übergänge mit 152,38 Schritten/mm, unveränderten absoluten Zielen und ohne Versatz gerechnet. Der Host liest die Dezimalzahlen als float. Die beiden Firmwarefunktionen runden die absoluten Positionen und verteilen die nominellen Schritte auf max(|ΔX|, |ΔY|) Slots. 54 Übergänge haben keine XY-Schritte. Alle Endpunkte stimmen, bei 18.432.927 Y-Schritten und 21.360 Richtungswechseln. Je ein absichtlich ausgelassener Y-Schritt wird in Zeile 151077, 153626, 156260, 164001 oder 171011 sofort erkannt.

Dieser erste Test lässt den Hostdatenstrom, Kommandoweg, Queue und Profil, E als mögliche Hauptachse, Pulsfreigaben, Zeitabstände über Richtungswechsel, Endschalter, Motor und Mechanik offen. Eine spätere zeitgenaue Prüfung benötigt Vorlauf einschließlich Position, Vorschub und E-Nullsetzungen. Ein isolierter Dateiausschnitt ist kein eigenständiger Druckauftrag.

## Vom dekodierten Befehl bis zum vorbereiteten Queue-Eintrag

Der [lokale Vergleich](https://github.com/Nibbels/Repetier-Firmware/blob/86f30325881b7cbe2e0c8275093e56d29120ad8f/tools/task0032-y-queue.py) vom 20. Dezember 2026 findet **keinen Unterschied der geprüften Sollbewegungen** zwischen [#2943](https://github.com/Nibbels/Repetier-Firmware/commit/32aaa27be99367a2d2836580fc2b2e042d80c9e8) und [PR #300](https://github.com/Nibbels/Repetier-Firmware/commit/bab44f808aac1b41ac08cf2ff8ed40b404997d8f). Der Prüfer erhält das unveränderte private Beispiel und die beiden Quellverzeichnisse in dieser Reihenfolge. Gebunden sind 199 Firmwaredateien und fünf Dateien der Host-Testumgebung. Die RF2000-Quellen aus dem Archiv von #2945 stimmen mit den 199 Git-Blobs von bab44f80 überein. Das ist ein Quelltest und keine Übernahme eines Builds aus dem fehlgeschlagenen Lauf.

Der Test verwendet die Quellauszüge von `pause-sense-offset.py`, den RF2000 mit zwei Werkzeugen, T0, 152,38/152,38/1280/280 Schritten je mm, L20 und Fluss 1. Er startet bei nominell null auf allen Achsen und wertet die absoluten G1- und G92-Daten als Zahlen aus. Die Testumgebung erhält ein gesondertes Anwesenheitsbit für E, weil 964 G1 explizit E0 anfordern. Die Zuweisung des logischen E-Nullpunkts lässt den Rundungsrest unberührt. Der Test prüft den modalen Vorschub, die XYZ-Ziele und die Summe der E-Basisschritte einschließlich Rest. Die größte Abweichung zur getrennten Summe der Gleitkomma-Anforderungen beträgt weniger als 0,000013 E-Schritte.

Die sechs Läufe mit GCC 14.2, Optimierung O2 und Laufzeitprüfung auf undefiniertes Verhalten bestanden. Bei 40, 8 und 5 belegbaren Plätzen stimmen je Füllgrenze die Prüfwerte über Zeile, XYZE-Endpunkte, Hauptachse, Richtung, Flags, Start-, Höchst- und Endrate, Advance-Faktor und Primärbeschleunigung überein. Auf vier Aufwärmeinträge folgen je Lauf 320.283 veröffentlichte Bewegungen aus 320.337 G1. 54 Anfragen werden gültig ohne Bewegung übernommen. 298 Paare teilen sich jeweils einen Platz. Bei 30 XY-Bewegungen ist E die Hauptachse. Alle 6.742 E-Nullsetzungen sind einbezogen.

In den drei Füllbereichen auf Schicht 20 entstehen aus 1.643 XY-Zielen 1.642 Bewegungen. Zeile 153967 ändert das Ziel in Millimetern, bleibt aber auf denselben ganzzahligen Schritten. Die 334.462 nominellen Y-Schritte und 432 Richtungswechsel bleiben erhalten. Bei voller Füllgrenze wurden alle fünf früheren Y-Fehler je Quellstand in der betroffenen Zeile erkannt.

Die Queue wird synchron um jeweils einen Platz geleert und nachgefüllt. Die Schrittverteilung verwendet die echte `StepErrors`-Phase je logischem Segment. Serielle Übertragung, tatsächlicher zeitlicher Queue-Verlauf, dynamische Kompensation, Timer, elektrische Freigaben, Endschalter und Mechanik sind ausgeklammert. Der beobachtete Y-Versatz bleibt ungeklärt.

## Von der Queue bis zu den modellierten X- und Y-Ausgängen

Die [Erweiterung](https://github.com/Nibbels/Repetier-Firmware/blob/440cc953522072e7e63c3560ce3d3e35a30b921c/tools/task0032-y-queue.py) führt im Host die Warteschlange über `performQueueMove` und `performMove<FOR_QUEUE>` bis zum tatsächlichen Segmentwechsel in `finishQueuedSegment`. Auch das zweite Segment eines Paares führt der Firmwarecode selbst aus. Der Modus `--events-base` erwartet die private Datei und den Quellbaum #2943, `--events` dieselbe Datei und den Quellbaum #2946. Beide prüfen die Eingabedatei, die Quellen und die Testumgebung gegen ihre jeweiligen Prüfsummen.

Bei jedem Primärereignis wird die erwartete Position je Achse aus dem Segmentanfang, der Schrittnummer und der ganzzahligen Verteilung berechnet. Geprüft werden beide internen Zähler und die getrennt aus Richtung und steigenden STEP-Flanken gezählte Position. Die sechs lokalen Läufe mit 40, 8 und 5 belegbaren Plätzen auf beiden Ständen melden jeweils identische Zählwerte.

| Beobachtung je Lauf | Anzahl |
|---|---:|
| Primärereignisse | 23.383.575 |
| X-Flanken | 10.648.989 |
| Y-Flanken | 18.450.182 |
| Y-Richtungswechsel | 21.361 |
| Wiederholte Segmente mit und ohne Y zusammen | 298 |
| Davon mit Y | 250 |
| Y-Wenden am Eingang eines Paares oder direkt nach einem Paar | 82 |

**Die drei untersuchten Füllbereiche auf Schicht 20 enthalten keine Wiederholung.** Die vier Paare und zwei angrenzenden Y-Wenden dieser Schicht liegen außerhalb. Je Quellstand wurden sieben ausgelassene Y-Flanken und sieben falsch zurückgelesene Richtungen beim ersten betroffenen Ereignis erkannt. Zu den fünf bisherigen Zeilen kommen 1737 im zweiten Teil eines Paars und 13582 bei einer anschließenden Wende.

Die Pinzugriffe sind simuliert, die Motoren bereit, die Endschalter offen und die Korrekturen null. Nach jedem Ereignis wird der E-Dienst bis zur Ruhe aufgerufen. Der Test verwendet eine geprüfte ganzzahlige Hostwurzel. Er untersucht weder das Zeitverhalten der AVR-Interrupts noch die elektrische Pulsbreite, die Richtungswechselzeit am Treiber oder den mechanischen Schrittverlust. Die ursprünglich verwendete Firmware ist unbekannt. Die Ursache bleibt offen.

## Wie viel Empfang verlangt dieser Druck?

`python3 tools/task0032-y-load.py "$sample" "$checkout2946" tools/task0032-y-queue.py` prüft die 319.466 Befehle G1 und G92 in den Zeilen 8.252 bis 339.139. Die Eingabedatei bleibt lokal. Die Bytezahlen gelten für nummerierte Rahmen mit den angegebenen Feldern und ohne Kommentare. Bei ASCII startet N1 am Beginn des Abschnitts, gefolgt von Dezimal-XOR und LF je Zeile. Das ist ein Modell ohne Mitschnitt des Servers.

Das dichteste der 319.211 Fenster mit je 256 Befehlen bei sofortiger Fahrt mit dem programmierten F liegt für alle drei Darstellungen in den Zeilen **317.509 bis 317.915**. Die 251 Bewegungen und fünf Rücksetzungen legen 27,413 mm in ideal 0,4943 s zurück. Mit den vom tatsächlichen StepExecutor angeforderten Intervallen bei 40 Pufferplätzen sind es bereits 1,5302 s. Die Summe schließt Wartezeiten ohne Bewegung aus.

| Rahmen | Byte im Fenster | Bedarf bei idealem F in B/s | Bedarf bei Sollintervallen in B/s | Größter Bedarf aller 256er-Fenster bei Sollintervallen in B/s |
|---|---:|---:|---:|---:|
| V1 | 4.804 | 9.718 | 3.140 | 3.145 |
| V2 | 5.572 | 11.272 | 3.641 | 3.647 |
| ASCII | 10.284 | 20.804 | 6.721 | 6.735 |

Bei zwei Befehlen im FIFO und höchstens zwei Bewegungen je Queueplatz müssen vor der letzten Bestätigung mindestens 169 der 251 Bewegungen abgearbeitet sein. Auf der festen 40er-Spur brauchen allein deren Sollintervalle 1,1061 s. Bei 127 Byte Kredit müssen bis zum letzten RX-Byte mindestens 163, 164 bzw. 166 Bewegungen abgearbeitet sein. Deren Sollintervalle summieren sich auf 1,0681, 1,0757 bzw. 1,0844 s. Eine andere Befüllung kann die Bewegungsplanung ändern.

Über beliebige Fenster mit mindestens 20.000 B/s rechnerischem Bedarf ergeben sich bei sofortigem F maximal 19 V1-, 23 V2- und 377 ASCII-Befehle, bei der 40er-Spur nur 2, 2 und 9. Der Test begrenzt die Rundung auf unter eine Pikosekunde je Befehl und prüft auch alle längeren Fenster. Als ergänzende Burstproben eignen sich V1 in den Zeilen 304.373–304.391 und V2 in 40.601–40.623. Die H2-Anforderung an den repräsentativen Dauerbetrieb bleibt eigenständig. Das Modell misst weder UART-Durchsatz noch reale ACK-Zeiten.

## Kurze Folgen auf dem verknüpften RF2000-Programm

[Prüfer](../../tools/task0032-sample-xy.py) mit der privaten Originaldatei lokal auf #2952. Beide Folgen starten jeweils bei N1 und verwenden die X-, Y- und E-Werte des Ausschnitts. Die letzte absolute Position, F3600 und der durch Nachrechnen seit der vorherigen G92-Zeile ermittelte E-Rundungsrest definieren den Eingang. Das Modell setzt einen referenzierten RF2000 mit 280 E-Schritten/mm, Advance 20, abgeschalteten Heizungen und einer vorbereiteten Anfahrt von 3 × 144 X-Schritten voraus. Das ist eine kurze Startbedingung für die Prüfung von Datenstrom, Queue und Flanken. Die vorangehenden Schichten und der reale USB-Weg sind darin nicht enthalten.

| Art | Quelldatei, Zeilen | Eingabe | X / Y steigend | Bis letzter RX | Bis letzter ACK | Bis Rückkehr letztes G1 | Durch Kredit verlängerte Abstände |
|---|---|---:|---:|---:|---:|---:|---:|
| V1 | 304.373–304.391 | 19 × 19 B | 88 / 104 | 766.313 | 1.070.464 | 1.100.246 | 11 von 18 |
| V2 | 40.601–40.623 | 23 × 22 B | 142 / 115 | 1.061.737 | 1.254.784 | 1.279.992 | 16 von 22 |

Alle Zeitwerte sind beobachtete CPU-Takte ab Beginn des ersten Rahmens bei 16 MHz, 250 kBaud und 20.000 B/s Angebot. Mit 127 B Kredit bleiben maximal 114 bzw. 110 B reserviert. Der AVR liest und verbraucht alle 361 bzw. 506 B. Die X- und Y-Pulse stimmen in jeder Bewegung mit den Sollschritten überein. Die verkürzte Rechnung bei ungehemmtem Versand wäre 288.800 bzw. 404.800 Takte für die Nutzdaten. Keines der beiden Ergebnisse genügt als Nachweis eines Dauerbetriebs bei 20.000 B/s.

**Endsaldo und Fortsetzung.** Der reguläre Prüfer mit gefordertem Endsaldo null lehnte beide abgeschnittenen Folgen ab. Im zusätzlich geprüften Pausenfall ist die Queue leer. Nach vier nominalen und fünf physischen E-Schritten steht jeweils ein Rückschritt offen. Der Vorlauf ist null. Der Prüfer fordert genau diesen Fall samt abgeschaltetem E-Vergleich und unveränderter Bilanz. Die strenge Nullbedingung bleibt im regulären Prüfer erhalten. Der höchste beobachtete Betrag im laufenden Ausschnitt war zwei Schritte.

Nach einer künstlichen Sendepause startet bei 370 ms genau der nächste Befehl aus der Datei. Beide Fortsetzungen durchlaufen vier reguläre Aufwärmeinträge der zuvor leeren Queue. In V1 verlangt Zeile 304.392 keinen ganzzahligen E-Schritt. Der alte Saldo bleibt bestehen. In V2 beseitigt der neue Basisschritt aus Zeile 40.624 bei Takt 6.416.150 den offenen Rückschritt. Die nächste Advance-Erhöhung folgt bei 6.532.407, der neue Puls bei 6.532.733 und die Absenkung des Vorlaufs bei 6.775.489. Fünf nominalen stehen jetzt sechs physische Schritte und ein offener Rückschritt gegenüber. Der Saldo wächst nicht. Die Sequenzen enthalten weder Druckende noch Motor-Aus noch einen expliziten Ausgleich. Diese zwei dichten Datenfolgen liegen außerhalb der vermuteten Schichthöhe des Y-Versatzes.

Für die Wiederholung im Diagnose-Checkout die Eingaben analog zum [XEF-Ablauf](../../.github/workflows/task0032-xef-real.yml) entpacken und dieselben Python-Suchpfade verwenden. Das Original bleibt lokal. Nacheinander die Varianten `v1+0`, `v1+1`, `v2+0` und `v2+1` ausführen.

```sh
python3 -B tools/task0032-sample-xy.py evidence firmware.zip "$sample" "$variant"
```
