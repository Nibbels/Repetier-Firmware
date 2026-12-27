# Solo · Perioden, Zweierschritte und die Geschwindigkeit der nächsten Linie

**Für eine Übernahme reicht keine der fünf Varianten.** Die Periodenprüfung spart auf der langen Geraden 56 Takte pro Schritt. Der Zweierschritt mit vorgezogenem Termin ist zwar der schnellste, beansprucht aber wieder mehr Timer1-Zeit als die ursprüngliche Referenz. Die kleinste gemessene Eigenzeit zweier aufeinanderfolgender Abstände liegt selbst dort über dem Soll von 2.144 Takten.

## Vergleichsbilder

Die [ersten beiden Varianten](solo_cruise_host.md) verwenden eine ein Byte große Phasenangabe. `triple` enthält zusätzlich die vereinfachte XY-Rechnung und den verkürzten Advance-Pfad. Für alle drei [weiteren Bilder](solo_pair_build.py) bleiben diese drei Änderungen erhalten. `early` verwendet den früheren Vergleichstermin der [Serie b](solo_group_run.md), `pair` die innere Wiederholung der Serie a und `pairlead` beide Vorziehungen der Serie b mit innerer Wiederholung. Vorziehen betrifft hier die Planung der nächsten X-Flanke. Bei der Extrusion bleibt der Algorithmus von `triple` aktiv. Die zusätzliche Gruppierung gilt nur im untersuchten X-Pfad unter den Bedingungen des Gruppengenerators.

| Lokales Bild | Roh-Flash in Byte | HEX SHA-256 |
|---|---:|---|
| early | 248.090 | `70c66dbd908a0bc314d4e283a98a64a063d0d15d25ede0477a4775e68bbd1306` |
| pair | 248.534 | `3105d6e5c972aae5aa01140e8c8bd7d2d08415d24eb0d9ab745ca195a2d3f757` |
| pairlead | 248.638 | `5d8251266348b5e724948be10106e10458f69e69e1096f5e7867483ba5c10c98` |

In allen drei Bildern ergeben 680 Byte .data, 4.909 Byte .bss und 5 Byte .noinit zusammen 5.594 Byte statisches SRAM. Die reguläre Timer1-Inventur hat bereits die beiden ersten Bilder zurückgewiesen. Für keines der fünf Bilder liegt eine abgeschlossene IRQ-Prüfung vor. Alle Messungen sind lokale AVR-Simulationen.

## 20 und 80 mm bei F5880

Die drei 20-mm-Fahrten pro Variante verwenden [dieselben Profile](solo_group_run.md) wie die Referenz. Die Geschwindigkeit bezieht sich auf 2.070 X-Abstände im Inneren, die Mindestreserve auf die Abweichung vom berechneten Sollabstand über die ganze ungeteilte E-Fahrt. In allen zehn 20-mm-Fahrten mit E entstehen netto 224 Schritte mit maximal 21 Schritten Vorhalt. Für jede Variante wurde auch der geteilte Auftrag über zwei G1 geprüft.

| Bild | Ohne E in mm/s | Mit E in mm/s | Geteilt mit E in mm/s | Mindestreserve mit E in Takten |
|---|---:|---:|---:|---:|
| cruise | 64,450 | 58,540 | 58,502 | 619 |
| triple | 66,493 | 59,778 | 59,714 | 582 |
| early | 81,594 | 71,741 | 71,674 | 262 |
| pair | 71,003 | 62,998 | 62,978 | 369 |
| pairlead | 80,600 | 73,363 | 73,152 | 172 |

Auf [80 mm mit E](solo_group_long.md) liegen zwischen den beiden Messpunkten jeweils 10.190 X-Abstände. Das Soll beträgt 10.923.680 Takte. Der Mehrbedarf bezieht sich nur auf Timer1, ohne verschachtelte Dienste. Außerhalb aller Interrupts laufen neben dem Parser auch die anderen Aufgaben des Hauptprogramms.

| Bild | mm/s | Gesamttakte | Timer1 eigen | Timer1 über Soll | Außerhalb aller IRQ |
|---|---:|---:|---:|---:|---:|
| #2995 | 58,457 | 18.303.268 | 12.627.262 | 1.703.582 | 21,47 % |
| cruise | 58,480 | 18.296.038 | 12.056.622 | 1.132.942 | 24,56 % |
| triple | 59,742 | 17.909.751 | 11.455.412 | 531.732 | 26,46 % |
| early | 71,838 | 14.893.972 | 11.812.470 | 888.790 | 10,79 % |
| pair | 62,980 | 16.988.961 | 13.976.062 | 3.052.382 | 8,07 % |
| pairlead | 73,411 | 14.574.880 | 12.634.984 | 1.711.304 | 3,37 % |

`cruise` spart gegenüber der Referenz 570.640 Timer1-Takte, davon kommen nur 7.230 in der Fahrzeit an. Auch gegenüber [`both`](solo_lead.md) spart `triple` genau 570.640 Timer1-Takte. Die niedrigste Eigenzeit eines Abstands beträgt 1.173, 1.114 und 1.149 Takte für `cruise`, `triple` und `early`. Die beiden Paarvarianten haben im Ausschnitt je 5.095 Abstände innerhalb und zwischen Aufrufen. Über alle gleitenden Zweierfenster betragen die kleinsten Eigenzeiten 2.231 und 2.154 Takte. Diese Fenster können Teile mehrerer Aufrufe enthalten. Die Werte sind Beobachtungen auf diesen Wegen und keine allgemeinen Laufzeitgrenzen.

Gegenüber `early` gewinnt `pairlead` 319.092 Takte Fahrzeit, während die Zeit außerhalb aller Interrupts von 1.606.418 auf 490.458 Takte fällt. Beide erreichen X = 13.623 und netto E = 896. Alle fünf langen Läufe enden mit abgeschlossener Bewegung ohne Ablauf der Fortschrittsfrist. Bei `early` folgt bei Takt 138.479.879 ein weiterer Timer5-Schreibzugriff nach dem letzten X-Schritt und nach M114. Die frühere Auswertung setzte den letzten Zugriff vor dem letzten Schritt voraus. Der neue Prüfer kontrolliert den zusätzlichen Zugriff getrennt bis über die Bewegungsgrenze. Dabei ist die Heizfreigabemaske null und die Reserve bis zur Schutzgrenze beträgt 1.699.577 Takte. Alle früheren Verlängerungen bleiben im ursprünglichen Test.

## 256 kurze Bewegungen

Die [vollständige Folge](solo_endpoint_print.md) enthält den Rückweg von X9,4 auf X0,2 und anschließend 255 weitere G1. Jede der 14 Fahrten liefert alle 5.734 Bytes und endet mit X = 7.802, Y = 0, Z = 254, E netto = 896. Je Tabellenfeld steht zuerst die Fahrt ohne Pause, danach die mit 275 ms vor N238. Das Vergleichsfenster für die Geschwindigkeit umfasst 7.709 Abstände. Die Streuung ist der Variationskoeffizient der 245 Geschwindigkeiten über je acht Linien. Der X-Abstand ist der Abstand zwischen N237 und N238.

| Bild | Geschwindigkeit in mm/s | Streuung in % | Rückpulse E | X-Abstand in Takten |
|---|---:|---:|---:|---:|
| #2995 | 30,468 / 28,811 | 11,9588 / 16,9367 | 7 / 20 | 4.170 / 49.214 |
| cruise | 30,700 / 29,087 | 11,1183 / 16,0969 | 7 / 15 | 4.209 / 49.048 |
| triple | 31,404 / 29,514 | 12,4129 / 17,7739 | 8 / 19 | 4.098 / 48.929 |
| early | 31,015 / 29,248 | 12,4133 / 17,4779 | 7 / 19 | 4.099 / 49.102 |
| pair | 30,033 / 28,540 | 11,8394 / 16,2773 | 8 / 16 | 4.268 / 49.290 |
| pairlead | 29,945 / 28,547 | 13,6104 / 17,3773 | 8 / 11 | 4.771 / 7.099 |

Die schnellste lange Fahrt ist hier ohne Pause die langsamste. Bei 275 ms hält `pairlead` bis zur Veröffentlichung noch drei Plätze. Der kurze Übergang ist ein Einzelfall. [Die verschobenen Startzeiten](solo_join_sweep.md) zeigen bereits auf der unveränderten Referenz, wie empfindlich dieser Übergang auf die Ausführungsphase reagiert.

## Unabhängige Kontrolle der Raten

Der [Beobachter](solo_rate_run.py) liest die Parameter beim Eintritt in `prepareCheckedMove`, die Schreibvorgänge am Ratenschätzer und `vMax` beim Einreihen des noch nicht verbrauchten Auftrags. Er ordnet für die SRAM-Prüfung nur das neue Phasenbyte dem alten Ein-Byte-Zustand zu. Die beiden verschiebbaren Beobachtungspunkte für Bewegungsfreigabe und Empfangsverlust werden aus den Symbolen gelesen. Die pauschale letzte Debug-Ausgabe von `solo_route` ist bei verschobenen Adressen dafür ungeeignet.

Der [Prüfer](solo_rate_check.py) verlangt die bekannten HEX- und Textwerte, die Anweisungen zur Belegungsänderung und für jedes Bild eine Prüfsumme über alle zugehörigen Ergebnisdateien. Er berechnet für jede der 3.584 Zeilen die Grenze aus der gerundeten Schrittgeometrie, 98 mm/s, dem übergebenen Pufferstand und dem Schätzwert. Dafür verwendet er rationale Zahlen. Die Zeitwerte der Schätzfenster sind gemessen. Alle ausgewerteten Fenster enden nach sieben Intervallen und 213 oder 214 Schritten. Die Aktualisierungen werden aus dem Zeitabstand und der Wegdifferenz nachgerechnet. Die Prüfung umfasst diesen Zweig des Filters. Bei Einträgen mit Wiederholung wird die berechnete Rate mit der des Vorgängers verglichen. Sie bilden keinen eigenen veröffentlichten Platz. Sieben Einzeländerungen je Fahrt an Eingängen, Rate, Zeitfenster und Schreibvorgängen müssen scheitern.

Auf #2995 regelt vor N238 derselbe Schätzwert von 5.405 Schritten/s alle vier Fälle. Der Pufferstand bei der Vorbereitung, die davon abhängige Zeitvorgabe und die spätere Schätzung erklären unterschiedliche Geschwindigkeiten.

| Pause | Übergebene Plätze N238 | N238 | N239 | N240 | Neue Schätzung nach N240 |
|---|---:|---:|---:|---:|---:|
| 0 ms | 39 | 6.080 | 6.080 | 6.080 | 5.405 |
| 200 ms | 14 | 5.405 | 5.405 | 5.405 | 4.306 |
| 275 ms | 3 | 2.533 | 2.455 | 2.533 | 4.239 |
| 500 ms | 4 Warteplätze | 3.037 | 2.947 | 3.503 | 4.160 |

Die Geschwindigkeiten sind geplante Obergrenzen in Primärschritten/s. Bei 275 ms gilt die Absenkung für geringe Belegung bereits bei N238. Erst nach der Vorbereitung von N240 wird das laufende Messfenster ausgewertet. Das ist getrennt von der [späteren Prüfung auf eine durchgehende Verbindung](solo_queue_reserve.md).

## Prozessorzeit im kurzen Druck

Die zwei [Berechnungen der gleitenden Zeitfenster](solo_joint_cpu.md) prüfen die ganzzahligen Startzeitpunkte von N15 bis M114. Für beide Pausen ergeben sich je Bild die folgenden Minima außerhalb der Interrupts. In 640 und 4.096 Takten liegt das Minimum jeweils bei null. Die beiden rechten Spalten nennen die Maxima aus beiden Fahrten. Alle Angaben sind Takte.

| Bild | In 16.384 | In 160.000 | RX-Alter | Timer0-Überlauf bis Annahme |
|---|---:|---:|---:|---:|
| #2995 | 247 | 6.775 | 948 | 1.013 |
| cruise | 468 | 6.359 | 898 | 911 |
| triple | 332 | 6.089 | 861 | 779 |
| early | 495 | 6.395 | 961 | 802 |
| pair | 313 | 5.509 | 783 | 905 |
| pairlead | 316 | 5.321 | 854 | 915 |

Bei `cruise` wächst die kleinste Restzeit im kurzen Fenster und sinkt im langen. Ein Vergleich allein über den Mittelwert würde diesen Unterschied nicht zeigen. Die maximalen Lesealter und Überlaufzeiten sind nur für die genannten Verläufe belegt.

## Wiederholung

Die [Eingaben der Gruppentests](solo_group_run.md#wiederholung) und die [beiden Phasenbilder](solo_cruise_host.md#wiederholung) mit denselben Variablen vorbereiten. `g` zeigt auf das Arbeitsverzeichnis der Phasenbilder und `CURRENT` auf den unveränderten Stand `1b16d032`. Python mit NumPy und PyPy mit aktiven Assertions verwenden. Die Zielverzeichnisse müssen neu sein. Die Referenzfahrt benutzt vier Pausen, jede Variante zwei. Pro Variante kommen die drei 20-mm-Läufe und eine 80-mm-Fahrt hinzu.

```sh
set -eu
run_solo_rate() {
    pypy3 -B "$R/solo_rate_run.py" "$1" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$2" "$3"
}
python3 -B "$R/solo_group_build.py" "$CURRENT" "$CLI" "$g/reference" 1 plain
run_solo_rate full "$g/reference" "$g/reference-full"
python3 -B "$R/solo_rate_check.py" 1a "$OBJDUMP" "$g/reference" "$g/reference-full"
for name in cruise triple
do
    for route in feed ramp long
    do
        run_solo_rate "$route" "$g/$name" "$g/$name-$route"
    done
    python3 -B "$R/solo_rate_check.py" "$name" "$OBJDUMP" "$g/$name" "$g/$name-feed" "$g/$name-ramp" "$g/$name-long"
done
for name in early pair pairlead
do
    python3 -B "$R/solo_pair_build.py" "$CURRENT" "$CLI" "$g/$name" "$name"
    run_solo_rate suite "$g/$name" "$g/$name-suite"
    python3 -B "$R/solo_rate_check.py" "$name" "$OBJDUMP" "$g/$name" "$g/$name-suite"
done
```
