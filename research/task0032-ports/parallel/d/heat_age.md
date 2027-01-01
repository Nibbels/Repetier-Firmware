# Vom Temperaturtick bis zur erneuten Heizfreigabe

**Bei höchstens 64 COMPB je Charge reicht es für die Wiederverwendung
des Kanals, die Probe bis +819.199 zu reservieren.** Das lässt für
den nächsten Reglerdurchgang eine neue Veröffentlichung zu, selbst
wenn dieser sofort beginnt. Für die Altersprüfung nach dem Lesen
bleiben mindestens 547.590 CPU-Takte. Die späteste Erneuerung aller
bestehenden Heizfreigaben und der Timer5-Fortschrittsfreigabe liegt bei
+1.597.184. Diese drei Bedingungen sind gemeinsam hinreichend für
die hier geprüften zeitlichen Teilfragen.

RF2000-X44 Solo, 16 MHz, [f37aed6b, Arduino #3006 und Native #1442](x_pair.md#abschluss-auf-f37aed6b).
Zeitnull für die mit + bezeichneten Werte ist das **sichtbare
COMPB-Flag im Timer0**, dessen Dienst den Temperaturtick setzt.
Die Zahlen begrenzen zulässige verstrichene Zeit einschließlich
Unterbrechungen. Ob ein bestimmter Vordergrundlauf sie einhält,
muss A aus derselben Fahrt ermitteln.

## Voraussetzungen

* Gültiger Vorlauf mit normalen Uhren, vollständiger Register- und
  Speicherzuordnung, fristgerechtem B im 4.096er-Raster, intaktem
  Stack und ohne verlorenen Timer0-Überlauf. [Timerrechnung](solo6.md)
  ab 16 einschließlich aller positiven Reste. Höchstens 3.834 zur
  Auswahl von B, höchstens 992 ab Auswahl bis RETI, davon ohne
  ADC-Veröffentlichung höchstens 632. Nur Timer1 ist verschachtelbar.
* Warmer Einzelwandler mit Ergebnis spätestens 14 × 128 Takte nach
  jedem Neustart, keine fremden Zugriffe. Eingeschwungene Folge
  aus drei Kanälen mit 32 gültigen Übernahmen je Charge. Gültige
  Timer3-Zuordnung einschließlich der Überlaufgeschichte und des
  Stempels zum Beginn jeder betrachteten Charge. Keine Unterbrechung
  der Kontinuität, kein verworfener Stempel, keine Messung am Anschlag.
* Genau eine reguläre Servicefolge je Temperaturtick und höchstens
  eine Reservierung je geregeltem Kanal darin. Erste Berechtigung und
  erste unbenutzte Probe gegeben. Alte Reservierungen werden vollständig
  freigegeben. Keine parallele Autokalibrierung, keine konkurrierende
  Entnahme, kein Fehler, Widerruf, Kanalwechsel oder fremdes Löschen
  des Ticks. Programme und Daten des Reglers sind gültig. Für eine
  positive Freigabe müssen alle übrigen Prüfungen erfolgreich sein.
* Bei einem Prüfpunkt vor Beginn des betrachteten Fensters ist die
  Vorgeschichte gesondert vorzulegen. Ein Tick darf zuvor weder
  übersprungen noch doppelt ausgewertet worden sein. Das gilt
  besonders für den Übergang vom Start in den ersten Regelbetrieb.

## Messstellen und Laufzeiten

[Der Bildprüfer](heat_age_linked.py) vergleicht die ausgewählten
Befehle und die im B-Graphen erreichten Instruktionen mit jedem ELF.
Er rechnet auf beiden Bildern über je 17.013 Zustände ohne
Einschränkung der Timer3-Quittierungen bis zum jeweiligen Befehl
einschließlich seiner Laufzeit. Ab der Auswahl sind zehn Takte für
den Eintritt enthalten. Der Graph kann unverträgliche Zweige enthalten.

| Ereignis | Byteadresse | Höchstens ab B-Auswahl |
|---|---|---:|
| Timer3 aktiv und Vergleich abgelaufen, beide Ausgänge low | 0x2b3d2 nach Aufruf bei 0x2b75c | 95 |
| OCR0B geschrieben | 0x2b764 | 111 |
| Timer5 abgelaufen, beide Ausgänge low im Heizrahmen | 0x2b3d2 nach Aufruf bei 0x2b7ae | 241 |
| Temperaturtick gesetzt | 0x2bb5c | 447 |
| ADCSRA neu gestartet | 0x2b9b6 | 1.118 |

Die 111 ersetzen nicht den gemeinsamen Zuschlag 112, der zur
3.834er-Rechnung gehört. Für den ADC-Neustart gelten zusätzlich
die engeren Gesamtzeiten des zugehörigen B. Die gemeinsame
Auswahlgrenze gilt ebenfalls für die übrigen drei Zeilen der
Timerrechnung mit jeweils eigener Vorgeschichte. Auch in der
breitesten B-Klasse gilt 3.834 + 1.402 + 1.792 < 8.192. Die
Zeitgrenzen dieser Seite bleiben damit gleich. Lediglich für
die Auswertung von B-Auswahlabständen sind die unten getrennt
genannten Dienstpreise zu beachten.

Ab dem Flag wird der
Tick spätestens nach 3.834 + 447 = **4.281** gesetzt. Wer die Zeit
erst am Ende dieses STS startet, zieht konservativ 4.281 von den
Fristen ab Flag ab. Das Abholen prüft die Stelle 0xe828. Bei
gesetztem Tick folgt bei 0xe830 die Löschung und bei 0xe834 der
Aufruf von `Extruder::manageTemperatures`. Ein neuer Tick zwischen
Lesen und Löschen wäre eine Zusammenfassung. Die unten geforderte
Abwicklung vor dem nächsten Flag schließt diese Überlappung für
erfolgreiche Durchgänge aus.

## Zahl der B pro Charge

3.834 + 992 + 1.792 < 8.192. Nach jeder erfolgreichen Übernahme
liegt spätestens beim übernächsten B ein neues Ergebnis vor. Für
jede Charge gilt damit N ≤ 64. Der ADC-Test liegt bei 0x2b88e,
die 32er-Schwelle bei 0x2b8b4 und die Position wechselt bei 0x2b986.
Im veröffentlichenden B stehen die Timer3-Abfrage vor dem Neubeginn
der Charge und die `millis`-Abfrage bei 0x2b94e vor dem ADC-Neustart.

[Der Prüfer](heat_age.py) kann N für ganze Abschnitte einer Spur
aus den Auswahlzeiten einschränken. Zwei aufeinanderfolgende
Auswahlen im Abstand von mindestens **2.785** nach Veröffentlichung
bzw. **2.425** nach normaler Übernahme reichen für eine fertige
Wandlung. Das gilt bei den genannten 992 und 632. Für die
breitere Rechnung genügen **2.911** und **2.483** aus der geprüften
Neustartgrenze 1.118 und den 690 Takten ohne Veröffentlichung.
Gleichstand mit dem möglichen Wandlungsende zählt als ungewiss. Bei kleinerem Abstand
rechnet der Prüfer mit zwei B bis zum nächsten Erfolg. Für jeden
denkbaren Anfang i ist der späteste Folgeindex also i+1 oder i+2.
Diese Funktion fällt nie, denn der nächste Start i+1 liefert
mindestens i+2. Ihre Verkettung über eine Veröffentlichung und
31 gewöhnliche Übernahmen begrenzt die nächste Veröffentlichung
auch dann, wenn manche Übernahmen früher als angenommen erfolgen.

Für die optionale Eingabe ist eine lückenlose Liste der verstrichenen
CPU-Takte vom jeweiligen **sichtbaren Flag bis zur Auswahl** nötig.
Die letzte sicher auswertbare Anfangsposition braucht 64 folgende
Auswahlen. Die Liste selbst belegt weder Auslassungsfreiheit noch
die Programmherkunft. Das ermittelte N darf nur für Chargen mit
vollständig erfasstem Anfang und Nachlauf verwendet werden.

## Neue Probe bis zum Folgetick

Der Tickzähler steigt je B und wird bei 391 zurückgesetzt. Nennt man
den aktuellen Taktgeber B₀, ist B₃₉₁ der nächste. Eine Veröffentlichung
in B₃₉₁ steht beim nachfolgenden Lesen schon zur Verfügung, denn der
gesamte B läuft gesperrt. Der letzte jetzt reservierbare Messwert
darf daher aus B mit Index höchstens 391 − 3N stammen. Das genügt
für alle drei Kanäle. Der einfache Termin vor dem nächsten Flag
lautet **(392 − 3N) × 4.096 − 1**. Er begrenzt den Zeitpunkt der
gesperrten Lesung. Ein rechtzeitig beendeter positiver Heizaufruf
belegt ihn ebenfalls. Ein Takt mehr hebt die einfache Indexgrenze auf.
Daraus folgt keine tatsächlich doppelt benutzte Probe.

## Altersprüfung und Fortschritt

Die Altersrechnung kann bei der gesperrten Lesung beginnen oder
schon beim Eintritt in den Regler mit der dort jeweils jüngsten
abgeschlossenen Charge. Eine danach veröffentlichte gültige Charge
ist nur jünger. Sei p der B-Index ihrer Veröffentlichung am gewählten
Schnitt. Der Chargenstempel stammt frühestens vom Flag p−N. Der
Vordergrund muss vor der Auswahl der nächsten Veröffentlichung
dieses Kanals liegen, spätestens bei Flag p+3N plus 3.834.
Andernfalls sieht er bereits den nächsten Wert. Gegenüber
[der früheren Rechnung](adc_start.md) entfällt damit das gesamte
letzte B-Endstück. Das Stempelalter beträgt höchstens 4N × 4.096
+ 3.834. Bei beliebiger /256-Phase passen einschließlich der
Altersprüfung genau 6.250 × 256 Takte in die inklusive Grenze.

Die separate Millisekundenprüfung betrifft den jüngeren
Veröffentlichungszeitpunkt. Für D Takte bis zur Prüfung zählen
höchstens 1 + ⌈D / 16.384⌉ Überläufe einschließlich eines vorher
wartenden. Bei m Überläufen genügen ⌈128m / 125⌉ ms mit beliebigem
Anfangsrest. Die 100-ms-Grenze bleibt unter den obigen Bedingungen
gewahrt, wenn die Millisekundenprüfung spätestens beim Verbrauch
stattfindet.

| N höchstens | Letzte Lesung ab Flag | Stempelalter bei Lesung | Verbleibend bis Verbrauch | Alter ab Veröffentlichung in ms, höchstens |
|---|---:|---:|---:|---:|
| 32 | 1.212.415 | 528.122 | 1.071.878 | 94 |
| 33 | 1.200.127 | 544.506 | 1.055.494 | 94 |
| 48 | 1.015.807 | 790.266 | 809.734 | 90 |
| 63 | 831.487 | 1.036.026 | 563.974 | 85 |
| 64 | 819.199 | 1.052.410 | 547.590 | 85 |

Timer3 und Timer5 arbeiten mit 12.500 Ticks und verlangen **mehr
als vier** Restticks. Daher genügen höchstens 12.495 × 256 =
3.198.720 Takte von der alten Zeitprobe bis einschließlich aller
relevanten Erneuerungsschritte. Die alte Zeitprobe liegt frühestens
am vorherigen Tickflag. Ein Tickabstand von 391 × 4.096 = 1.601.536
lässt +1.597.184 bis zur vollständigen Erneuerung. Die alte Frist
muss bis zum wirksamen Neuschreiben eingehalten werden. Auch die
internen Schreib- und Rückprüfungen müssen gültig bleiben. Ein
früher ausgeschalteter Kanal braucht keine positive Erneuerung.
Sofern die Schritte des Durchgangs bis dahin abgeschlossen sind,
liegt der Verbrauch des Ticks auch strikt vor dem nächsten Tick.

## Vorherige Beobachtung für SenseOffset

`TemperatureController::sampleForControl` prüft zusätzlich die
**vorige** konvertierte Extruderbeobachtung gegen 150 ms. Zwischen
der vorigen Veröffentlichung und dem nächsten Tick liegen höchstens
(391 + 3N − 1) × 4.096 Takte. Schon beim letzten Tick stand die
Veröffentlichung spätestens der letzten 3N Dienste zur Verfügung.
146 Überlaufgutschriften genügen noch für 150 ms, 147 können
151 ms ergeben. Nach einem möglichen alten Überlauf ergibt das
145 × 16.384 Takte insgesamt. Die Differenz zur vorigen Zeitgrenze
beträgt bei N = 32 **385.024**, bei N = 63 noch **4.096** und bei
N = 64 bereits **−8.192**. In der letzten Klasse braucht die
ununterbrochene Beobachtung eine genauere Vorgeschichte. Ein Verfall
der Beobachtung wird daraus nicht bewiesen. Diese Bedingung betrifft
SenseOffset separat von der positiven Heizfreigabe.

Bei N = 64 genügt bereits eine der folgenden Zusatzinformationen,
um wieder +8.192 Takte für die Prüfung zu gewinnen. Sind beide
belegt, reichen +24.576.

* Beim `millis`-Stempel der vorherigen Veröffentlichung wartete
  kein noch unverbuchter Überlauf.
* Der Teilrest f der Millisekundenuhr beim selben Stempel war
  höchstens 58 von 124. Nach m Gutschriften ist der Zuwachs
  ⌊(128m + f) / 125⌋. Bei m = 147 sind das bis einschließlich
  f = 58 noch 150, ab f = 59 schon 151.

Bei unklarer Reihenfolge von Überlauf und Stempel muss der
wartende Überlauf mitgerechnet werden.

## Übergabe an A

[As sechs V1-Spuren auf fd2a440b](https://github.com/Nibbels/Repetier-Firmware/blob/fd2a440b35046fb747cb38e318a848c4638519a1/research/task0032-ports/parallel/a/reloc_age.md)
berichten höchstens 69.156 Takte vom Reglereintritt bis TIMSK3 für
positive Freigaben. Übernimmt man diese Grenze für eine **zu prüfende**
Fahrt, genügt bei N = 32 der Reglereintritt bis +1.143.259, bei
N = 64 bis +750.043, jeweils vorbehaltlich der vollständigen
Erneuerung bis +1.597.184. Für SenseOffset und N = 32 reichen
+315.868 bis zum Eintritt, sofern die alte Beobachtung binnen der
angesetzten 69.156 geprüft wird. Die sechs Spuren wurden hier
weder ausgeführt noch auf das offizielle Paar übertragen.

Für einen Durchgang braucht D von A die B-Nummer und Flagzeit des
Temperaturticks, die späteste Reservierung je Kanal, das Ende der
Altersprüfung, den Zeitpunkt der Altwertprüfung und die letzte
Timer3- bzw. Timer5-Erneuerung. `enter` im Prüfer kombiniert dafür
Obergrenzen ab Reglereintritt. Eine positive Marge bis TIMSK3 allein
belegt noch keine Timer5-Erneuerung.

## Ablauf bei abgelaufener Freigabe

Unter den [zusätzlichen Ausgangsbedingungen](wrap.md#abgelaufene-freigabe)
und den obigen Uhren- und Interruptbedingungen ab Vergleich bis
Software-Low genügen bei fortbestehendem Timer3-Vergleich
256 + 4.096 + 3.834 + 95 = **8.281**. Bei dauernd abgelaufenem
Timer5-Recht, aktiver Überwachung und gerader Heizphase genügen
256 + 128 × 4.096 + 3.834 + 241 = **528.619**. Das erste strikt
spätere passende Flag zählt. Beide Zeitgrenzen betreffen PB4 und
PE2 im Programm. Keine Aussage über die physische Leistungsstufe
oder ein Ausbleiben der vorausgesetzten Interruptfortschritte.

## Wiederholung

Wie [bei der Timerrechnung](solo6.md), mit SOURCE auf f37aed6b,
den genannten Originalarchiven und der Datei `solo6.json` aus
der gemeinsamen Rechnung. Die letzte Eingabe `latencies.json`
ist optional und enthält ein JSON-Array ganzzahliger Latenzen
in CPU-Takten. Es wird keine neue Druckfahrt erzeugt.

```sh
python3 -B -m parallel.d.heat_age_linked "$SOURCE" 3006.zip 1442.zip > "$OUT/heat_age_linked.json"
python3 -B -m parallel.d.heat_age "$OUT/solo6.json" "$OUT/heat_age_linked.json"
python3 -B -m unittest parallel.d.heat_age_test
```

[Sechs Tests](heat_age_test.py) prüfen alle 256 Timerphasen, alle
125 Millisekundenreste, den Übergang zur nächsten Charge, beide
Auswahlabstände und den letzten zulässigen Reglereintritt unter
den genannten Kosten. Gegenprobe zur Verkettung über alle vier
Einteilungen der ersten sieben Abstände bei vier Übernahmen.

SHA-256 der sortierten JSON-Zeilen mit LF ohne Latenzliste

* Bildprüfung `0be17dd9adc65db41ce65f255024c1b77ca59f3902c50472c33c4a57bea1d57c`
* Fristrechnung `9dd7213fbcc0c6f778db1ea2a38dcb455d79089f54e6f81f0ce398c7e182d431`
