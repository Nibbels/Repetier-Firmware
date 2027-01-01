# X44 Solo · 20 mm Druckweg an der letzten Ausblendgrenze

[Die Funktionsprobe](verify-crossing.py) vergleicht dieselbe Bewegung mit früh und spät eingeplanter Folgeschicht. Sie führt bereits dekodierte G1-Befehle auf dem verknüpften AVR-Bild aus. [Die Kurzprobe](crossing-controls.py) beschränkt sich auf die Schichtplanung und die Gegenversuche mit zwei Geometrien. Die vollständige Probe enthält auch diese Kontrollen.

## Aufruf

Benötigt werden Python 3.11 oder neuer mit aktiven Assertions, `readelf` und die AVR-Werkzeuge aus dem Werkzeugstand von Native #1436. Die Skripte prüfen die SHA-256-Werte von `avr-objdump`, `avr-nm` und `avr-objcopy`. Die folgenden Variablen stehen für getrennte Eingaben.

| Variable | Inhalt |
| --- | --- |
| `FW` | Wurzel des passenden Firmware-Checkouts mit der 24-Byte-Definition von `PrintLayers` in `tools/task0032/planner_foreground.py` |
| `PORTS` | Ordner `research/task0032-ports` im Forschungscheckout A mit `parallel/a/contour_sites.py` und dem zugehörigen Interpreter im selben Checkout |
| `B_DIR` | Ordner `research/task0032-ports/parallel/b` aus dem Forschungscheckout B auf `61e54656`. Die Dateien `planned.py`, `contour.py`, `balance.py` und `images.py` sind einzeln gebunden. |
| `OBJDUMP` | Pfad zu `avr-objdump` mit `avr-nm` und `avr-objcopy` im selben Verzeichnis |
| `ARDUINO` | Vollständiges Arduino-CI-ZIP des neuen Kandidaten einschließlich `build/sketch` |
| `COMMIT`, `ZIP_SHA256` | Vollständige 40-stellige Commit-ID und unabhängig festgestellte SHA-256 des Archivs |
| `PILOT` | Nur für die historische Diagnose der entpackte Board-Ordner `RF2000-X44` des unten bezeichneten Pilotbilds |

Die Programme erwarten jeweils die ersten vier Eingaben in Tabellenfolge und dann das Archiv mit den Argumenten `--build` und `--sha256`. Beim lokalen Versuch tritt das entpackte Verzeichnis an die Stelle des Archivs. Der Pilot verwendet feste Prüfsummen für ELF, HEX, Symbole und Disassembly im Skript und keine CI-Metadaten aus diesem Verzeichnis.

Der Prüfer gleicht fünf relevante Sketchdateien mit dem Firmware-Checkout ab, erzeugt aus der ELF erneut HEX, Symbole und Maschinenlisting und prüft 26 Typen anhand der DWARF-Informationen. Für das Native-Bild stehen dessen Archiv und SHA-256 anstelle der Arduino-Eingaben. Zusätzlich erhalten beide Prüfer mit `--canonical` das Arduino-Archiv samt SHA-256. Die Quelltexte stammen dann aus diesem Archiv. Der Prüfer fordert die Bindung im Bauvergleich, vollständig erklärte Unterschiede, übereinstimmende Symbole und führt das eigenständig geprüfte Native-ELF aus. Der Prüfer bestimmt die Maschinenstellen aus den Symbolen und den LDS- und STS-Zielen des jeweiligen Bilds. Mehrdeutige oder geänderte Befehlsfolgen erfordern erneute Prüfung. Die letzte Ausgabezeile ist JSON mit den beobachteten Adressen, Prüfsummen und Ergebnissen. Nur ein vollständiger Lauf enthält `functional.early` und `functional.late`. Alle Ausgaben tragen `releaseProof=false` im Ergebnis.

## Geänderte Helfer im Firmware-Checkout

B bindet in `planned.py` noch das frühere Layout mit 16 Byte. Diese Probe prüft die Helfer mit dem 24-Byte-Layout und bindet `tools/task0032/g1_cost_partition.py` separat. `planner_foreground.py` importiert daraus `COST_CALLS`. Die geprüften Dateistände beginnen mit `0badd95f`, `42442db8` und `4f3af907`. Die einzige geänderte Zeile erweitert eine Assertion der Berichtsauswertung zunächst um `jointPlannerExtrusionCases` und entfernt sie anschließend. Die importierte Tabelle ist gleich.

Bei einer weiteren Änderung zuerst die Datei mit dem zuletzt geprüften Stand vergleichen und die Wirkung auf die importierte Tabelle und die Initialisierung klären. Nur bei überprüfter Verträglichkeit die vollständige SHA-256 in `G1` ergänzen und Kurzprobe sowie beide vollständigen Abläufe erneut prüfen. Bei geänderten Voraussetzungen auch die betroffenen Beobachter neu zuordnen. Die Prüfsumme der übrigen Helfer bleibt davon getrennt.

## Aufbau

Die 11 × 11 Punkte des vorbereiteten Messprofils liegen bei X 15…215 und Y 30…230 mm. Die Tiefe der ersten zwei Spalten ist null, die der übrigen 128 Schritte. Der Test geht von einer eingerichteten, referenzierten Maschine und dem bekannten Schichtpaar 2.240 → 2.560 bei Ausblendstart 320 aus. Das Paar für die letzte Ausblendgrenze ist leer.

Ein echter G1-Aufruf plant Z2,25 und hinterlässt die 2.880 Schritte als Kandidaten. Der Test übernimmt ausschließlich diese geprüften Schichtwerte in die vorbereitete Ruheposition X65 Y40 Z2,25. Die Anfahrt zu diesem Ruhepunkt gehört zur Voraussetzung. Die X-Planung nach X85 mit E1 F150 bestätigt die Höhe und schreibt selbst die acht Bytes für 2.560 → 2.880. Nach dem ersten Warmup-Eintrag folgt der Auftrag Z2,50 E1 F300. Die Folge X105 E2 F150 wird entweder nach dem vierten Warmup-Eintrag oder erst nach der letzten X-Flanke der ersten Linie geplant.

| Auftrag | X | Z | E-Basis | Extraflanken | E-Netto | ECMP-Rest Q23 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| X85 E1 | 3.047 | 0 | 280 | 13 | 293 | 8.388.496 |
| Z2,50 E1 | 0 | 320 | 0 | 0 | 0 | 8.388.496 |
| X105 E2 | 3.048 | 0 | 280 | 0 | 280 | 8.388.496 |

Die beiden Planungszeitpunkte liefern dieselben Werte. Nach jeder X-Flanke prüft das Modell die vorzeichenrichtige E-Flankenbilanz und den Rest. Der E-Dienst läuft dabei bis zur Ruhe. Die Z-Strecke verwendet den vollständigen Vektor 17, weil nur der äußere Timer1-Einstieg den Abstand seit der letzten Z-Flanke erfasst. Nach der Z-Strecke setzt der Test ausdrücklich einen Vordergrundtermin vor dem ersten E-Schritt der nächsten Linie. Die zeitliche Erreichbarkeit dieses Ablaufs und die durchgehende UART- oder Heizlast sind nicht Gegenstand der Probe.

## Beobachtung am Pilotbild

Die Tabelle dokumentiert den bereits ausgeführten Pilotversuch mit ELF-SHA-256 `9c95d83b6f60111159ab09180e8d5e2f6fdc7f74720c48c096e717f2be4af375`. Die künftige CI-Bestätigung steht aus.

| Stelle | Adresse |
| --- | --- |
| G1-Dispatcher | 0x1f410 |
| Queue-Planer | 0x28968 |
| Acht gespeicherte Schichtbytes | 0x294a6…0x294c2 |
| Kopie der Schichthöhen im RAM | 0x023a…0x0241 |
| Neuberechnung und Lesezugriffe auf das Paar | 0xeb96, 0xecc0, 0xece2 |
| Übergabe der Quote | 0xf0e8…0xf0f4 |
| Queue-Aufruf | 0x1a7f4 |
| ECMP-Quote lesen, Rest schreiben, Zusatz buchen | 0x36eb0, 0x36ef4, 0x36f0e…0x36f1e |
| Timer0 COMPA | 0x2b144 |

Die Zusatzkontrollen ändern die angenommene Geometrie vor der Planung. Bei Relief 128 liegt die Ausblendgrenze bei 2.880. Die volle Quote ist 419.430 Q23. Bei Relief 120 liegt sie bei 2.720 in der Mitte der Schicht. Die halbe Quote ist 209.715. Beide Werte bleiben auch nach Bestätigung von 3.200 Schritten erhalten. Die gezielte Löschung nur der acht gespeicherten Bytes lässt die Quote in beiden Fällen auf null fallen.

## Reine E-Befehle und Druckbahn auf f37aed6b

Wiederholt mit den [beiden X44-Bildern](reloc_native_pair.md).
Bei früher und später Planung jeweils 280 Grundschritte plus 13
aus ECMP auf der ersten Bahn. Nach 320 Z-Schritten 280 ohne
Zuschlag auf der Folgefahrt. Der Rest bleibt in beiden Fällen
8.388.496 Einheiten Q23. Das Löschen des gespeicherten Paares
entfernt in beiden Gegenproben die benötigte Quote (419.430 und
209.715). Die [separate periodische Beobachtung](periodic_crossing.md)
prüft den Zeitpunkt der Neuberechnung.

[Der Rückzugstest](reloc_retract.py) verwendet dieselben Argumente
wie die vollständige Probe. Ein Rückzug vor und ein Wiedervorschub
nach 3.048 X-Schritten führen bei 0,4 mm zu −112 und +112 und bei
1 mm zu −280 und +280. Die Buchung, die Motorbilanz nach M400
und der zuvor leere Rest sind auf beiden Bildern null. Bei
vorbelegtem Rest ist der [Quelltest](https://github.com/Nibbels/Repetier-Firmware/tree/f37aed6bc53913fe7100cc0869e352e302e53b6a/tests)
maßgeblich. Eine Rückzugslänge wird hier weder vorgegeben noch
für ein Material empfohlen.
