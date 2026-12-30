# 0032 und 0039 gemeinsam abschließen

**RF2000 Solo · 30.12.2026 · H1 bis H4 offen · Druckerversuch zurückgestellt.**
Erstes Ziel ist das Standardprogramm RF2000-X44 mit einem Hotend.
X44 Auto mit Volcano ist die erste Konfiguration, X19 On eine Einstellung
desselben Programms. Die [Abnahmekriterien in 0032](Task0032.md#h-completion-gate--all-open-until-exact-image-closure)
bleiben verbindlich. Die Varianten RF1000 und Dual folgen getrennt.
Die gemeinsamen Builds und Regressionstests laufen wie bisher.

## Nächste Entscheidungen

**Der gemeinsame Zeitnachweis bleibt der Engpass.** Beim langen
inneren X-Schritt ist der volle Transportstopp auch mit sofort
wieder fälligem Timer1 und offener Z-Korrektur als erster Fehler
im geprüften V2-Profil ausgeschlossen. Das gilt ab intaktem N14,
bei gültiger Timer5-Frist und unter den unten verlinkten Bedingungen
für reguläre Bewegung, UART und Referenzhost. Für die Gleichheit
von Z-Ziel und Z-Ist gilt weiterhin die eigenständige Zeitrechnung.

Die [vier vollständigen Druckfahrten](Task0032-auto.md#empfang-von-g28-bis-zum-letzten-v2-paket)
auf Arduino #2995 und #3000 zeigen keinen früheren Empfangsverlust.
Auf #2995 bestanden auch alle 640 verschobenen Starts des zweiten
ASCII-Blocks. Im engeren Modell mit fester Phase ist die
[Zweierfolge](https://github.com/Nibbels/Repetier-Firmware/blob/956dd616a2d2a081ccc2ab96fbd4980dbfdf080b/research/task0032-ports/joint/wait_rxpair.md) jetzt abgedeckt. Eine erste
verspätete Lesung im zweiten Block bleibt an **fünf Positionen**
des ersten wartenden Bytes zu prüfen. Das sind 56, 57, 58, 63 und
64, gezählt ab dem M von M104. Keine dieser Positionen zeigte im
simulierten Vorlauf einen Empfangsverlust.

| Bereich | Was bereits belegt ist | Woran der nächste Schritt gemessen wird |
|---|---|---|
| A · H2 · Zeitverhalten | [Beide direkten Sperren](Task0032-auto.md#zwei-direkte-sperren) bei TX an `0xe802` sind bedingt abgedeckt. Im Profil entfällt der Einstellungsfehler. Für den [Transportstopp](Task0032-auto.md#wann-ein-transportstopp-den-ersten-fehler-erklären-kann) sind die drei Auslöser bis zum ersten Fehler getrennt. | Die erste UDR-Lesung bei der ADC-Veröffentlichung und am Beginn des nächsten Heizrahmens prüfen. Die Voraussetzungen für andere Abläufe und den realen Host prüfen. |
| B · H1 · Bewegung und Extruder | [Advance bei wechselndem Fluss](Task0032-auto.md#e-grundmenge-bei-wechselndem-fluss) begrenzt den Rückstand der Grundmenge auf elf Schritte. Für den gehaltenen Einzelschritt ist die Strecke bis zur Deckung bei fortgesetztem Profil begrenzt. | Dienstzeiten unter gemeinsamer Last, Richtungswechsel, Pause und Zeitpunkt der Entleerung belegen. [Bremsung, Nachschub, Gruppierung und Zahlenbereiche](Task0032-solo-groups.md#folgerung-für-den-abschluss) mit den zulässigen Abweichungen abgleichen. |
| C · H3 · Bauwege und Start | [P0, Stack, Recovery, vier Linkläufe und sechs Watchdog-Neustarts](Task0032-solo-audit.md) sind an #3000 und #1436 nachgeprüft. 720 Byte rechnerische SRAM-Reserve unter den geprüften Annahmen. | Den unabhängigen lokalen CMake-Neubau vom älteren Vergleich trennen. Alle Nachweise an die endgültig gewählten Bilder und Eingaben binden. |
| C · H4 · Aufräumen und Übergabe | [Die Testnutzer und 512 Abhängigkeitslisten](Task0032-solo-audit.md#h4--welche-prüfungen-erhalten-bleiben) sind verglichen. | Benötigte Tests und Belege erhalten, jede Ablösung einzeln prüfen und die gemeinsame Abnahme mit [0039](Task0039.md) dokumentieren. |
| D · Kaltstart vorbereiten | [Start, Bedienung und Sicherungsgrenzen](https://github.com/Nibbels/Repetier-Firmware/blob/a004b764656af50fcb8c1368e579310c5bfbe67a/research/task0032-ports/joint/wait_coldpair.md) im Modell geprüft. | T0 am konkreten Gerät und Entscheidung über T1 bleiben offen. |

### Reihenfolge für H2

1. Für die [ersten wartenden Bytes 56 bis 58](Task0032-auto.md#empfang-von-g28-bis-zum-letzten-v2-paket)
   prüfen, wann der laufende Timer1 nach der letzten freien Stelle
   zurückkehrt und ob ein weiterer Timer1 vor RX eintreten kann.
   Die [Herkunft der Restzeit](https://github.com/Nibbels/Repetier-Firmware/blob/956dd616a2d2a081ccc2ab96fbd4980dbfdf080b/research/task0032-ports/joint/wait_rxorigin.md) trennt einen
   geteilten Leerlauf von einem entnommenen Warteeintrag.
   Bei 58 als zweitem wartenden Byte ist auch die bisher offene
   Kombination aus fälliger Z-Korrektur und drei belegten Stellen
   mit höchstens 1.254 Takten abgedeckt.
2. Für 63 und 64 den Beginn des nächsten Heizrahmens bei
   [B25473](https://github.com/Nibbels/Repetier-Firmware/blob/956dd616a2d2a081ccc2ab96fbd4980dbfdf080b/research/task0032-ports/joint/wait_rxpublish.md) mit der vierten Z-Flanke oder
   ihrer Sperre am Endschalter verbinden. Die vier
   tatsächlich beobachteten Timer5-Verläufe sind geprüft. Für andere
   Vorgeschichten bleiben die [Voraussetzungen des ersten Fehlers](https://github.com/Nibbels/Repetier-Firmware/blob/928d2f3b610aca589d5f5f0e5727ab9db1d80895/research/task0032-ports/joint/wait_rxreview.md)
   und die [direkte Rechnung mit TCNT1 und Z-Zeitbasis](https://github.com/Nibbels/Repetier-Firmware/blob/38e961aa4bf781154acafbf703b9b5ff0c88fe22/research/task0032-ports/joint/wait_activepair.md)
   relevant. Beim echten Repetier-Server das Sendefenster und die
   Pausen im Paket überprüfen.
3. Empfangsfenster über die Grenzen von Temperaturverwaltung, Anzeige
   und zurückkehrenden Aufrufern hinaus fortsetzen. Leere Queue mit
   Z-Korrektur, unterbrochener Nachschub sowie andere Befehle und
   Heizprofile bleiben eigene Fälle innerhalb von H2. Den Status
   erst anhand des gesamten [Abnahmekriteriums](Task0032.md#h-completion-gate--all-open-until-exact-image-closure)
   ändern.

Die letzte gemeinsame CI für die Integration bleibt
[`c48c392c`](Task0032-auto.md) mit Arduino #3000, Native #1436 und
Simulation #1956. Seitdem haben sich auf dem Integrationszweig nur
Aufgabenprotokolle geändert. Die [Empfangsprüfung](https://github.com/Nibbels/Repetier-Firmware/blob/928d2f3b610aca589d5f5f0e5727ab9db1d80895/research/task0032-ports/joint/wait_rxreview.md)
bindet elf Ergebnisse einschließlich der bisherigen 33 Berichte
zur Vorgeschichte. Der [Timer1-Nachweis](https://github.com/Nibbels/Repetier-Firmware/blob/928d2f3b610aca589d5f5f0e5727ab9db1d80895/research/task0032-ports/joint/wait_rxarm.md) ergänzt die
Z-Uhr, den Leerlauf und die ersten möglichen Warteeinträge auf
Arduino #2995. Der neue Vergleich mit #3000 betrifft die vier
vollständigen Druckfahrten. Im aktuellen Durchgang bestanden
1.200 lokale Tests in `joint`. Aus dem vorigen Durchgang gelten
weiterhin 58 Tests in `solo_auto` und acht für die Advance-Rechnungen. Die Firmware blieb unverändert.

A bis D können parallel geprüft werden. Als anfängliche Orientierung dienen
45, 25, 20 und 10 Prozent des Aufwands. Sobald ein Befund die nächste
Entscheidung ändert, hat dieser Vorrang. Die Integration verantwortet
weiterhin allein 0032/0039. Kleine zusammenhängende Commits sichern
Zwischenergebnisse. Änderungen an der Firmware nur bei belegtem Bedarf,
dann die vorgeschriebene CI am genauen Integrationsstand auswerten.
Neue Funktionen, allgemeine Aufräumarbeiten und weitere reine
Geschwindigkeitsversuche warten.

## Wann ein Punkt erledigt ist

* Für jeden Befund das betroffene H-Kriterium, Programm, Eingaben,
  Voraussetzungen, Beleg und Restfrage angeben. Zwischen Messung,
  bedingtem Nachweis und allgemeiner Aussage unterscheiden.
* Bei Zeitfragen zuerst den gemeinsamen Ausführungspfad prüfen. Kann
  der Zustand entstehen, die Frist belegen oder einen reproduzierbaren
  Gegenfall sichern. Weder ein grüner Einzeltest noch ein im Modell
  vorbereiteter Byteverlust entscheidet die Erreichbarkeit ab Start.
* Für H2 bleibt nach der ersten Empfangslücke der weitere Verlauf offen.
  Dazu gehören Z- und E-Übergänge, Vorgänger und Verschachtelung,
  ADC, PWM, Vordergrund, Heizfreigaben, Watchdog, Puffergrenzen und
  Wiederanlauf. Timer0 muss seinen Überlauf in weniger als 16.384
  Takten quittieren. Die längste zusammenhängende Sperrzeit und das
  Verhalten bei aussetzendem Host gehören in denselben Nachweis.
* Vor Wiederholung prüfen, ob Programm, Werkzeuge, Eingaben und
  Annahmen gleich geblieben sind. Bei Änderungen betroffene Nachweise
  neu führen. Ferner gelten die [CI-Regeln](../TASKS.md#firmware-pr-checks).
  Ein Abschlussbericht nennt geschlossene Kriterien, verbleibende
  Bedingungen und nächste Entscheidung. Paar- und Testzahlen beschreiben
  den Umfang einzelner Prüfungen.

## Erster Test am Gerät

Der [bisherige Vorbehalt](Task0032-98-start.md#entscheidung-für-den-ersten-kaltversuch)
bleibt bestehen. Die Stufen sind Planung und geben keine Geräteaktion frei.

| Stufe | Umfang | Stand |
|---|---|---|
| T0 | Rückkehr zur bisherigen Firmware, interne Einstellungen und externe Bettgitter getrennt sichern und prüfen. Board, Bootloader, X4, freies X8, Sensor und Kühlung abgleichen. | Offen. Der frühere 4-KiB-Leseversuch erreichte am Referenzloader nur 2.048 Adressen. Zwei andere Lesefolgen erreichten alle 4.096. Im Modell mit leerem internem EEPROM wurden alle zehn externen Format-10-Kennungen vor der ersten Hosteingabe entwertet. |
| T1 | Beaufsichtigter Kaltstart mit Startmeldungen, Anzeige, Identität und Messwerten, ohne automatische Hostverbindung, Heizauftrag oder Bewegung. | Im Modell geprüft. X44 startet auf Off. Nach Speicherung blieb Auto beim Neustart erhalten. T0, Prüfung des gewählten Programms und gesonderte Zustimmung zum Geräteversuch stehen aus. |
| T2 | Verbindung mit Repetier-Server, ohne Altauftrag oder Wiederaufnahme. | Zurückgestellt |
| T3 | Beaufsichtigte Bewegung. | Zurückgestellt |
| T4 | Heizbetrieb und Extruder. | Zurückgestellt |
| T5 | Erster Testdruck. | Zurückgestellt |

Die Reparaturprüfung auf #3000 erreichte nach drei Durchgängen keine
neuen Speicherbilder mehr. Alle 315 Zustände blieben gesperrt, X44
blieb aus. Die getrennte Hostprüfung deckt 646.656 Varianten mit einem
zuletzt veränderten Byte ab. Das belegt keine Wiederherstellung am Gerät.

Keine Stufe gibt die folgende automatisch frei. Auch ein abgeschlossener
Solo-Nachweis ersetzt weder die spätere Geräteabnahme noch 0036.
