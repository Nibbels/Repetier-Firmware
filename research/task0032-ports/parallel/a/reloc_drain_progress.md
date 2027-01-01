# M400 und der nächste Besuch des Vordergrunds

Für einen bereits laufenden normalen M400 ist **G = 6.400.512
CPU-Takte** eine bedingte Obergrenze bis zur nächsten
Warteprüfung oder zum Ausgang von finishMotion. Das entspricht
400,032 ms bei 16 MHz. Die Alternative ist der Ablauf des
Timer5-Vergleichs oder das Verlassen der unten beschriebenen
Betriebsbedingungen. Das ist eine grobe Grenze für einen Besuch,
keine typische M400-Dauer und kein Beweis, dass eine Zeitüberschreitung
im normalen Druck ausgeschlossen ist.

## Geltungsbereich

Letzter regulärer Queue-Eintrag zurückgegeben, M400 im
AllOutputs/Resume-Weg. Druckzustand intakt, keine neue Fahrt,
Pause, Direktfahrt, Scan, Einstellungen, Freigabeänderung von
außen, Panelaktion, Startlinie, Abschluss- oder Stop-Ausgabe,
Notfall, Wiederanlauf oder Störung. Insbesondere keine
verschachtelte Wartefunktion. Die periodische Arbeit darf
Temperaturregler, Display, Tastenabfrage ohne Aktion, DMS,
Features und KeepAlive ausführen. Die Bewegung läuft auf dem
ausgewählten X44-Paar. Intakter Stack und Speicher einschließlich
indirekter Zugriffe, korrekte Rückkehr und normale Taktversorgung
werden vorausgesetzt.

## Weshalb höchstens eine Erneuerung dazwischen passt

Der [Prüfer](reloc_drain_progress.py) verwendet beide verknüpften
ELF, das [Watchdog-Teilprogramm](reloc_watchdog_cost.md) und die
[20 abgeglichenen Quellen](reloc_drain_variation.md). Bei
direkten Aufrufen geht die Suche sowohl zum Ziel als auch zur
Fortsetzung. Alle Zweig- und Skip-Nachfolger zählen. Ein
ausgenommener Aufruf behält seinen Rückweg. Die Liste SKIP macht
die Annahmen explizit, insbesondere kein Reset, keine
Notfallmeldung, Bedienaktion, manuelle Fahrt, serieller
Empfangsbesuch im Processing-Weg, Scan, Pausenfahrt oder
Motorabschaltung. Bei leerem Thermal-Notfallprotokoll führt der
Weg ab 0x35440 über 0x35448 zum Epilog. Die ausgeschlossenen
Zweige sind keine Aussage zur Unerreichbarkeit bei anderen Eingaben.

| Ausschnitt | Erreichbare Befehlsadressen je ELF | Befund |
|---|---:|---|
| M400 ab 0x20c5c bis Ausgang 0x20910 mit ausgeklammertem waitForMotion | 2233 | Kein Feed, Endpunktabgleich bei 0x20c88 |
| waitForMotion ohne periodischen Dienst | 419 | Prüfung unter CLI bei 0x114a8, drain bei 0x1150e, einziger Dienstaufruf 0x11500 |
| Ab Rückkehr 0x11504 bis erneuter CLI oder Ausgang | 91 | Kein zweiter Dienst |
| Regulärer Dienst vor 0x1139c | 7142 | Kein anderer Temperaturaufruf |
| Fortsetzung ab 0x113a0 | 16318 | Keine Rückkante zur Temperaturprüfung und keine weitere Erneuerung |
| Gesamter regulärer Dienst | 20765 | Genau eine erreichbare Aufrufstelle je Stufe |
| Sieben IRQ-Einstiege zusammen | 8646 | Kein OCR5A-Schreiben |

Die Temperaturprüfung 0xe826 kann den Regler über 0xe834
einmal aufrufen. Vor dessen CALL 0x3543c und nach seiner Rückkehr
gibt es keine weitere Erneuerung. Im aufgerufenen Watchdog-Teil
gibt es keinen Zyklus und nur einen wirksamen OCR5A-Store bei
0x2c846. Die Rechnung zählt diesen Store auch bei später
unterbliebenem WDR. Zwischen zwei Prüfungen liegen somit null
oder ein Store. Beim erfolgreichen Austritt einschließlich
Endpunktabgleich liegt kein weiterer Dienst vor dem Ende oder der
nächsten Prüfung. Dasselbe gilt für den Rest eines beim
Queue-Ende schon begonnenen Besuchs.

## Physische Uhr als Abbruchbedingung

Timer5 zählt frei mit Teiler 256. Die neue Frist wird aus einem
vor dem Store gelesenen TCNT5 plus 12500 modulo 65536 gebildet.
Ab dem wirksamen Store ist die Restdauer höchstens so groß wie
ab der Probe. Auch mit einem zusätzlichen Zählertakt für die
Vergleichserkennung sind es höchstens L = 12501 × 256 = 3.200.256
CPU-Takte. Einmalig beim Start wird OCF5A gelöscht, danach
weder durch die betrachteten Dienste noch durch einen
Timer5-Interrupt. Ein Überlauf erneuert das gesetzte Flag nicht
und löscht es auch nicht. Bei Beginn innerhalb einer Periode
ist deren Rest ebenfalls höchstens L. Ein möglicher Store kann
höchstens ein weiteres L hinzufügen.

Damit begrenzt 2L auch einen steckengebliebenen Weg **bis zur
Vergleichsgrenze**. Die Folgerung auf einen rechtzeitigen Besuch
gilt nur unter der Zusatzannahme, dass der Vergleich durchgehend
ausbleibt. Über Abschaltlatenz, Watchdog-Reset, störungsfreie
Fortsetzung oder eine engere IRQ-Schranke folgt daraus nichts.
Die deutlich kleineren [gemessenen Zeiten](reloc_progress.md)
bleiben eigenständige Beobachtungen.

```sh
python3 -B parallel/a/reloc_drain_progress.py "$FW" "$OBJDUMP" 3006.zip 1442.zip 3007.zip 1443.zip
```

Je Bild werden vier absichtlich falsche Varianten erkannt.
Sie ändern den Teiler, das neue Timerziel, die Rückkante zum
Temperaturdienst oder die Rückkante vor der Warteprüfung.
