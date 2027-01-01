# RF2000-X44 Solo · periodische ECMP-Aktualisierung beim Schichtwechsel

Die [bisherige Funktionsprobe](verify-crossing.md) gibt nach 320 Z-Schritten
einen Berechnungstermin vor. In diesen beiden durchgehenden Läufen bestimmt
die verknüpfte Firmware selbst, wann sie das Timer0-COMPB-Flag abholt und die
Quote neu berechnet. Geprüft wird das lokale Pilot-ELF
`9c95d83b6f60111159ab09180e8d5e2f6fdc7f74720c48c096e717f2be4af375`
im AVR-Modell bei 16 MHz.

## Vorbereitung

Beim Start erhält das TWI-Modell einen synthetischen Messsatz im Format 10.
Die ersten beiden X-Spalten sind null, die anderen neun enthalten je elf
Werte von 128 Z-Schritten. Der externe Speicher und die 299 von der Firmware
eingelesenen Bytes des Arbeitsprofils werden bei den Kontrollpunkten geprüft.
Am Anfang des Zielabschnitts sind X/Y/Z an den Pins 9.905/6.095/2.880.
Nominales Z ist ebenfalls 2.880. Nach G28 und drei kurzen XY-E-Linien
auf der flachen Messfläche sind 105 E-Schritte netto angekommen.
Die XY-E-Linie bei 0,25 mm hat den Ausblendbeginn 320 festgelegt.
Die bestätigten Lagen stehen auf 2.240 und 2.560, die Fahrt zu 2,25 mm
hat 2.880 vorgemerkt. Quote, Rest und Kreuzungspaar sind noch null.
Die obere Ausblendgrenze liegt bei 320 + 20 × 128 = 2.880.

Der Sender überträgt `G1 X85 E1 F150`, `G1 Z2.5 E1 F300` und
`G1 X105 E2 F150` als ASCII-Befehle. Zwischen diesen Befehlen gibt es
kein M400. Die erste XY-E-Linie des Messabschnitts bestätigt das Paar 2.560/2.880.
Die vorab geplante zweite XY-E-Linie bestätigt 2.880/3.200 und lässt
das gespeicherte Paar unverändert.

- **Früh** verwendet den Hotend-Eingang mit M104 S210. Der Start meldet
  die ungesetzte Betthöchsttemperatur. Alle drei Befehle und ein
  nachfolgendes M400 gehen zusammen an den Empfänger. Der Messabschnitt
  liegt innerhalb der Wartezeit von M400.
- **Verzögert** verwendet zusätzlich den konfigurierten Betteingang mit
  M140 S60. Die zweite XY-E-Linie folgt in einem eigenen Paket mit drei
  Sekunden zusätzlicher Hostwartezeit. Bei ihrer Bestätigung sind 1.118
  der 3.047 X-Flanken der ersten Linie ausgegeben. Der normale
  Befehlsumlauf bleibt aktiv. Hier folgt im Messabschnitt kein M400.

## Auswertung

| Ereignis | Früh | Verzögert |
|---|---:|---:|
| Bestätigung der Folgelage 3.200 | 151.377.179 | 199.726.721 |
| Erste X-Flanke | 151.765.584 | 151.874.027 |
| Letzte X-Flanke der ersten Linie | 282.246.537 | 282.353.052 |
| Erste Z-Flanke | 282.311.528 | 282.417.976 |
| COMPB setzt Aktualisierungsflag | 282.467.945 | 282.451.561 |
| Vordergrund übernimmt Flag | 282.469.918 | 282.453.951 |
| Periodischer Aufruf | 282.470.384 | 282.454.422 |
| Quote auf null, letzter Bytezugriff | 282.470.908 | 282.454.946 |
| Letzte Z-Flanke | 284.078.468 | 284.187.420 |
| Erste E-Basisbuchung der Folgelinie | 284.164.216 | 284.272.837 |
| Erste X-Flanke der Folgelinie | 284.164.651 | 284.273.272 |

Angegeben sind Modellzyklen ab Anwendungsstart. Der Timer0-COMPB-Dienst
setzt das Flag bei 0x2b78e, der Vordergrund löscht es bei 0x2b698.
Der Aufruf bei 0x11390 stammt aus `Commands::checkForPeriodicalActions`.
Die letzte Speicherung der neuen Quote steht bei 0xf0f4. Die Spur benennt
für Speicherbefehle den PC direkt hinter dem Befehl und für den Aufruf
dessen eigenen PC. Der Beobachter schreibt weder einen Timertermin noch
einen Wert in die laufende Anwendung.

**Die Quote fällt in beiden Läufen während des Hubs auf null.**
Früh geschieht das nach elf Z-Flanken bei 2.891 Schritten, verzögert
nach zwei bei 2.882. Bis zur ersten E-Basisbuchung der Folgelinie bleiben
jeweils 1.693.308 und 1.817.891 Takte. Der Prüfer fordert die Reihenfolge
und einen echten Wechsel im Hub, keine bestimmte Flankennummer.

Im Messabschnitt gibt es 528 bzw. 529 vollständige Folgen von COMPB bis
zur Veröffentlichung, davon jeweils sieben zwischen den äußeren Z-Flanken.
Alle 280 E-Basisbuchungen der ersten Linie nutzen die Quote 419.430 Q23.
Dabei entstehen 13 Zusatzbuchungen und damit 293 E-Schritte netto am Pin.
Während der 320 Z-Flanken gibt es keine E-Flanke.
Die ersten sechs E-Basisbuchungen der nächsten Linie sehen jeweils
Quote null und den gleichen Rest 8.388.496 Q23. Das Modell stoppt
unmittelbar bei der sechsten Buchung, während die Folgelinie läuft.
Der vollständige zweite Druckweg bleibt Teil der getrennten Funktionsprobe.

Diese Eingaben zeigen die Erreichbarkeit des Ablaufs unter den angegebenen
Modellbedingungen. Die beiden Varianten ändern auch die Heizerkonfiguration
und den Wartepfad. Aus der Differenz ihrer Zeiten lässt sich kein isolierter
Einfluss der Planung ableiten. Es gibt keine allgemeine Zeitgarantie und
keine Hardware- oder Freigabeaussage.

## Verworfene Eingangslage

Der erste Versuch `rejected` verwendet dieselben Befehle und dieselbe
Heizerkonfiguration wie `early`. Das erste Paket nach G28 beginnt bei
114.637.764 Modellzyklen. Bei 117.625.600, relativ zum Timer0-Start
117.589.292, trifft eine W1C-Löschung von OCF0A bei 0x182a6 auf ein
gleichzeitiges Ereignis desselben Bits. Der Interpreter bricht bei
X/Y/Z = 17/0/320 vor dem Zielabschnitt mit
`coincident same-bit event/clear outside model` ab. Die Reihenfolge
ist für diesen Fall offen. Der Lauf liefert keinen Bewegungsnachweis.
Für `early` verschiebt der Sender ausschließlich dieses gesamte Paket
um ein Zeichen bei 250.000 Baud, also um 640 Takte auf 114.638.404.
Die Prüfung beginnt erneut vor G28 und kontrolliert die Paketzeiten
sowie die oben genannten Anfangsbedingungen. Das Ereignismodell lehnt
die Koinzidenz weiterhin ab.

## Wiederholung

[periodic_crossing.py](periodic_crossing.py) liegt bei den A-Modulen
in `parallel/a`. Es benötigt PyPy mit aktiven Assertions, g++, den
Quellbaum 35798809 und die drei historischen Archive. #2992 liefert
die Kontrollanwendung und EEPROM-Header, #1436 den Bootloader und die
Prüfsummen der AVR-Werkzeuge. #3000 dient nur der strukturellen Zuordnung
der Gates. `PILOT` ist der entpackte lokale X44-Ordner. Als Ausgaben sind
jeweils neue Dateien nötig. Das dritte Profil `rejected` lässt sich mit
denselben Argumenten bis zum erwarteten Abbruch wiederholen.

```sh
for variant in early delayed
do
  pypy3 -B periodic_crossing.py "$variant" "$FW2992" "$ZIP2992" "$NATIVE1436" \
    "$OBJDUMP" "$ARDUINO3000" "$PILOT" "$variant.json"
done
python3 -B refresh_check.py early.json delayed.json
```

Die beiden vollständigen Aufnahmen stammen aus getrennten Profilskripten.
Für den gemeinsamen Einstieg sind Initialisierung, Beobachter und
Paketzeitpunkte gegengeprüft. Der vollständige zweite Durchlauf über
diesen Einstieg ergibt für early und delayed jeweils bytegenau dieselbe
Rohspur wie beim getrennten Start. Die unten aufgeführten Prüfsummen
stimmen. Alle 24 Gegenproben wurden auch beim erneuten Prüfen abgewiesen.

[refresh_check.py](refresh_check.py) benötigt CPython 3.11 oder neuer
und aktive Assertions. Der Prüfer rekonstruiert den externen Speicher,
prüft die UART-Pakete, die Schichtwerte, alle XYZ-Schrittanfänge des
Zielabschnitts und das Q23-Raster für jede E-Buchung. Zwölf einzelne Änderungen
an Kopien jeder Spur prüfen, ob fehlende oder falsche Maschinenstellen, ein
verändertes Paar, ein falscher Z-Puls, verschobene Ankunftszeiten und
eine fortbestehende Quote erkannt werden.

| Rohspur außerhalb von Git | SHA-256 |
|---|---|
| early.json | `93cb508debf62c151a649a2a8c163db6ef67bf7336e99e99c4404a9ea7186241` |
| delayed.json | `397e14aa0d9cc5109403c254790292a504be854e7d893d99fd2336b72ed9bf8f` |
