# H1 · E am Ende der beiden weiteren Solo-Fahrten

**Alle sechs F5880-Modellfahrten auf RF2000-X44 #2995 erfüllen die
[Ratenbedingung](../advance/tail.md) bei neutralem Fluss.**
Zu den vier Kurzfahrten kommen der [gemischte Auftrag](../solo_block_serial.md)
und die [80-mm-Linie](../solo_group_long.md). Beide starten ab Boot mit einem
Hotend, BedMesh, Advance 20 ms und fünf offenen V2-Paketen als Obergrenze.
Die beiden Aufträge erreichen 6.392 X und netto 734 E bzw. 12.191 X und
netto 896 E. Zwischen erstem und letztem X tritt keine innere Nullrate auf.

| Profil | Verbleibende X | Nötig in X/s | Aus X und Anker mindestens | Mit Timer1 mindestens | Kleinster Aufrufwert |
|---|---:|---:|---:|---:|---:|
| Gemischt | 5 bis 2 | 874 | 909 | 954 | 956 |
| 80 mm | 10 bis 5 | 1.366 | 1.367 | 1.504 | 1.511 |

Die Werte sind Rechengrößen für den Vorhalt. Für die erreichte
Bahngeschwindigkeit zählen die realen Zeitabstände des Modells.

Am engsten ist der Nachweis bei fünf verbleibenden X auf 80 mm. Aus
11.797 Takten bis zum nächsten X folgen zunächst nur 1.361 X/s.
Vom X-Anstieg bis zum [Zeitanker](../solo_booking_scope.md) vergehen
mindestens 27 Takte, erst dann beginnt die volle Periode. Mit den
übrigen 11.770 Takten folgt ⌈32.000.000 / 11.770⌉ − 1.352 = 1.367.
Schon 20 abgezogene Takte genügen, 19 reichen für diese Rechnung
nicht. Eine zweite Rechnung nutzt die gemessenen 11.207 Takte bis
zur Auswahl des nächsten X-Interrupts ohne Abzug. Der [Beobachter](solo_scope.py)
liest zum Vergleich das Argument von `updateAdvanceSteps` bei `0x312a8`.

## Wann der letzte Rückschritt kommt

Alle Zeiten zählen ab dem SEI bei `0x31318` nach Freigabe auf null.
M400 läuft bereits. Die Richtung steht in beiden Fällen auf rückwärts.

| Profil | Saldo bei Freigabe | Letzter E-Anstieg | Erster Aufruf von drain() | Saldo dort | Aufruf von M114 |
|---|---:|---:|---:|---:|---:|
| Gemischt | −2 | 2.988 | 1.367 | −1 | 22.774 |
| 80 mm | −1 | 415 | 2.611 | 0 | 20.398 |

Bei I = 36 beträgt die bedingte Grenze bis zum letzten E-Anstieg
24.681 bzw. 18.015 Takte. Für die inneren Vorhaltänderungen im
geprüften Schlussabschnitt vergehen höchstens 984 bzw. 410 der
angesetzten 19.551 Takte. Die erfolgreiche Prüfung bei `0x9fe0`
braucht jeweils 89 Takte bis `drain()`. Beide Aufträge enden mit
Saldo und Vorhalt null. Die gemessenen Eintrittszeiten gelten nur
für diese Fahrten. Die [Dienstbedingungen](../advance/terminal.md)
bleiben erforderlich. Bei kleinerer Rate oder verändertem Fluss kann
ein einzelner Gegenschritt weiterhin auf Entleerung oder neue
Anforderung warten. Keine mechanische Abnahme. `releaseProof=False`.

## Wiederholen

Ab `research/task0032-ports` mit [denselben Eingaben und vorbereitetem
App-Verzeichnis](wait_observe.md#wiederholen). Für die Aufzeichnung
kann PyPy 3 verwendet werden.

```sh
for name in long mixed
do
    python3 -B -m joint.solo_scope "$name" "$out/$name.json" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$out/app" "$ARDUINO"
done
python3 -B -m joint.solo_scope_check "$out"
python3 -B -m joint.solo_scope_test "$out"
```

Der [Prüfer](solo_scope_check.py) gleicht Empfang, X-Anstiege,
Vorhalt und E-Saldo mit den Portdaten ab. Die sortierte JSON-Zeile
mit LF einschließlich beider Spurprüfsummen hat SHA-256
`4eb334587b5a74efe3514a144a824500884fd976a41f12fc584f74fa04eee9bb`.
Die [Gegenprobe](solo_scope_test.py) erkennt alle 14 Änderungen und
prüft die Grenze zwischen 19 und 20 Takten.
