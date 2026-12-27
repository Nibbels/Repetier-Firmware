# RF2000-X44 · Aufwand vor der ersten Belegungsprüfung

Der lokale Versuch `pgd` verändert ausschließlich die Vorbereitung von Bewegungen. Die beiden Belegungsprüfungen bleiben bei jeweils mindestens drei veröffentlichten Einträgen. Der Aufbau ist auf die Firmware von `1b16d032` und das RF2000-X44-Modell beschränkt. Es gibt keine Freigabe für einen Drucker.

## Gleiche Eingänge am Funktionsaufruf

Mit Belegung drei, 98 mm/s, 20 ms Advance und derselben Versorgung von 5.405 Schritten/s liefern beide Binärbilder für N238 und N239 jeweils identische 65 Bytes im vorbereiteten Bewegungseintrag. Beide Befehle buchen nach Berücksichtigung des E-Rests vier Grundschritte. Die Raten und der ganzzahlige Advance-Faktor bleiben bei 2.533 und 147 sowie 2.455 und 152. Gezählt sind die eigenen Takte der fünf separat aufgerufenen AVR-Funktionen einschließlich RET, ohne aufrufende Routine und Interrupts.

| Abschnitt | Referenz N238 | Versuch N238 | Referenz N239 | Versuch N239 |
|---|---:|---:|---:|---:|
| Kartesische Ziele X, Y, Z | 3.648 | 1.789 | 3.648 | 1.789 |
| Geometrie | 1.073 | 312 | 1.077 | 312 |
| Geprüftes Geschwindigkeitsprofil | 7.197 | 6.562 | 7.219 | 6.587 |
| Summe | 11.918 | 8.663 | 11.944 | 8.688 |
| Ersparnis | | **3.255** | | **3.256** |

Die drei Änderungen sind im [Generator](solo_prepare_build.py) getrennt auswählbar.

- **d** prüft bei Direktziel null, fehlender Jog-Referenz und seitlichem Korrekturwert null eine hinreichende untere Schranke des Software-Endanschlags. Für mindestens 16.384 Schritte und ein normales, positives Schrittmaß unter 2⁹⁶ ist das Produkt endlich und mindestens 2¹⁴ mal so groß wie das Schrittmaß. Diese Untergrenze ist exakt darstellbar. Nur strikt kleinere nichtnegative Ziele benutzen die Abkürzung. Die übrigen Fälle durchlaufen einschließlich aller Klemm- und Jog-Effekte den früheren Pfad.
- **g** ersetzt bei einer einzigen X- oder Y-Länge im Bereich [2⁻⁶³, 2⁶⁴) das gerundete Quadrat und dessen Wurzel durch die Länge. Alle Quadrate bleiben normal und endlich. Die obere Distanzschätzung bleibt unverändert. Der [Hosttest](solo_prepare_root.cpp) durchläuft alle 8.388.608 Mantissen mit der binären Gleitkommawurzel des Hosts und einem Modell des positiven Normalpfades der AVR-Wurzel. Die Hochskalierung um Zweierpotenzen ändert dabei nur den Exponenten. Der Test führt das AVR-Programm für diese vollständige Menge nicht aus.
- **p** nutzt bei Belegung drei den exakten Faktor ¼ der bisherigen Interpolation. Die erste Subtraktion bleibt gerundet. Die übrigen Gewichte bleiben unverändert.

Der [AVR-Vergleich](solo_prepare_linked.py) prüft 699 Zielvarianten mit und ohne Korrektur, 108 Geometriefälle und 480 Varianten des vorbereiteten Profils. Der Flashbedarf einschließlich initialisierter Daten steigt von 247.996 auf 248.228 Bytes. Der globale SRAM-Bedarf bleibt bei 5.594 Bytes.

## Vollständiger Lauf ab Anwendungsstart

**Bei 275 ms bleiben beide Halte bestehen.** Die [vier simulierten Fahrten](solo_prepare_run.py) liefern vor N238 einen gemessenen Zulauf von 5.657 statt 5.405 Schritten/s. Bei fast voller Queue steigt die daraus abgeleitete Obergrenze von 6.080 auf 6.364 Schritte/s. Während der Sendepause fahren die bereits geplanten Bewegungen entsprechend schneller ab. Bei 275 ms hat sich die Belegung schon bei der Vorbereitung von N238 und N239 von zuvor je drei auf einen und zwei Einträge verringert.

Die Tabelle zeigt die Belegung an der ersten Schutzprüfung, den Abstand benachbarter steigender X-Flanken und die Zahl der E-Rückpulse innerhalb dieser Lücke, jeweils zuerst für N238 und dann für N239. Die Gesamtzeit reicht von der ersten bis zur letzten steigenden X-Flanke des Druckabschnitts. Alle Zeiten außer der Sendepause sind Takte bei 16 MHz.

| Sendepause | Belegung | X-Abstand | E rückwärts | Gesamtzeit |
|---:|---:|---:|---:|---:|
| 0 ms | 39 / 39 | 4.323 / 4.085 | 0 / 0 | 29.878.247 |
| 200 ms | 12 / 12 | 4.588 / 4.210 | 0 / 0 | 30.857.519 |
| 275 ms | 1 / 2 | 49.884 / 49.229 | 2 / 3 | 31.524.848 |
| 500 ms | 4 / 4 | 3.813.087 / 6.410 | 2 / 0 | 34.863.139 |

Bei 275 ms erreicht N238 die erste Prüfung nach 66.966 Takten ab Sendestart. Im [Referenzlauf](solo_queue_reserve.md) waren es 104.340. Beide Befehle scheitern im Versuch bereits an der ersten Prüfung. Nur bei 500 ms läuft die Queue nach N237 leer. Dort gehören die vier Plätze vor N238 zum Wiederanlauf. Die anschließende Verbindung auf N239 wird übernommen.

Der [Prüfer](solo_prepare_check.py) gleicht alle 1.024 vorbereiteten Einträge mit Primärschritten, Rate und Advance-Faktor ab. Je Lauf kommen alle 5.734 Bytes an. Vor der Positionsmeldung sind X = 7.802, Y = 0, Z = 254 und E netto = 896 erreicht. Für beide Übergänge jeder Fahrt werden je elf gezielte Änderungen an Spur oder Slot verworfen. Die Zeitwerte zur E-Bedienung stammen aus der Referenz und geben für dieses Binärbild nur einen Vergleich. Aus vier Verläufen lässt sich keine allgemein zulässige Sendepause bestimmen.

HEX SHA-256 `7a9d02696a55f50abfe040d712b0446b4497cd450dc7d81c16e3a25cc7baccfd`. Der Prüfer bindet die vier Rohspuren an den SHA-256-Wert `a38160b625f301266de170ad1688e0dbb8829623ab9f98e6921a35bb120dda07` über die nach Dateinamen sortierten binären Einzelprüfsummen.

## Wiederholung

Mit den Eingängen aus dem [Versuch zur Schrittrate](solo_rate.md), der lokalen Basis `reference` aus dem unveränderten Generator mit `1 plain`, dem Buchungsbericht und einem leeren Ausgabeverzeichnis ausführen. Aktive Assertions verwenden.

```sh
set -eu
python3 -B "$R/solo_prepare_build.py" "$CURRENT" "$CLI" "$out/pgd" pgd
g++ -std=c++17 -O3 -Wall -Wextra -Werror "$R/solo_prepare_root.cpp" -o "$out/check-root"
"$out/check-root"
pypy3 -B "$R/solo_prepare_linked.py" "$CURRENT" "$g/reference" "$out/pgd"
pypy3 -B "$R/solo_prepare_run.py" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$out/pgd" "$out/pgd-run"
python3 -B "$R/solo_prepare_check.py" "$OBJDUMP" "$out/pgd" "$out/pgd-run" "$BOOKING"
```
