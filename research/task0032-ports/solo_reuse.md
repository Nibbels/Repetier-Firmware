# Solo · Queue-Entscheidung auf dem unveränderten Druckkern

Der [isolierte Versuch](solo_reuse_build.py) übernimmt aus den [kombinierten Varianten](solo_dispatch.md) nur die erneute Verwendung der Brems- und Pausenentscheidung innerhalb derselben Interruptsperre. Ausgangspunkt ist RF2000-X44 aus #2995. `reuse` ändert ausschließlich HAL.cpp. `reuseinline` setzt zusätzlich `always_inline` bei `stopBraking()` in PrintJob.h. Dieser Zusatz wirkt an allen Aufrufstellen.

Beide Bilder bestehen die 65.536 Hostvergleiche und die zwei Gegenproben. Die unveränderte bedingte IRQ-Inventur besteht mit 38.334 und 38.197 Zuständen. Die Programme benötigen gegenüber 247.996 Byte jeweils acht und 98 Byte zusätzlich. Alle drei belegen 5.594 Byte statisches SRAM einschließlich fünf Byte in `.noinit`.

## Lange Fahrt

Der [Prüfer](solo_reuse_check.py) verwendet dieselben 10.190 X-Abstände im Inneren der [80-mm-Fahrt](solo_group_long.md). Die ersten drei Messwerte gelten für die [20-mm-Fahrten](solo_group_run.md) ohne E, mit E und auf zwei G1 verteilt mit E. Der Sollwert ist 98 mm/s.

| Bild | 20 mm in mm/s | 80 mm in mm/s | Timer1 bis X steigt | Timer1 nach X-Anstieg | Takte außerhalb der IRQ | Gesamtdauer in Takten |
|---|---:|---:|---:|---:|---:|---:|
| #2995 | 64,38 / 58,45 / 58,44 | 58,457 | 6.110.968 | 6.516.294 | 3.929.238 | 18.303.268 |
| reuse | 65,830 / 59,346 / 59,369 | 59,407 | 5.846.028 | 6.516.294 | 3.925.241 | 18.010.763 |
| reuseinline | 66,619 / 59,801 / 59,783 | 59,786 | 5.703.368 | 6.373.634 | 4.105.373 | 17.896.525 |

Bei `reuse` spart Timer1 genau 26 eigene Takte pro Abstand. Trotz der verkürzten Laufzeit bleiben außerhalb der Interrupts insgesamt 3.997 Takte weniger. Bei `reuseinline` entfallen 40 Takte bis zur X-Flanke und 14 auf dem Rückweg. Außerhalb der Interrupts bleiben im gesamten Ausschnitt 176.135 Takte mehr als in der Referenz.

## Kurze Bewegungen

Die Paare stehen für durchgängigen Nachschub und für eine Pause von 275 ms vor N238. Je Fahrt werden 256 G1 ausgewertet. Das Tempo bezieht sich auf 7.709 X-Abstände, die Streuung auf 245 überlappende Fenster von je acht Zeilen. Die E-Wartezeit zählt ab dem zweiten ausgegebenen Schritt. Der Vergleich verwendet die [Referenzwerte aus #2995](solo_due.md#kurze-linien).

| Bild | X in mm/s | Streuung in % | Rückpulse | Größte E-Wartezeit in Takten | Minimale Belegung bis N238 |
|---|---:|---:|---:|---:|---:|
| #2995 | 30,468 / 28,811 | 11,9588 / 16,9367 | 7 / 20 | 35.998 / 39.293 | 39 / 2 |
| reuse | 30,909 / 29,132 | 12,6814 / 17,7210 | 8 / 20 | 36.520 / 39.215 | 39 / 1 |
| reuseinline | 31,122 / 29,317 | 12,7135 / 17,8141 | 8 / 20 | 36.384 / 39.243 | 39 / 1 |

## Der zusätzliche Rückpuls in N45

Der [Vergleich der E-Buchungen](solo_reuse_edges.py) zählt die X-Anstiege ab N15 einschließlich der ersten 1.402 Schritte in negativer Richtung. In der Referenz sinkt der Vorhalt bei X-Zähler 2.271 und 2.284 jeweils um eins. Die Grundbuchungen bei 2.276 und 2.286 gleichen den Saldo jeweils aus. Die physische E-Position bleibt bei 122 Schritten.

Bei `reuse` kommt zuerst die Grundbuchung bei 2.276. **121 Takte vor dem nächsten X-Anstieg** steigt E auf 123. Der Vorhalt sinkt anschließend bei 2.277 und 2.286 von 18 auf 17 und weiter auf 16. Der offene Saldo erreicht −2 und der E-Timer schaltet auf Rücklauf. Die nächste Grundbuchung reduziert den Rückstand auf einen Schritt. Der Rückpuls folgt 2.808 Takte nach dem Richtungswechsel, 332 Takte nach X-Anstieg 2.287, der ersten X-Flanke von N45.

Bei `reuseinline` entsteht derselbe Vorwärts- und Rückpuls. Der erste Abbau des Vorhalts liegt hier bei 2.279. Der Vorwärtspuls kommt 129 Takte vor X-Anstieg 2.277 und der Rückpuls 567 Takte nach X-Anstieg 2.287. Dazwischen liegt derselbe Richtungswechsel, diesmal 3.024 Takte vor dem Rückpuls.

Beide Varianten zeigen diese Abfolge mit und ohne Sendepause. Ohne Pause kommen am Ende wie zuvor sieben Rückpulse hinzu. Mit Pause entfällt dafür der Rückpuls ab Position 789 in N238. Die gleiche Summe von 20 Rückpulsen verdeckt damit den zusätzlichen Richtungswechsel in der frühen Druckphase. Da beide Varianten zusätzlich die Streuung erhöhen und bei der Pause einen weiteren Platz der Queue-Reserve verbrauchen, bleibt der Versuch außerhalb des Druckkerns.

## Wiederholung

Die [Eingaben des kombinierten Tests](solo_dispatch.md#wiederholung) verwenden. Zusätzlich bezeichnet `LONG` das Verzeichnis der [80-mm-Fahrt 1a](solo_group_long.md#reproduktion), `DEBT` den Ordner mit den [beiden Referenzläufen debt-1a-0 und debt-1a-275](solo_feed_debt.md#wiederholung). Die [sechs Fahrten je Bild](solo_reuse_run.py) bleiben lokale Simulationen. Es gibt keine Freigabe und keinen Nachweis für das vollständige Zeitbudget.

```sh
set -eu
for name in reuse reuseinline
do
    b="$out/$name"
    python3 -B "$R/solo_reuse_build.py" "$CURRENT" "$CLI" "$b" "$name"
    python3 -B "$R/solo_dispatch_host.py" "$CURRENT/Repetier" "$b/source/Repetier"
    python3 -B "$R/solo_reuse_check.py" --inventory "$CHECKER" "$b"
    pypy3 -B "$R/solo_reuse_run.py" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$b" "$b-run"
    python3 -B "$R/solo_reuse_check.py" "$OBJDUMP" "$b" "$b-run" "$BOOKING" "$LONG"
done
python3 -B "$R/solo_reuse_edges.py" "$BOOKING" "$DEBT" "$out/reuse-run" "$out/reuseinline-run"
```
