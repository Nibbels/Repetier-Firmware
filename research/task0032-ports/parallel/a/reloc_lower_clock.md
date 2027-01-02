# H1 · Z-Dienst bei flacher Folgefahrt

Stand 02.01.2027, RF2000-X44 Solo, 64cd6eef. Ab dem
[veröffentlichten Ziel](reloc_lower_tick.md) lässt sich auch die
physische Korrektur bei laufender XY-Fahrt bedingt begrenzen.
Die Rechnung trennt die Zahl der nötigen Schritte von der Zahl der
Timer1-Aufrufe, die eine mögliche Bedienung auslassen.

## Wann die Firmware Z besucht

Der [Befehlsvergleich beider Programme](reloc_lower_sites.py)
prüft drei lokale Wege zu 0x1a4c8.

* Vergleich zwischen zwei Bewegungsschritten mit Restauftrag.
  0x2c054 prüft die Zulässigkeit. Bei regulärem Betrieb mit
  bereitem Z und leerem oder reinem XY-Bewegungsanteil folgt
  0x2c062. Das E-Bit bleibt frei.
* Ohne aktives Queue-Segment vor der normalen Aktivierung ruft
  0x2c48e den Dienst auf. Das schließt den regulären Leerlauf ein.
* Erreicht ein zugelassener Queue-Schritt die Achsenabfrage
  0x371c4, führen fehlendes Z-Bit und gesetztes X- oder Y-Bit
  über 0x375bc nach 0x375c2. Vorherige Ablehnungen sind separat
  zu zählen. Das bloße Vorliegen einer XY-Geometrie genügt nicht.

Bei offenem, zugelassenem Schritt, abgelaufener Wartezeit und
eindeutiger Phase folgen die steigende Flanke 0x1a612,
Motorbuchung, neue Altersreferenz, angewandte Korrektur und
Rampenstand vor der fallenden Flanke 0x1a6c2. Der lokale
Befehlsgraph umfasst 190 Adressen. Beide Vorzeichen und beide
DIR-Fälle sind enthalten. Verzweigungen zu Störung, Scan,
gesperrtem Weg und noch nicht fälligem Schritt sind ausgenommen.

## Obergrenze für ein festes Ziel

Vorausgesetzt sind die [Timer1-Bedingungen](reloc_held.md#vom-flag-bis-reti)
einschließlich H = 42.500 Takten ab Flag bis RETI,
Auswahlverzug + 404 kleiner als die alte Periode, fehlerfreie
Uhren und ungestörter Betrieb. Z ist durchgehend bereit,
erreichbar und frei. Geometrie, Offset und Ziel bleiben konstant.
Keine nominelle Z-Bewegung, Fremdübernahme, Direkt- oder
Schutzfahrt, keine weiteren ausgelassenen Zeitgutschriften
nach einer optional entfallenen Anfangsgutschrift.

* Die nächste Periode ist höchstens 65.280 Takte. Das einfache
  Verfahren unter 3.000 und die beiden Anhebungen auf TCNT1
  plus 128 oder 160 liegen darunter. Ab TOP 65.280 teilt
  CompareDeadline auf 32.768, dazwischen sind höchstens
  65.279 als TOP möglich. Ein CMP-Termin kann nur verkürzen.
* Bei beliebiger Anfangsphase decken 65.535 + 65.280 die
  maximale Anfangsschuld und den einmaligen Verzicht auf eine
  Vergleichsgutschrift. Nach dem eigenen Puls setzt die
  Messung die Zeitreferenz noch vor RETI zurück.
* Pro Schritt genügen 51.017 Takte bis zur langsamsten
  Rampenstufe, eine weitere Periode und H bis zur Rückkehr.
  Bei einer verpassten Gelegenheit nach Fälligkeit genügt
  für das nächste Flag jeweils eine zusätzliche Periode.
  Dies gilt auch über den Wechsel zum Leerlauf, wenn die
  Korrektur noch offen ist.

Für n > 0 Korrekturschritte und höchstens k ausgelassene
Besuche ergibt sich damit in Takten ab Zielveröffentlichung

    130815 + 158797 × n + 65280 × k

Bei n = 0 ist keine Z-Arbeit nötig. Frühe Z-Besuche mit noch zu
geringem Alter zählen nicht zu k. Für ununterbrochen zugelassene
flache Slots, reguläre Zwischenvergleiche und Leerlauf gilt k = 0.
Dann genügen für 17 Schritte 2.830.364, für 230 Schritte
36.654.125 Takte. Die groben Grenzen sind keine Laufzeitprognose.
Ohne Grenze für ausgefallene Besuche ergibt sich keine feste Zeit.
Insbesondere müssen ein erneutes Anfahren, ein abgelehnter
E-Schritt und das Warten auf nicht vorgehaltenes E ohne Advance
eigens geprüft werden.

## Test mit Zeitprüfung

[1.680 Hostfälle](reloc_lower_clock.py) verwenden die AVR-Zweige
der abgeglichenen ZMotion-Körper, die originale ComparePhaseClock,
CmpCadence, CompareDeadline sowie setTimer und setMotionTimer.
Register, Z-Pin und IRQ-Sperre sind modelliert. Nur der Test
definiert die Abtastphasen. Der DIR-Wartebefehl prüft seinen
Parameter, eine reale Befehlsdauer wird dadurch nicht simuliert.
Die XY-Gelegenheiten und E-Bedienung stammen aus der
[Host-Fixture](reloc_lower_follow.md). Der Test endet mit der
letzten Z-Korrektur, auch wenn XY noch weiterlaufen könnte.

13, 25, 100 und 180 µm, fünf Segmentlängen, sieben nominelle
TOP-Werte von 1.000 bis 200.000 um die beiden Teilungsgrenzen,
Phasen 1.000, 10.000 und 42.000, mit und ohne erste Gutschrift
sowie mit und ohne vorhandenen Restauftrag. Jede Kombination prüft
auch eine gesperrte Probe mit bereits anstehendem Vergleich.
Die Zeitmuster sind Eingaben für die Firmware-Funktionen. Ihre
Erreichbarkeit im vollständigen Druck ist nicht vorausgesetzt.

| Beobachtung im Modell | Ergebnis |
|---|---:|
| Z-Schritte bei nominalem XY, zwischen Slots, nach XY | 37.936, 48.681, 84.323 |
| Zeitlich zurückgestellte Dienste in der Hauptschleife | 182.244 |
| Während XY begonnen und nach XY abgeschlossen | 703 Fälle |
| Maximal bis zum ersten Puls, zwischen Pulsen, insgesamt | 198.298, 90.017, 10.992.015 Takte |
| Endposition einschließlich gezählter Z-Flanken | 1.680 von 1.680 korrekt |

## Gegenprüfung der Zeitvoraussetzungen

Im [Lüfterlauf](reloc_fan.md) ab dem jeweils letzten vorausgehenden
Timer1-Flag erfüllen alle 189.020 betrachteten Perioden die
Kurzzeitbedingung. Bei den [vier vollständigen Fortsetzungen](reloc_fan_post.md)
gilt sie für jeweils 20.118 Perioden ab dem ersten Flag der
Binärkontur. Kleinster Abstand zur Bedingung 422 Takte, mindestens
17 zwischen RETI und nächstem Flag, längste Periode 64.378 und
höchstens 5.328 von Flag bis RETI. Gemeinsame Abschnitte zählen
in jeder Spur. Diese Läufe enthalten nicht den künstlichen
Lower-Versatz. Bei einem geänderten ISR-Weg ist die Zeitbedingung
erneut zu prüfen.

## Wiederholung

Wie bei den vier Fortsetzungen, mit Firmware-Checkout FW,
derselben Umgebung und den dort geprüften Aufzeichnungen.
Drei verworfene Hoständerungen und sechs Befehlsänderungen je ELF.

    python3 -B parallel/a/reloc_lower_clock.py "$FW" 3006.zip 1442.zip 3007.zip 1443.zip
    python3 -B parallel/a/reloc_lower_sites.py "$OBJDUMP" 3006.zip 1442.zip 3007.zip 1443.zip "$A" "$N" "$PA" "$PN"
