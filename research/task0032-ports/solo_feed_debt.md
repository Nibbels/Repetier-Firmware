# Solo · E-Rückstand über 256 kurze Bewegungen

**Alle zwölf Fahrten enden mit 896 Netto-E-Schritten, abgebautem Vorlauf und leerem E-Auftrag.** Bei 275 ms Sendepause wächst der beobachtete Rückstand in `both` auf −3 bis +3 Schritte. Die unveränderte Referenz bleibt bei −2 bis +2. Die letzte steigende E-Flanke liegt bei allen Fahrten mindestens 17.334 Takte vor dem Aufruf von M114 nach M400. Sämtliche Angaben beziehen sich auf das AVR-Modell des RF2000-X44.

## Was gezählt wird

Der [Beobachter](solo_feed_debt.py) protokolliert die Speicherzugriffe des E-Ausgangs. Abgesehen von dieser Aufzeichnung muss der vollständige Ablauf exakt mit dem zuvor geprüften Lauf übereinstimmen. Der [Vergleich](solo_feed_debt_check.py) berechnet die 896 Grundschritte aus den Zielkoordinaten, der Rundung und der X-Position pro Zeile. Er verknüpft die Bytepaare für Vorlauf und offenen Auftrag mit der jeweiligen Timer1-Ausführung. Die neue Vorlaufhöhe ist dabei ein beobachteter Eingang. Ihre Berechnung aus der Geschwindigkeit wird hier nicht unabhängig geprüft.

Jede steigende Flanke am E-Ausgang muss zum davor gesetzten Richtungspin und zur folgenden Reduktion des offenen Auftrags in Timer0 COMPA passen. Geprüft werden beide Flanken, Richtungsspeicher, die Freigabe zum Leeren und der jeweilige Restauftrag. Jede Hochphase dauert 31 Takte. Das kleinste Intervall von Anstieg zu Anstieg beträgt 2.553 Takte. Vor einem Schritt nach Richtungswechsel liegen mindestens 2.753 Takte, zwischen dem vorherigen Anstieg und einer Richtungsänderung mindestens 21.956. Zehn einzelne Verfälschungen je Spur werden abgewiesen, auch eine umgekehrte Freigabe bei M400.

Gezählt wird die Summe der Beträge der einzelnen Änderungen von Grundposition plus Vorlauf. Gegenläufige Änderungen im selben Timer1-Aufruf bleiben getrennt. Wird ein noch offener Schritt durch eine Gegenbuchung aufgehoben, gehen beide Änderungen in die Summe ein. Sie entspricht der Zahl aller E-Pulse plus zweimal der Zahl aufgehobener Schritte. Für die spätere Zuordnung zu X zählt die zeitliche Lage der Flanke, unabhängig von der Ursache der Anforderung.

## Messwerte

Jede Zelle nennt zuerst den ununterbrochenen Strom und dann den Strom mit 275 ms Pause vor N238. Das letzte Zeitmaß erfasst den längsten Weg von einer bestehenden Anforderung bis zu ihrer bedienenden Flanke nach dem ersten Schritt. Es schließt Wartezeiten auf einen weiteren Schritt bei entgegengesetzter Richtung ein.

| Bild | Summe der Beträge | E-Pulse beider Richtungen | Aufgehoben | Rückstand in Schritten | Längste spätere Wartezeit in Takten |
|---|---:|---:|---:|---|---:|
| #2995 | 946 / 982 | 910 / 936 | 18 / 23 | −2…2 / −2…2 | 35.998 / 39.293 |
| plain | 950 / 982 | 912 / 934 | 19 / 24 | −2…2 / −3…2 | 36.254 / 51.619 |
| lead | 946 / 982 | 910 / 936 | 18 / 23 | −2…2 / −2…2 | 35.925 / 40.086 |
| both | 952 / 984 | 914 / 936 | 19 / 24 | −2…3 / −3…3 | 36.358 / 51.717 |
| growth | 948 / 980 | 910 / 932 | 19 / 24 | −2…2 / −3…2 | 35.886 / 51.861 |
| xygrowth | 948 / 980 | 910 / 932 | 19 / 24 | −2…2 / −3…2 | 36.376 / 51.727 |

Die erste Anforderung bleibt bis zu 1.093.344 Takte offen. Hier gilt die [gesonderte Regel für den ersten Richtungsaufbau](solo_e_levels.md). Vom Beginn der tatsächlichen Bedienbarkeit bis zum Puls vergehen höchstens 5.398 Takte. Der größte Vorlauf beträgt 22. In halboffenen Fenstern von 640, 4.096 und 16.384 Takten beträgt die maximale Summe der Änderungsbeträge jeweils drei, bei 160.000 Takten zwölf für #2995 und `lead` sowie 13 für die vier übrigen Bilder.

Diese Maxima sind Beobachtungen für die zwölf vollständigen Eingaben. [Die Schranken aus #2995](solo_booking.md) werden mit den jeweiligen Buchungszeiten als Gegenprobe eingesetzt. Für ein anderes Programm muss die garantierte Bedienung erneut aus dessen Maschinencode folgen. Eine allgemeine Zusage für andere Ankünfte oder ein Hardwaretest steht aus.

## Wiederholung

Die [Referenzläufe und booking.json](solo_e_levels.md), [XY-Bilder](solo_primary.md#reproduktion), [Advance-Versuche](solo_lead.md#wiederholung) und [Nachschubvarianten](solo_growth.md#wiederholung) vorbereiten. Die Pfade `out` und `g` wie in den jeweiligen Anleitungen setzen. Für den lokalen Prüfaufbau die unveränderte Referenz mit dem [Gruppengenerator](solo_group_build.py) als `1 plain` bauen. Ihre HEX-Datei muss mit #2995 übereinstimmen. Das offizielle Verzeichnis `out/app` bleibt unverändert. Die vereinfachte XY-Rechnung heißt `plain`.

```sh
set -eu
python3 -B "$R/solo_group_build.py" "$CURRENT" "$CLI" "$g/xy/1a" 1 plain
for mode in 1a plain lead both growth xygrowth
do
    for ms in 0 275
    do
        b="$g/xy/$mode"
        ref="$b-$ms/wet.json"
        if test "$mode" = 1a
        then
            ref="$out/pause-$ms.json"
        fi
        dst="$g/xy/debt-$mode-$ms"
        pypy3 -B "$R/solo_feed_debt.py" "$ms" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$b" "$dst"
        python3 -B "$R/solo_feed_debt_check.py" "$out/booking.json" "$b" "$ref" "$dst/wet.json"
    done
done
```
