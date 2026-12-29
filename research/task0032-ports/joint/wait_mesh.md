# X44 · Z-Warten mit gemessener Bettform

Für Arduino #2995 lässt sich der [Nachweis im flachen Profil](zqueue_sense.md)
auf aktive, geprüfte Messprofile der Slots 1 bis 9 erweitern. Maßgeblich
ist die größte Höhendifferenz D im ganzen Gitter, gemessen in Z-Schritten.
Die Tabelle nennt **hinreichende Grenzen für D**, bei denen der
Wartezweig vor der Queue entfällt. Alle Werte gelten einschließlich
der Grenze, bei aktiviertem Ausgleich und 1.280 Z-Schritten/mm.

| Während des betrachteten Abschnitts | Alle Z | Nur nominales Z > 0 |
|---|---:|---:|
| Fester SenseOffset, auch ungleich null | 307 | 320 |
| SenseOffset 0 bis 180 µm, Referenz und manueller Offset null | 77 | 90 |
| SenseOffset 0 bis 180 µm, beliebige feste gültige Referenz und manuelle Korrektur | 76 | 89 |

Ein bereits wirksamer großer Offset verschiebt das ganze Intervall.
**Angewendeter Stand und schon veröffentlichtes Ziel müssen beide zu
Beginn darin liegen.** Das ist nach dem Einschalten oder einem
Profilwechsel gesondert zu prüfen. Bei konstanten 300 µm und D = 307,
Referenz und manueller Korrektur null, ergibt sich etwa [77, 397].
Ein übernommener Stand null ist hier ausgeschlossen. Der aktuelle
Sense-Wert muss im angegebenen Bereich liegen, auch bei einer nachträglich
gesenkten Obergrenze. Der Bereich 0 bis 180 erlaubt beliebige Änderungen
innerhalb dieser Grenzen einschließlich Löschen.

## Warum das Intervall erhalten bleibt

1. In `BedMeshProfileGrid.h` akzeptiert `finish()` beim Messprofil nur
   geordnete kalibrierte XY-Koordinaten mit einem Stützpunkt der Tiefe
   null und speichert D als größte Tiefe. `BedMeshInterpolation.h`
   verwendet die negativen Tiefen. Am Rand gilt der Randwert.
   Im Inneren ist der Abstand d höchstens so groß wie die Breite w,
   auch bei vorzeichenübergreifenden Koordinaten durch die Subtraktion
   in uint32. `scaledDelta` berechnet für zwei Höhen a und b den
   vorzeichenbehafteten Anteil von b − a mit Betrag
   `floor(|b−a| × d / w)`. Bei Breite null ist der Anteil null.
   Für d bis 65.535 passt das Produkt in 32 Bit, sonst in 48 Bit bei
   64-Bit-Rechnung. Der Anteil überschreitet die Differenz nie.
   Erst in X, dann in Y bleibt die Höhe damit zwischen −D und null.
2. `PrintLayers.h` bestimmt das Ende der Ausblendung aus Start plus
   20 × D. Für den geprüften Bereich liegt der Start bei 1 bis 1.280.
   `BedMesh.cpp` übergibt die relative Oberkante null. Für positives
   Z erhält `BedCompensation.h` die Form, verkleinert ihren Betrag
   mit derselben Ganzzahlrechnung oder liefert null. Bei D = 0 gibt
   es keine Zwischenstufe. Bei Z = 0 kommen 13 Schritte hinzu, bei
   negativem Z gilt konstant +13. Damit liegt die Form in [−D, C],
   mit C = 0 bei durchweg positivem Z aller Veröffentlichungen und
   C = 13 sonst.
3. Der kombinierte Offset O(s) wird einmal gerundet und **nach** der
   Ausblendung addiert. Für s zwischen l und h liegen alle neuen Ziele
   in `[O(l) − D, O(h) + C]`. Bei Breite höchstens 320 ist jede
   mögliche Differenz innerhalb der Wartegrenze. Ein erfolgreicher
   Korrekturschritt oder das Verrechnen eines entgegengesetzten Schritts
   bewegt den Stand jeweils um eins zum Ziel. Ausbleibende Schritte
   ändern ihn nicht. Auch eine beliebige Neuberechnung zwischen
   Schritten erhält somit die Aussage.

Dabei gelten das feste gültige Profil einschließlich Offset, feste
Achskalibrierung, kohärente Übergaben und die regulären Schreibwege wie
bei [Slot 0](zqueue_sense.md). Ausschalten, Neuladen, Rücksetzen und
Änderungen an diesen Voraussetzungen beenden den Abschnitt.

## Prüfung der Rundung

Mit Referenz R in Einheiten von 1/128 µm und manuellem Wert m in µm
ist `F = R + 128 × (m + s)`. Bei 1.280 Schritten/mm entspricht O(s)
der Rundung von F/100 zur nächsten ganzen Zahl, genau in der Mitte
weg von null. Die zulässige vorzeichenbehaftete 16-Bit-Referenz aus
`begin()` hat |R| ≤ 3.276.849. Bereits 3.276.850 Einheiten ergeben
im Betrag 32.769 Schritte. Die Umrechnung ist monoton. Bei |m| ≤ 10.000
und s von 0 bis 300 bleibt |5F| unter 2²⁵. In binary32 bei Rundung zur
nächsten Zahl ist F exakt, der absolute Fehler des Produkts 5F × 256
beträgt höchstens 256. Bei der Division durch 128.000 kommt unter
65.536 Schritten höchstens 1/512 Schritt hinzu. Zusammen sind das
weniger als 0,01 Schritt. Die Halbwerte selbst sind exakt, weil dort
5F gerade ist. Alle anderen Werte haben mindestens 0,01 Schritt Abstand
zur Rundungsgrenze. Das ist eine Rechnung unter den genannten
Gleitkommaannahmen, kein Test der AVR-Bibliothek.

Die Spanne bei 180 µm beträgt vor dem Runden 230,4 Schritte.
Die beiden Rundungsfehler vergrößern sie um höchstens einen Schritt.
Ganzzahlig bleiben höchstens 231. Schon m = −2 µm bei R = 0 erreicht
diesen Wert mit −3 und 228. Bei R = m = 0 genügen 230.

## Wo das Warten real möglich bleibt

Ein gültiges 2×2-Gitter mit einer Tiefe von 322 und ansonsten null,
Referenz, manueller und aktiver Sense-Korrektur null, liefert am
tiefsten Eckpunkt bei nominalem Z = 640 und Ausblendstart 1.280 das
Ziel −322. Angenommen, der angewendete Stand ist noch null. Ohne
aktives Segment und ohne Direktfahrt kann Timer1 vor `needCmpWait()`
einen Schritt ausführen. Selbst nach diesem Schritt bleiben −321.
Bei referenzierter Z-Achse, Motorposition 639, ohne Fehler oder Scan
und mit freiem Weg nach unten ist `correctionLimited(false)` falsch.
`correctionDelaysQueue()` liefert wahr. Bei gesperrtem Weg oder nach
einem weiteren Schritt entfällt dieses Warten. Das Beispiel prüft
einen möglichen Entscheidungszustand. Seine Erreichbarkeit aus einem
konkreten Druckauftrag und die UART-Zeit bleiben offen.

Der [Prüfer](wait_mesh.py) übernimmt die Quellbindung aller 200
Sketch-Dateien und die Schreibstellen aus dem Slot-0-Nachweis.
Fünf geänderte Quellkopien im Speicher müssen scheitern.
Die [Tests](wait_mesh_test.py) prüfen unter anderem das Runden mit
Dezimalzahlen, Interpolation mit Brüchen und alle ganzzahligen Paare
in drei Grenzintervallen. Im Verzeichnis `research/task0032-ports`
ausführen.

```sh
python3 -B joint/wait_mesh.py "$W/source"
python3 -B -m unittest joint.wait_mesh_test
```

Die übrigen [Voraussetzungen des Queue-Einstiegs](zqueue_entry.md)
gelten weiter. `conditional=True`, `releaseProof=False`.
