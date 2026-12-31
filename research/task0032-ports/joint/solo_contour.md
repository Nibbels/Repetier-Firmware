# Wiederholte Kontur auf dem RF2000-X44 im AVR-Modell

[Das Profil](solo_contour_job.md) läuft ab Reset mit den gleichen
[Startdaten und Prüfsummen](wait_rxwindow.py) wie die bisherigen
V2-Fahrten. Die sieben Varianten lassen sich einzeln im Verzeichnis
`research/task0032-ports` mit aktiven Assertions wiederholen.

```sh
for mode in steady pause mesh mesh-pause mesh-drain mesh-z mesh-overlap
do
  python3 -B -m joint.solo_contour "$mode" "$out/$mode" \
    "$src2992" "$zip2992" "$boot" "$objdump" "$prepared2995" "$zip2995"
done
```

Das Zielverzeichnis muss existieren und die Dateien müssen neu sein.
`steady` und `pause` beginnen auf der ebenen Stelle, `mesh` sowie
`mesh-pause`, `mesh-drain`, `mesh-z` und `mesh-overlap` weiter rechts auf demselben
synthetischen BedMesh.
`pause` und `mesh-pause` verschieben den Beginn von N119 um
8.000.000 Takte. Die frühen Pausen verschieben N39 (`mesh-drain`)
oder N30 (`mesh-z`) um 16.000.000 Takte. Bei `mesh-overlap` beträgt
die Verschiebung von N30 nur 13.632.000 Takte. Das ist eine Lücke auf
der Leitung. Die Bewegung kann
währenddessen noch gepufferte Aufträge ausführen.

[Die Aufzeichnung](solo_contour.py) übernimmt den virtuellen Sender
und die Portbeobachtung der [Binärfahrt](../solo_endpoint_binary.py).
Der Eintritt in den V2-Teil liegt bei Takt 120.474.342. Jede Abnahme
der Queue-Tiefe an der Freigabestelle erfasst Takt, Resttiefe, XYZ
aus den Portflanken, Netto-E, offenen E-Saldo, Advance und die fünf
Z-Werte Motor, Soll ohne Korrektur, Direktfahrt, Korrekturziel und
ausgeführte Korrektur. Die beiden E-Buchungsstellen erfassen Takt,
Folgeadresse, ECMP-Verhältnis und Rest vor der Buchung. Adressen und
Startzustand gelten nur für das verlinkte Programm aus #2995.

[Die Sendertests](solo_contour_test.py) prüfen die Wartezeit bei
unterschiedlicher Reihenfolge von Quittung und Leitungsende, den
Eintrittszustand und den Schutz vorhandener Ausgaben. Die langsamen
AVR-Läufe erfordern zusätzlich die archivierten Eingaben. Die Daten
beschreiben die simulierten elektrischen Ausgänge. Mechanik,
Materialfluss und die USB-Verbindung zum Drucker bleiben offen.
