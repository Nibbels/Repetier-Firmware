# RF2000-X44 Solo · Identität des periodischen Laufs

[refresh_bind.py](refresh_bind.py) prüft für den [20-mm-Versuch](periodic_crossing.md)
jedes Originalarchiv getrennt gegen den lokalen Piloten. Gleiche
Beobachteradressen und Symbole allein genügen dafür nicht. So haben
Arduino #3000 und Native #1436 dieselben Symbole, aber unterschiedliche
HEX-Dateien und dekodierte Befehlslisten. Beim Paar #3003/#1439 gilt
dasselbe.

## Entscheidung je Bild

- Der Prüfer fordert die von außen vorgegebenen SHA-256 und die
  gemeinsame Commit-ID, eindeutige ZIP-Einträge, den Bezug beider
  Native-Berichte auf Arduino, den Bootloader und die Werkzeugprüfsummen.
  `load_image` erzeugt HEX, Symbole und Maschinenlisting erneut aus jeder
  ELF. Die Gates müssen aus dem zugehörigen Arduino-IRQ-Bericht stammen
  und alle im Piloten verwendeten Maschinenstellen bestätigen.
- Die beiden Pilotspuren sind separat durch ihre SHA-256 und
  `refresh_check.review` gebunden. Die Modellprüfung umfasst 23 Dateien
  des Interpreters, der Eingabemodelle und der Auswertung sowie die fünf
  EEPROM-Header aus #2992. Die Eingaben bleiben das Werkzeugsortiment
  aus #1436, der Bootloader, die synthetischen Einstellungen, das externe
  128-Schritte-Profil und die zwei unveränderten ASCII-Zeitfolgen.
- **Identität** verlangt das gleiche HEX, identische Symbolausgabe und
  Gleichheit aller neun Felder des AVR-Modells vor Anfügen des identischen
  Bootloaders. Geprüft werden der gesamte Flash einschließlich Datum,
  initiales SRAM, Befehle mit Operanden und Kommentaren, Labels, Symbole
  und Größen, Board, Modellvariante und Pin-Tabelle. Die ELF-ID und
  quelltextbezogene Teile des Listings dürfen abweichen. Hier lässt sich
  die Originalspur des Piloten auf die identische Modellmaschine beziehen.
  Der Prüfer meldet diese Herkunft ausdrücklich.
- **Abweichung** erfordert bei gleichbleibenden Beobachtern zwei neue
  Aufnahmen des betroffenen Bilds. Der Vergleich prüft alle Rohbytes
  beider Spuren. Einzig die einmalige ELF-ID in der Vergleichsvorlage
  erhält den Wert aus dem Originalarchiv. Die Dateien werden unverändert
  gelesen. Bei veränderten Beobachtern, Eingangsdaten, Zeiten oder
  Zuständen stoppt die Zuordnung.

## Wiederholung

`TRACES` enthält die unveränderten Pilotdateien `early.json` und
`delayed.json`. Die sieben gemeinsamen Parameter beginnen mit den sechs
Eingaben der [Aufnahme](periodic_crossing.py). Ein Aufruf ohne `--pair`
prüft nur Modell und Pilot. Beide Python-Interpreter benötigen aktive
Assertions. Die Skripte liegen im Ordner `parallel/a`.

```sh
set -- "$FW2992" "$ZIP2992" "$NATIVE1436" "$OBJDUMP" "$ARDUINO3000" "$PILOT" "$TRACES" \
  --pair "$COMMIT" "$SHA_A" "$SHA_N" "$ARDUINO" "$NATIVE"
python3 -B refresh_bind.py "$@" --inspect
```

Meldet beispielsweise nur Native `fresh run required`, folgen diese
Aufrufe. Für ein abweichendes Arduino-Bild lauten die Aufnahmebefehle
entsprechend `--capture arduino early` und `--capture arduino delayed`.
Die Dateien `native-early.json` und `native-delayed.json` bzw. ihre
Arduino-Pendants müssen vor der Aufnahme neu sein. Bei zwei identischen
Modellmaschinen genügt der abschließende Vergleich.

```sh
pypy3 -B refresh_bind.py "$@" --capture native early
pypy3 -B refresh_bind.py "$@" --capture native delayed
python3 -B refresh_bind.py "$@"
```

Nur der letzte Aufruf prüft das vollständige Paar. `--inspect` und
`--capture` sind getrennte Teilschritte. Bei neuer Aufnahme belegt
das Ausführungsprotokoll des jeweiligen `--capture`-Aufrufs deren
Herkunft. Der Endvergleich prüft den Inhalt der gespeicherten Dateien.
Er trifft keine Aussage über andere Eingangsphasen oder reale Hardware.
