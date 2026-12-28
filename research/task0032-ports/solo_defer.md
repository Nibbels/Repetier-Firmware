# Solo X44 · Senden im Timer1 zurückstellen

**Die vollständige Sperre verhindert in allen vier Fahrten verschachtelte
Sendeinterrupts. Die längste gemessene Wartezeit bis zur Datenübergabe
steigt dabei von 766 auf 4.056 Takte.** Drei frühe Sendemöglichkeiten
senken die gesamte Leerlaufzeit, bei 200 ms Sendepause fällt die
Spitzenwartezeit jedoch noch höher aus. Keine der beiden Varianten wird
in das Druckprogramm übernommen.

## Welche Zeit gemessen wird

Der [Beobachter](solo_defer_run.py) protokolliert jeden Schreibzugriff auf
UCSR0B und UDR0 sowie Eintritt und Rückkehr von Timer1, RX und TX. Der
[Vergleich](solo_defer_check.py) prüft 16 Verläufe ab Bootloader bis
einschließlich M400 und M114. Je Fahrt zählen 5.734 empfangene Bytes und
2.413 Ausgaben. Für die Wartezeit muss der Vordergrund die Ausgabe
freigegeben haben und UDR0 muss leer sein. Die Uhr läuft während einer
vorübergehenden Timer1-Sperre weiter, bis der Dienst UDR0 beschreibt.
Für die Lücke auf der Leitung zählt nur der Teil nach Ende des vorigen
Rahmens. Pausen ohne freigegebene Ausgabe zählen nicht mit.

| Bild | Flash in Bytes | Verschachtelte TX je Fahrt | Längste TX-Wartezeit | Größte Lücke auf der Leitung | Späteste erste UDR0-Lesung |
|---|---:|---:|---:|---:|---:|
| Referenz | 247.996 | 807–859 | 766 | 126 | 948 |
| [double](solo_split.md) | 248.126 | 794–841 | 825 | 185 | 856 |
| defer | 248.012 | 0 | 4.056 | 3.416 | 910 |
| front | 248.040 | 191–221 | 4.315 | 3.675 | 1.243 |

Alle Zeiten in CPU-Takten bei 16 MHz. Die 1.243 Takte bei `front` liegen
37 Takte vor der Zwei-Byte-Grenze. Das ist der beobachtete Abstand in
diesen Simulationen. Eine allgemeine Zusicherung würde auch die
anderen Phasen und Eingabeverläufe benötigen.

| Bild | Mittlere X-Geschwindigkeit ohne Pause in mm/s | Bei 275 ms | Halte bei 275 ms | X-Abstand bei N238 in Takten |
|---|---:|---:|---:|---:|
| Referenz | 30,468 | 28,811 | 2 | 49.214 |
| double | 30,281 | 28,744 | 1 | 48.902 |
| defer | 30,291 | 28,828 | 1 | 48.890 |
| front | 30,312 | 28,785 | 1 | 48.895 |

Ohne Pause und mit 200 ms gibt es keinen inneren Halt. Bei 500 ms läuft die
Warteschlange in allen Varianten nach N237 leer. Die Gesamtsumme der
Lücken auf der Leitung beträgt ohne Pause 12.210, 12.811, 337.444 bzw.
227.822 Takte. Die Verlagerung der TX-Arbeit kann den weiteren Datenfluss
und das Erreichen der nächsten Warteschlangenentscheidung verändern.

## Wie die Sperre geprüft wird

Der [Generator](solo_defer_build.py) erzeugt aus 1b16d032 zwei getrennte
Bilder. `defer` löscht nach dem vorläufigen Timervergleich und vor der
ersten Öffnung nur UDRIE0. `front` erlaubt zuerst die drei bisherigen
Auswahlen und die Wiederprüfung des Extrudervergleichs. Dann sperrt es TX
und lässt für ein sichtbares RXC0 bis zu zwei weitere Öffnungen zu.
Beide stellen das gesicherte Register vor der erneuten Timer1-Freigabe
wieder her. Die Empfangsfreigabe bleibt unverändert.

Der [Maschinencodeprüfer](solo_defer_paths.py) überprüft 38.261 bzw. 38.273
Timer1-Zustände. Innerhalb der Sperre liegen 21.313 bzw. 21.311 potenziell
offene Kontexte nach Abzug der ersten Anweisung nach SEI. Die Sperre wird
auf allen Rückwegen aufgehoben. r28 trägt den alten Registerwert. Der
Lauf verfolgt die Sicherungen einschließlich der drei temporären Bytes
eines RCALL zum unmittelbar nächsten Befehl. Die drei Wiederherstellungen
erreichen den gespeicherten Wert bei geschlossenem Interruptstatus.
Die vier Gegenproben verändern Registeradresse, Löschmaske, Quellregister
oder eine Rückgabe aus dem Stack.

Für die übrigen zulässigen Vektoren prüft der Lauf 1.169 erreichbare
Befehle und bindet 21 indirekte Schreibstellen. Wie bisher werden intakte
Objekte, Indizes, Register und Stack vorausgesetzt. Insbesondere dürfen
indirekte Speicherzugriffe keine Steuerregister überschreiben. Der Nachweis
betrifft die Dauer der Sperre, keine allgemeine zeitliche Obergrenze für
Sendungen außerhalb des Timer1. Die früheren drei Öffnungen von `front`
sind separat zu bewerten.

Ein verworfener Vorversuch öffnete vor der normalen Dreierfolge bei
gesetztem UDRIE0 einmal zusätzlich. Die bestehende Prüfung
`pending_advance_gate` verlangt genau einen möglichen ersten Einstieg.
Die Variante besteht diese Bedingung nicht und ist aus dem Vergleich
ausgeschlossen. `releaseProof=False`.

## Wiederholung

Die [lokalen Eingaben](solo_margin.md#wiederholung) einschließlich
reference und booking.json sowie [double](solo_split.md#wiederholung)
verwenden. OBJDUMP als absoluten Pfad exportieren.

```sh
set -eu
export SOURCE_DATE_EPOCH=1798372800
export OBJDUMP
for v in defer front
do
    python3 -B "$R/solo_defer_build.py" "$CURRENT" "$CLI" "$g/$v" "$v"
    python3 -B "$R/solo_defer_paths.py" "$CURRENT" "$g/$v"
done
for v in reference double defer front
do
    pypy3 -B "$R/solo_defer_run.py" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$g/$v" "$g/$v-tx"
    python3 -B "$R/solo_defer_check.py" "$OBJDUMP" "$g/$v" "$g/$v-tx" "$g/booking.json"
done
```
