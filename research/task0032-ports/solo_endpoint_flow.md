# RF2000-X44 · Nachschub, Start und Abbruch auf #2995

Die Druckstromprüfung verwendet das AVR-Programm mit der M400-Korrektur. Alle Temperaturen, Schalter und Daten der Peripherie sind simuliert. X44 steht auf Auto. In den Namen der Fahrten bezeichnet die Zahl hinter `x` den X-Knoten des Profils in mm. Sie ist keine Steckernummer.

## Wiederholung

Die [Eingaben der M400-Prüfung](solo_endpoint.md#eingaben-und-wiederholung) einschließlich der beiden sauberen Quellbäume `FW` und `OBS`, der Zeitbasis und der vorbereiteten Dateien in `$out/app` weiterverwenden. Der Archivprüfer muss vorher mit dem Originalarchiv #2995 gelaufen sein. Python ab 3.11 unter Linux, Assertions aktiv. Die Phasenläufe verwenden CPython 3.12 und `fork`. Für die langen vollständigen Ströme und den Bootloader wurde PyPy 3.11 verwendet. Jeder Aufruf startet einen eigenen Prozess außerhalb der Quellbäume. Die Auswahl der neuen Phasen setzt [die Startmessung](solo_endpoint_boot.py) voraus.

```sh
set -eu
mkdir -p "$out/full"
python3 -B "$R/solo_endpoint_boot.py" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$out/app" "$ARDUINO" >"$out/boot.log"
stream="$R/solo_endpoint_stream.py"
for n in x8 x19 x19r x45 x47 x47r phase29 phase91 zero17 zero18 zero19 zero20 zero45 zero47 cold19 cold47 pid19 pid47 saved19 saved47
do
    python3 -B "$stream" three "$FW" "$OBS" "$NEW" "$SHA" "$out/app" "$n" >"$out/full/$n.log"
    python3 -B "$stream" audit "$n" "$out/full/$n.log"
done
for n in fixed batch hold drain
do
    python3 -B "$stream" supply "$FW" "$OBS" "$NEW" "$SHA" "$out/app" "$n" >"$out/$n.log"
    python3 -B "$stream" audit "$n" "$out/$n.log"
done
python3 -B "$R/solo_booking.py" "$CURRENT" "$ARDUINO" >"$out/booking.json"
python3 -B "$R/solo_endpoint_ledger.py" "$out/booking.json" "$out" >"$out/ledger.json"
for n in N106 N169
do
    python3 -B "$stream" three "$FW" "$OBS" "$NEW" "$SHA" "$out/app" "$n" >"$out/ci-$n.log"
    python3 -B "$stream" audit "$n" "$out/ci-$n.log"
done
for n in N138 phase29 x45
do
    python3 -B "$R/solo_endpoint_packets.py" "$n" "$FW" "$OBS" "$NEW" "$SHA" "$out/app" "$ARDUINO" >"$out/packet-$n.log"
    python3 -B "$R/solo_endpoint_packets.py" "$n" "$out/packet-$n.log"
done
python3 -B "$R/solo_endpoint_trip.py" "$FW" "$OBS" "$NEW" "$SHA" "$out/app" "$out/term.bin"
python3 -B "$R/solo_trip_restart.py" "$FW" "$NEW" "$BOOT" "$OBJDUMP" "$out/app" "$ARDUINO" "$out/term.bin"
```

## Start und Ausschalten

Die erste aktive COMPB-Anforderung liegt für beide gespeicherten Zustände bei 10.345.920 Takten. Timer0 startet bei 36.239. Beide lesen das interne EEPROM 2.845 Mal ohne Schreibzugriff. Im gespeicherten Erholungszustand ohne PID-Kalibrierung läuft Timer3 ab 10.330.604. X4 bleibt aus. Mit dem synthetischen Hotend-Profil läuft Timer3 ab 10.331.282. Die zwei daraus bestimmten q-Werte 15.552 und 14.784 werden als Zeitversätze in die vorbereiteten Druckläufe übernommen. Das überträgt weder die Heizberechtigung noch den vollständigen Startzustand. Die früheren q-Werte bleiben unveränderte Kontrollen.

Bei PWM-Ereignis 4.096 überlagern sich Überlauf von Timer3, ADC-Veröffentlichung und Empfang von `M104 S0`. Bei +128 endet das erste Byte vor Eintritt in den PWM-Dienst, bei +384 nach dem Schreiben von OCR0B. Für jeden Versatz von −64 bis +575 prüft der Lauf acht Lesungen und den Ausgang. Größtes Alter beim Lesen 985 Takte. Vom Ende des Zeilenumbruchs bis X4 aus höchstens 8.341 Takte oder 521,3125 µs. Das ist der beobachtete Wert dieser 640 Zweige. Er ändert keine allgemeine Abschaltfrist.

## Einzelne verschobene Pakete

Die Verzögerung beginnt bei einer freien Sendemöglichkeit mit ausreichendem Hostguthaben. Die vollständige Vorgeschichte vor der Verzweigung bleibt erhalten. Bei N106 kommt die schon zuvor betrachtete zusätzliche Verzögerung von 13.024 Takten vor dem Phasenversatz hinzu. Für N271 wird jeweils ein weiteres V2-Paket an den 256-Befehls-Strom angehängt. Die [Auswertung](solo_endpoint_packets.py) endet je Zweig nach der letzten der 22 Lesungen. Sie prüft keine spätere Zustellung an den Planer. Die Spalte Reserve verwendet die strikte Grenze 1.280 Takte.

| Paket und Start | Größtes Alter | Reserve | Versatz | Byte ab null | SHA-256 der Lesezeiten |
|---|---:|---:|---:|---:|---|
| N106 · x8 | 862 | 418 | 70 | 2.014 | `45aa0cbf04fee14fe5e134ded1025c72043cd736dfebb0fdf87db71f114f10c3` |
| N169 · x19 | 1.033 | 247 | 542 | 3.394 | `b3eefe55029b15348e61a35afa59c7da09ffc80aa7ac76d312f4d1d87e93fb5b` |
| N138 · zero17 | 1.070 | 210 | 320 | 2.706 | `88f6b251e8f06ca6107e9a91b7d505e3e0d2446e2164f08c386f5301b16ad2ee` |
| N271 · phase29 | 1.178 | 102 | 320 | 5.632 | `d251ea6a66e5640d3b0c29800668fe7aad18031c176720f2b432bf8b3b345781` |
| N271 · x45 | 1.090 | 190 | 320 | 5.632 | `51b83696adbb836c50ef25b982e56106fc8b8e032c2d5fa09238da4f95b13f95` |

Alle fünf Fenster wurden mit der unveränderten ELF aus #2995 gerechnet. Pro Fenster ergeben 640 Verschiebungen zu je 22 Bytes eine Folge von 14.080 Lesezeiten. Die Prüfsumme über diese Zeiten verwendet je vier Bytes in Little-Endian-Reihenfolge. Alle 70.400 Lesungen bestanden, alle 25 absichtlich geänderten Folgen wurden abgewiesen. Die Lesezeiten der ersten beiden Fenster stimmen auf dem lokalen Vorlauf und auf #2995 exakt überein. Aus der Anzahl der Phasen folgt keine Wahrscheinlichkeit.

## Vollständige Folgen und Extruder

Der [Abgleich](solo_endpoint_ledger.py) prüft 16 Referenzverläufe und vier neue Timerprojektionen. Jede Fahrt beginnt mit drei vorbereiteten Linien zu je 144 X-Schritten. Es folgen 256 binäre G1 mit F5880, 5.632 Empfangsbytes und 256 Bestätigungen. Geprüft werden der Verlauf ab N15, die Restbildung nach jeder einzelnen E-Differenz in binary32 und die Zuordnung zur ganzzahligen X-Schrittzahl. Alle 256 Linien jeder Folge werden einzeln mit der Sollgeometrie verglichen. Fünf Änderungen an Geometrie, Rest, Periodengrenze oder Advance-Gewinn müssen scheitern.

Alle 20 vollständigen Fahrten verwenden das offizielle ELF von #2995 und erreichen je 9.606 X-Schritte sowie 896 E-Schritte netto. In diesen 20 Folgen werden 5.120 G1 mit insgesamt 112.640 gelesenen Bytes bestätigt. Bei keinem dieser Verläufe wird die Schlange vor dem Ende leer. Die gesonderten Nachschubversuche sind in dieser Summe nicht enthalten. SHA-256 der gemeinsamen Auswertung `fd731a933b10e154b03031b63626f317579d9e62a7442a26b8719f6c39199aba` einschließlich der vier Nachschubkontrollen mit dem lokalen Vorlauf für `batch`. Bei einem komplett offiziellen Nachlauf ändert sich dessen ELF-Kennung.

| Beobachtung | Ergebnis über die 20 Fahrten |
|---|---:|
| Timer1-Aufrufe | 294.077 |
| Z-Flanken nach oben | 350 |
| PWM-Dienste / ADC-Veröffentlichungen / Timer3-Überläufe | 230.470 / 7.200 / 41 |
| Tatsächliches höchstes Alter beim Lesen | 986 Takte |
| Längste beobachtete Sperre | 661 Takte |
| Ablauf Timer0 bis Quittung | höchstens 945 Takte |
| Fälligkeit bis Fortschaltung OCR0B | höchstens 594 Takte |
| X-Mittel über N17 bis N269 | 30,539 bis 33,056 mm/s |
| Höchste Zahl ausstehender E-Schritte je Fahrt | 2 bis 3 |
| E-Impulse insgesamt je Fahrt / davon rückwärts | 910 bis 914 / 7 bis 9 |
| Tatsächliche E-Impulse mit Vorzeichen abzüglich Basisbuchungen | −2 bis +17 |
| Längste zusammenhängende Phase mit mindestens zwei ausstehenden E-Schritten gleichen Vorzeichens | 5.858 Takte |
| Längste unveränderte Forderung von genau einem Schritt | 1.083.691 Takte |

Der letzte Wert entspricht rund 67,73 ms. Er misst die Zeit bis zur nächsten Änderung der Forderung. Eine Änderung kann durch eine Buchung oder einen Puls entstehen. Dieser Wert ist keine Frist für einen einzelnen Puls. Die Zeitwerte in der Tabelle sind Maxima der beobachteten Verläufe.

Die Rechnung für nichtnegative Buchungen ohne ECMP verwendet die [verknüpfte Zeitrechnung](solo_booking.md), I = 36, den Vorhalt 0 bis 17 und einen zunächst ausgeglichenen Zustand. Die erste Linie braucht eine Periode von mindestens 1.072 Takten. Für die kurzen Linien setzt diese Rechnung mindestens 2.103 Takte voraus. Die geforderten Geometrien und Perioden wurden an den erzeugten Linien nachgeprüft. Der konservative Block kostet 6.666 Takte. Ab einem durchgehend bedienbaren Bedarf von mindestens zwei Schritten sind es bis zur ersten Bedienung höchstens 19.585 Takte. Für ausstehende Schritte ergibt sich das Intervall −17 bis +21. Nach einer letzten Entleerungsanforderung ohne neue Buchung beträgt die Frist bis zum letzten Puls 125.186 Takte. Zur Rechnung gehören die Annahmen an Wiederfreigaben, Vorlauf und unveränderte Eigentümerschaft. Bei einem einzelnen zurückgehaltenen Gegenschritt vor der Entleerungsanforderung folgt daraus keine Frist. Die separate Rechnung mit aktiver ECMP-Korrektur hat andere Grenzen.

## Schwankender Nachschub

Gemessen wird die Zeit zwischen der ersten steigenden X-Flanke in N17 und der letzten in N269. Die Vergleichsgruppe umfasst 7.710 Flanken, also 7.709 Abstände. Die Streuung ist der Variationskoeffizient der gleitenden X-Mittel über acht Linien. Die Lücke N237 → N238 ist der Abstand zwischen der letzten und der ersten steigenden Flanke dieser Linien. Zeiten in CPU-Takten.

| Rückmeldung und Pause | Kleinste Belegung bis N238 veröffentlicht | N237 → N238 | Gesamt | Davon programmierte Intervalle | X in mm/s | Streuung | E rückwärts |
|---|---:|---:|---:|---:|---:|---:|---:|
| Fester ACK-Verzug | 30 | 4.211 | 25.804.686 | 19.649.873 | 31,368 | 9,070 % | 8 |
| Gebündelte ACKs | 30 | 4.522 | 25.281.088 | 19.199.639 | 32,018 | 7,508 % | 7 |
| 200 ms zusätzlich | 4 | 5.943 | 26.235.796 | 20.165.936 | 30,853 | 12,685 % | 8 |
| 275 ms, dann weitere Pausen | 0 | 1.055.165 | 27.538.328 | 20.478.698 | 29,394 | 16,416 % | 14 |

Nur die letzte Folge leert die Bewegungsschlange vorzeitig, einmal nach N237 für 605.397 Takte. N238 beginnt bei null. Die weiteren Pausen betragen 4, 8, 20 und 15 ms. Alle vier Fälle erreichen die gleichen X- und Netto-E-Summen. Aus dem Paar mit und ohne Stillstand folgt kein allgemeiner zulässiger Pausenwert. Der lokale Vorlauf für gebündelte ACKs ist über [die identische Anwendung](solo_endpoint.md) und die vollständige offizielle x19-Fahrt mit denselben Kennzahlen gegengeprüft.

Im getrennten Zeitfenster vom Ende des 64. bis zum Ende des 192. Befehls prüft der Bericht die exklusive Verteilung. Für die gebündelte Rückmeldung entfallen 5.784.933 Takte auf Timer1, 3.868.267 auf G1, 1.508.988 auf weitere IRQ und 1.597.607 auf die übrige Vordergrundarbeit. Für den festen Verzug sind es 5.812.310, 3.864.692, 1.512.741 und 1.598.123. Verschachtelte Interrupts sind genau einmal erfasst. Diese Kosten dürfen nicht noch einmal zum Bewegungsfenster addiert werden.

## Abbruch und Wiederanlauf

Für die [Abbruchkontrolle](solo_endpoint_trip.py) wird allein das Statusbit DOR bei N169 gesetzt. Das sagt nichts über die Häufigkeit eines Verlusts. Ohne gesetztes Bit bleibt der Zustand normal. Mit dem Bit liest das Programm den Status bei 17.282.639, setzt den terminalen Zustand bei 17.353.097 und schaltet X4 bei 17.353.341 sowie den Bettausgang bei 17.353.453 ab. Der Verwerfungszustand folgt bei 17.353.730, die Rückkehr bei 17.354.799. Die 23 X-, zwei Z- und zwei E-Schritte in diesem Ausschnitt liegen vor dem terminalen Zustand.

Das 8.192-Byte-RAM-Abbild bei Rückkehr hat SHA-256 `385f35ddc926048c26de0a21d728e27bb891c737e42550a2a3534425920970e3`. Im Ring stehen noch 91 Bytes, die vier vollständigen Befehle N165 bis N168 sowie drei Bytes von N169. Elf veränderte Abbilder werden abgewiesen.

Der [Neustart](solo_trip_restart.py) erfolgt im Modell mit erhaltenem RAM und einer stillen Gegenstelle bis zur ersten Hauptschleife. Die Initialisierung leert die alten Daten, erkennt den Heizabbruch und sperrt die Befehlsausführung. Im ersten Zweig folgen 26 neue Bytes mit vier Bestätigungen. Im zweiten Zweig beginnt der Empfang schon 640 Takte nach Eintritt in die Schleife. 17 Bewegungsbefehle, ein Heizbefehl und drei Abfragen belegen zusammen genau 127 Bytes. Bei maximal 122 belegten Ringpositionen und einem größten Alter von 330 Takten beim Lesen werden alle 21 Befehle bestätigt. In beiden Zweigen bleiben Motor- und Heizimpulse sowie Befehlsausführung aus.

Das nächste Hochfahren aus dem ersten Zweig stimmt nach dem Löschen der einmaligen Markierung mit der Kontrolle überein. Alle vier Befehle werden zur gleichen Zeit ausgeführt. Die Heizflanken liegen bei 12.443.258 und 27.131.797. Diese Prüfung setzt einen frischen Sender voraus. Alte Bytes während des Bootloaders, fortgesetztes Senden über einen Reset hinweg und alle möglichen Unterbrechungszeitpunkte bleiben außerhalb des Nachweises.
