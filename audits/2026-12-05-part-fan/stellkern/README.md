# RFx000 · Ein Stellwert für den Bauteillüfter

**Entwicklungsprototyp, 5. Dezember 2026.** Gemeinsamer C++11-Stellkern für X24, mit Kalibrierablauf und Vergleich der Pulsformen. Bezugsstand der Firmware ist [`52a7fe03`](https://github.com/Nibbels/Repetier-Firmware/commit/52a7fe0366c1f42452274caff6aae19ecb1bd30c). Der Prototyp läuft im Host-Replay und lässt sich mit dem Projektcompiler für den ATmega2560 übersetzen. Die Bestückungsunterschiede und der bestehende Lüftercode sind im [Ausgangsaudit](../README.md) dokumentiert.

## Bedienung

Im Betrieb gibt es **Bauteillüfter 0–100 %**, im Einrichtungsmenü **Lüfter einlernen**. Der Benutzer braucht weder einen Nennstrom noch eine Frequenz einzugeben.

| Beim Einlernen | Beobachtung und gespeicherter Wert |
| --- | --- |
| Vom Stillstand aus langsam hochdrehen | Den Stellwert merken, bei dem der Rotor selbständig dreht. Ein kurzes Zucken genügt nicht. Der Suchlauf verwendet keinen Kick. |
| Gewünschten Höchstwert suchen | Bei laufendem Lüfter den höchsten benötigten Luftstrom wählen. Falls eine weitere Erhöhung nichts mehr bringt, den Beginn dieses Plateaus wählen. Eine bekannte zulässige elektrische Grenze gilt auch beim Einlernen. |
| Von oben zurückdrehen | Den niedrigsten stabilen Weiterlauf mit Reserve bestätigen. Bleibt der Rotor beim Suchen stehen, wieder am bekannten Start-/Betriebswert anlaufen lassen und nach sichtbarer Bestätigung erneut absenken. |
| Auslaufen lassen und das Minimum aus dem Stillstand testen | Zuerst ohne Kick. Falls erforderlich, die beobachtete Anlaufstufe für eine für den Anschluss freigegebene Dauer erproben. Der Benutzer bestätigt den mechanischen Stillstand, einen wirklichen Start und den stabilen Weiterlauf nach dem Kick. |
| Bestätigen oder abbrechen | Bei Erfolg übernimmt der Prototyp das neue Profil im RAM. Bei Abbruch bleibt die bisherige Kalibrierung erhalten. Ohne brauchbaren Bereich wird keine stufenlose Regelung freigegeben. |

Die Kalibrierung sieht für den Drucker den Ruhestand vor. Ein externes AUS beendet auch einen gerade ausstehenden Probe-Anlauf. Ein gelieferter LOW-Tick beweist lediglich, dass der Ausgang abgeschaltet wurde. Die tatsächliche Rotorbewegung beobachtet der Benutzer. Der Prototyp enthält den [Kalibrierablauf](Calibration.h), die spätere LCD-Darstellung und die dauerhafte EEPROM-Veröffentlichung gehören zur Firmwareintegration.

## Was „Prozent“ ausdrückt

- **0** schaltet ab. Die kleinste positive Anforderung bedeutet stabiler Mindestbetrieb. **100 %** ergibt den kalibrierten Höchstwert. Bei leerem oder verworfenem Profil steht für den normalen Betrieb bis zur Einrichtung oder zum Laden eines gültigen Geräteprofils keine Kennlinie bereit.
- Zwischen diesen Endpunkten wird im Standardfall der **elektrische Stellbereich** interpoliert. Die Anlaufstufe und ihre Dauer sind separat. Sie dürfen den normalen Betriebsbereich nur innerhalb des für diesen konkreten Anschluss geeigneten Bereichs überschreiten. Ein begrenzter Tastwert ist keine Begrenzung der Pulsspitzen-Spannung.
- Bei einer gemessenen Kennlinie kann der Sollwert die **mittlere Klemmenspannung** zwischen Haltepunkt und gewähltem Maximum annähern. Für positive Rohwerte S von 1 bis 255 ist das Ziel `Umin + (S−1)·(Umax−Umin)/254`. Der [optionale Offline-Abgleich](fit_voltage.py) liest Paare aus internem Stellwert und gemessener mittlerer Klemmenspannung unter Last. Er bestimmt fünf Stützstellen, hält die gewählten Grenzen ein und weist fallende oder ungeeignete Daten zurück. Eine Angabe zur Genauigkeit braucht Kontrollmessungen zwischen den Stützstellen am betreffenden Aufbau. Drehzahl und Luftdurchsatz sind eigene Zielgrößen.

Die Kapazität entlädt sich mit `dU/dt = −I(U,t)/C`. Bei 220 µF und angenommenem konstantem Strom über 1 ms sind das 0,227 V Verlust bei 50 mA und 0,909 V bei 200 mA. Der Typenschildwert beschreibt einen Nennbetriebspunkt. Selbst bei gleichen 24 V und 50 mA Nennwert zieht eine ohmsche 480-Ω-Last bei 12 V nur 25 mA, eine Konstantstromlast weiterhin 50 mA. X24 stellt weder eine Spannungs- oder Strommessung noch ein Tachosignal bereit. Ein direkt gespeister Zweidrahtmotor, ein Lüfterpaar und ein nachgeschalteter Wandler können daher eigene Kennlinien benötigen. Ein vieradriger Lüfter mit eigenem PWM-Eingang hat einen anderen elektrischen Anschlussvertrag. [Firmware-Anschlussreferenz](https://github.com/Nibbels/Repetier-Firmware/blob/52a7fe0366c1f42452274caff6aae19ecb1bd30c/docs/board-connectors.md) · [Analog Devices zu den Lüftertypen](https://www.analog.com/en/resources/analog-dialogue/articles/how-to-control-fan-speed.html).

## Auswahl der Pulsform

Der ausgewählte Kern gibt pro Rahmen einen zusammenhängenden Puls aus. Die **Frequenz liegt im Anschlussprofil** und bleibt im Betrieb konstant. Liegen beide Stellwerte in derselben Rahmenphase an, kann eine Erhöhung eines stationären Tastwerts nur EIN-Zeit hinzufügen. Die bisherigen Zeitbasen sind für die ersten Profilvergleiche naheliegend: RF1000 15,26 Hz, RF2000 und dessen X44-Umbau 5,09 Hz, RF2000v2 3,05 Hz. Die v2-Zusatzplatine und ein nachgerüsteter Lüfter benötigen eigene Bestätigung. Scheitert die Einlernung mit einem Profil, liefert das keine ausreichende Information, um den richtigen Teiler aus dem Nennstrom zu bestimmen.

Im [Modellvergleich](compare_models.py) trat diese PWM gegen eine intern gestufte Pulsverteilung an. Der Vergleichskandidat verbreitert zunächst einen einzelnen Puls, fügt dann in der Mitte des Rahmens einen zweiten hinzu und verteilt die Leistung am oberen Ende auf beide. Eine höhere Stufe behält jede vorherige EIN-Zeit. Beide Kandidaten sind im untersuchten RC-Modell monoton. Die zusätzlichen Flanken laden den Kondensator in der Pause neu auf und erzeugen dabei einen unerwünschten Spannungssprung.

| Gleicher Schritt vom internen Stellwert 64 auf 65 | Ein Puls | Verteilter Puls |
| --- | ---: | ---: |
| 24 V, 1 Ω, 220 µF, Teiler 3, ohmsche Last 120 Ω | 9,108 → 9,201 V | 9,108 → 11,734 V |
| Größter Sprung genau an diesem Übergang über 84 Modellfälle | 0,094 V | 4,470 V |

Untersucht wurden sieben Teiler, drei Kombinationen aus Quellenwiderstand und Kapazität, die Nennpunkte 50 und 200 mA sowie ohmsche und auf 0 V begrenzte Konstantstromlasten. Bei fünf ideal aus dem jeweiligen Modell bestimmten Spannungsstützstellen war die stationäre Spannungsannäherung der einfachen PWM über den Bereich q=1…256 in 67 Fällen genauer, in 17 gleich gut. Diese Aussage betrifft diesen konkreten Gangwechsel und die simulierten elektrischen Lasten. Ein Lüftermotor, eine Anlaufautomatik und Luftstrom wurden dabei nicht simuliert. Vier getrennte Zeitintegrationen bestätigten die analytischen Mittelwerte an den geprüften Punkten auf unter 0,1 mV. Die Restfehler und die bisher verwendeten engeren Bereiche stehen im [vollständigen Zahlenprotokoll](model-comparison.txt).

## Schnittstelle und Zeitverhalten

Der [Stellkern](PartFanDrive.h) nimmt den bisherigen 8-Bit-Sollwert an. Fünf elektrische Stützwerte liegen bei S=1, 65, 128, 192, 255. Bei einer Zweipunkt-Kalibrierung berechnet er die drei inneren Stützwerte selbst. Der interne Wert q von 0 bis 256 ist die Zahl der EIN-Slots in einem 256-Slot-Rahmen. q=256 gibt echtes Dauer-EIN, q=0 AUS. Die lineare Interpolation wird bei einer neuen Anforderung außerhalb des Timer-Ticks durchgeführt. Eine normale laufende Änderung behält die Modulationsphase.

Ein qualifizierter Kick startet beim ersten ausgegebenen Tick aus AUS und löst bei laufender Drehzahlerhöhung nicht erneut aus. Ein positiver Zielwert mindestens auf Kickniveau fährt ohne zusätzlichen Kick an. Nach Ablauf beginnt ein Teillastziel an seiner regulären AUS-Flanke. Bei voller Startstufe, 391 bedienten Ticks, Teiler 5 und q=90 enthält der Trace genau **100,096 ms EIN**, **212,480 ms AUS** und danach **115,200 ms EIN** bei nominaler Timerbedienung. Eine teilmodulierte Startstufe erhält während der Kickdauer ihr eigenes Tastmuster. Eine Aus-Anforderung beendet den Kick beim nächsten bedienten Tick, auch wenn zwischenzeitlich eine erneute positive Anforderung eintrifft. Die elektronische Anlaufzeit garantiert noch keinen mechanischen Start.

## Einordnung für die spätere Firmwareintegration

- Kalibriert ändert sich die Semantik am oberen Endpunkt bewusst. S=255 und der Vollknopf liefern das eingelernte Maximum. Die bestehende RFx000-Firmware schaltet bei PWM dort dauerhaft ein. Eine spätere Integration muss den Übergang für vorhandene Druckaufträge, bekannte Umbauten und gespeicherte PWM-/PDM-Profile ausdrücklich behandeln. Alte Tastwerte haben keine Einheit Volt oder mA. Ein altes PDM-Profil kann ohne Lastmessung nicht in ein äquivalentes PWM-Profil umgerechnet werden.
- Der aktuelle Bauteillüfterpfad bleibt getrennt von `HotendCoolers` und `CaseFan`. Auf dem X44-Umbau ist der Kühlkörperlüfter einem eigenen Ausgang zugewiesen. Seine konfigurierbare heiße Betriebsstufe und volle Kühlung bei ungültiger Messung bzw. thermischem Fehler müssen erhalten bleiben. X45 in der RF2000-Familie und ein optional zugeordneter Boardlüfter werden binär geschaltet. [Hotend-Kühlung](https://github.com/Nibbels/Repetier-Firmware/blob/52a7fe0366c1f42452274caff6aae19ecb1bd30c/Repetier/HotendCoolers.cpp) · [Gehäuselüfter](https://github.com/Nibbels/Repetier-Firmware/blob/52a7fe0366c1f42452274caff6aae19ecb1bd30c/Repetier/CaseFan.cpp).
- Die Referenz verwendet einen einzigen Eigentümer und serialisierte Methodenaufrufe. Die Integration benötigt eine kohärente Übergabe der vorbereiteten Stellwerte vom Vordergrund an den Interrupt, einen stabilen EEPROM-Speichervertrag und den Zeit-/Ressourcennachweis an den vier tatsächlich gelinkten AVR-Bildern. Die Schutzfunktionen der übrigen Kanäle bleiben beim bestehenden Owner.
- [Hosttests des Kerns](tests.cpp), [Dialog- und Abbruchtests](calibration_test.cpp), [Test der Spannungsinterpolation](test_fit_voltage.py), [AVR-Objektprüfung](avr_smoke.py), [Testergebnisse](checks.txt). Der AVR-Objekttest verwendet den Projektcompiler GCC 7.3.0. Der C++-Kern ist Entwicklungsstand im Nachweisarchiv. Firmwareänderung, Flashvorgang oder Druckermessung waren nicht Teil dieses Durchlaufs.
