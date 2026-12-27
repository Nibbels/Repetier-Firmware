# RF2000 Solo · Kosten von E, Vorhalt und Z bei konstanter Rate

**Die Einzelschritte im schnellsten Bild erreichen 75,22 mm/s mit 14,66 % Zeit außerhalb aller Interrupts.** Im [vorigen Versuch](solo_rate.md) lagen die besten Werte der langen Geraden bei 73,41 mm/s und 3,37 %. Auf kurzen Linien mit unterbrochenem Nachschub steigen bei der neuen Variante die Geschwindigkeitsstreuung und die Wartezeit des Extruders gegenüber #2995. Die bisherige Firmware bleibt Referenz.

## Varianten

Alle sechs Bilder sind lokale Experimente ab `1b16d032` mit je einem Schritt pro Timer1-Aufruf. Die [Aufteilung von 11.455.412 Takten](solo_steady_cost.md) im Vorläufer `triple` hat die Auswahl bestimmt. Der separate [Versuch zum Vektoreintritt](solo_frame.md) ist in keinem Bild enthalten. Alle belegen 5.594 Byte statisches SRAM.

| Bild | Flash in Byte | Änderung |
|---|---:|---|
| due | 247.896 | [E-Phase vorrechnen](solo_due_build.py). Nur bei fälligem Puls Platz für zwei Buchungen prüfen. Erst nach Annahme veröffentlichen. |
| stack | 247.926 | Dieselbe E-Prüfung mit XY-, Advance- und Periodenänderung aus `triple`. |
| steady | 248.032 | [Kombination](solo_combined_build.py) aus `stack` und [konstantem Vorhalt](solo_advance_cache.md) bei bereits erreichtem positiven Ganzzahlziel. |
| sooner | 248.078 | Wie `steady`, zusätzlich die frühere Vergleichszeit für X um 320 Takte. |
| level | 248.106 | Wie `steady`, bei [ausgeglichener Z-Korrektur](solo_settled_z_build.py) den Takt direkt zurücksetzen, sofern der Treiber bereit ist und weder Fehler noch Scan vorliegen. |
| ahead | 248.152 | Wie `level` mit dem früheren X-Vergleich aus `sooner`. |

Der [Beobachter](solo_due_run.py) und der [Vergleich](solo_due_check.py) binden HEX, ELF-Text, zwei Queue-Schreiborte und alle sechs Ergebnisdateien je Bild. Sie zeichnen Raten und E-Ausgang im selben Lauf auf. Bei vier Bildern verschiebt sich die LTO-Nummer eines Funktionsklons. Beide CALL-Ziele werden geprüft. Nur für den Bezeichnervergleich erhält eine private Kopie die ursprüngliche Nummer.

## Fahrt mit F5880

Drei 20-mm-Fahrten pro Bild ohne E, mit E und auf zwei G1 verteilt mit E. Die Geschwindigkeiten betreffen 2.070 X-Abstände im Inneren in mm/s. Bei der 80-mm-Fahrt mit E sind es 10.190 Abstände. Alle 12 kurzen Fahrten mit E liefern je 224 Nettoschritte, alle sechs langen je 896. Die Geschwindigkeitsvorgabe beträgt 98 mm/s.

| Bild | Ohne E | Mit E | Geteilt | 80 mm | Eigene Timer1-Takte auf 80 mm | Zeit außerhalb aller IRQ |
|---|---:|---:|---:|---:|---:|---:|
| #2995 | 64,38 | 58,45 | 58,44 | 58,457 | 12.627.262 | 21,47 % |
| due | 64,377 | 59,512 | 59,428 | 59,480 | 12.336.838 | 21,85 % |
| stack | 66,493 | 61,170 | 61,203 | 61,160 | 11.164.990 | 26,56 % |
| steady | 66,494 | 61,133 | 61,178 | 61,191 | 10.849.100 | 28,34 % |
| sooner | 81,479 | 74,021 | 73,845 | 74,100 | 11.207.058 | 12,42 % |
| level | 66,473 | 61,206 | 61,210 | 61,232 | 10.361.372 | 31,09 % |
| ahead | 81,681 | 75,136 | 74,870 | 75,222 | 10.717.374 | 14,66 % |

Die [Rechnung von Flanke zu Flanke](solo_due_cost.md) erklärt, weshalb eine kürzere Berechnung nach dem Anstieg hauptsächlich Zeit für die Hauptschleife schafft. Der Folgetermin bezieht sich weiterhin auf den Anstieg samt Motorbuchung. Bei `ahead` spart das Vorziehen gegenüber `level` 3.249.741 Takte im Messfenster, kostet aber 356.002 zusätzliche Timer1-Takte.

Bei `ahead` fällt ein alter Timer0A-Vergleich genau auf das erste Löschen des Flags bei Takt 134.272.241. Der reguläre Lauf stoppt hier im Modell. Die [unabhängige Wiederholung](solo_due_tie.py) verfolgt den Vorrang des Ereignisses und den Vorrang des Löschens parallel. Der Kanal bleibt maskiert und das Flag ungelesen. Nach dem neuen OCR-Wert 86 bei Takt 134.272.263 und dem zweiten Löschen zwei Takte später stimmen beide Timerzustände wieder überein. Das nächste Ereignis ist jeweils 134.272.433. Diese Auflösung gilt ausschließlich für diesen einen Zusammenfall.

## Was selbst bei idealer Planung fehlt

Im [separaten Timer0-Graphen](solo_due_inventory.py) ergeben sich für alle sechs Programme dieselben Mindestkosten. Wie in der [ursprünglichen Gruppenrechnung](solo_group_floor.md) wird ein regelmäßiges Raster vorausgesetzt. Für 10.923.680 Takte bleiben nach Abzug zweier Randereignisse je Quelle mindestens 2.664 PWM-Aufrufe, darunter 1.332 mit Tastenabfrage, und 664 Überläufe. Im Messabschnitt steigt der Grundauftrag um 749, der Vorhalt bleibt gleich. Bei weiterhin höchstens vier Schritten Zuwachs des offenen Saldos bleiben mindestens 745 Motorpulse.

Die [bedingte Untergrenze](solo_due_floor.py) beträgt damit 1.332 × (232 + 301) + 664 × 80 + 745 × 195 = **908.351 Takte**. Für Timer1 bleiben höchstens 10.015.329 Takte, selbst bei kostenloser Hauptschleife und UART. Bei unveränderter Timer1-Arbeit überschreitet `level` diesen Wert um 346.043 und `ahead` um 702.045 Takte. Selbst ein pauschaler Abzug von 26 Takten je Schritt ließe bei `level` 81.103 Takte offen. Diese angenommene Ersparnis ist keine Messung eines kombinierten Bilds.

Für eine Untergrenze der Dauer wird die Mindestzahl der periodischen Dienste mit der jeweils verlängerten Dauer bis zum Fixpunkt neu berechnet. Das ergibt bei `level` mindestens 11.295.780 Takte und bei `ahead` mindestens 11.678.673. Die Rechnung setzt mindestens 1.072 Takte pro Abstand, dieselbe Eigenarbeit, fortlaufende Timerdienste und den genannten E-Saldo voraus. Sie ist keine allgemeine Geschwindigkeitsgrenze für einen geänderten Executor.

## Kurze Linien

Die Zellen nennen die 256 G1 ohne und mit 275 ms Pause vor N238. Je Fahrt kommen 5.734 Bytes an. Alle zwölf Fahrten erreichen 896 Nettoschritte. Die Streuung ist der Variationskoeffizient über die 7.709 inneren X-Abstände. Die längste spätere Wartezeit zählt vom offenen E-Auftrag bis zur zugeordneten Flanke nach dem ersten Schritt. Auch die Wartezeit auf eine weitere Buchung bei Gegenrichtung zählt mit.

| Bild | mm/s | Streuung in % | Rückpulse | Spätere E-Wartezeit in Takten | Minimale Belegung bis N238 mit Pause |
|---|---:|---:|---:|---:|---:|
| #2995 | 30,468 / 28,811 | 11,9588 / 16,9367 | 7 / 20 | 35.998 / 39.293 | 2 |
| due | 30,812 / 29,042 | 11,8981 / 17,1877 | 7 / 19 | 36.063 / 39.164 | 2 |
| stack | 31,936 / 29,947 | 12,1136 / 17,6898 | 9 / 20 | 35.517 / 51.552 | 1 |
| steady | 31,570 / 29,669 | 12,3667 / 17,7403 | 8 / 19 | 35.495 / 51.262 | 1 |
| sooner | 31,464 / 29,540 | 12,8589 / 18,1343 | 8 / 19 | 35.656 / 51.546 | 1 |
| level | 32,045 / 30,061 | 12,1241 / 17,7436 | 7 / 18 | 35.597 / 51.722 | 1 |
| ahead | 32,056 / 30,057 | 12,1023 / 17,6956 | 7 / 18 | 35.682 / 51.597 | 1 |

Die [Prüfung der Sperren](solo_due_masks.md) trennt die beobachteten Zeiten und die verknüpften Obergrenzen. Nur `due` besteht die reguläre lokale Inventur. Bei `steady` und den drei folgenden Varianten steigt das Maximum im konservativen Timer1-Graphen um 33 Takte. Die Variante `due` spart 100 Byte Flash, verlängert aber die Sperre bei der lokalen E-Prüfung. Bei `level` und `ahead` scheitert zusätzlich die bisherige Zuordnung des nominellen Z-Schritts. Keine Übernahme und kein Hardwareversuch.

## Reproduktion

Die [Eingaben der vorherigen Serie](solo_rate.md#wiederholung) und [booking.json](solo_e_levels.md#wiederholung) vorbereiten. `CHECKER` bezeichnet `22defc36`. Frische Zielverzeichnisse verwenden. Die [zusätzlichen Tests für Advance](solo_advance_cache.md) nutzen die Host-Ausgabe erneut. Der allgemeine Hostlauf ersetzt die Vorhaltrechnung durch einen leeren Aufruf und enthält den AVR-spezifischen Z-Zweig nicht.

```sh
set -eu
for name in due stack steady sooner level ahead
do
    b="$g/$name"
    case "$name" in
        due|stack) build=solo_due_build ;;
        steady|sooner) build=solo_combined_build ;;
        level|ahead) build=solo_settled_z_build ;;
    esac
    python3 -B "$R/$build.py" "$CURRENT" "$CLI" "$b" "$name"
    python3 -B "$CHECKER/tools/task0032/current-direct-energy-replay.py" \
        --source "$CURRENT/Repetier" --candidate "$b/source/Repetier" --out "$b-host"
    python3 -B "$R/solo_due_host.py" "$CURRENT/Repetier" "$b/source/Repetier" "$b-host"
    python3 -B "$R/solo_due_inventory.py" "$CHECKER" "$b"
    if ! pypy3 -B "$R/solo_due_run.py" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$b" "$b-run" > "$b.log" 2>&1
    then
        test "$name" = ahead
        grep -F "('coincident same-bit event/clear outside model', 134272241, 2, 'W1C')" "$b.log"
        pypy3 -B "$R/solo_due_tie.py" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$b" "$b-long"
        test ! -f "$b-run/wet.json"
        cp "$b-long/wet.json" "$b-run/wet.json"
    fi
    python3 -B "$R/solo_due_check.py" "$OBJDUMP" "$b" "$b-run" "$out/booking.json"
done
```

Der [E-Test](solo_due_host.py) prüft pro Bild 1.920 synthetische Anfangszustände mit beiden Vorzeichen, direkter Bewegung und Warteschlange, darunter 480 exakte Nullgrenzen und 568 nach der Reservierung unterdrückte Impulse. 3.996 Wiederholungen bei fehlender Kapazität erhalten den vorherigen Zustand. Sechs Gegenproben je Bild werden abgewiesen. In den zwölf kurzen AVR-Fahrten verwerfen die Prüfungen zusätzlich je sieben Änderungen an der Ratenberechnung und zehn an der E-Buchung. `releaseProof=False`.
