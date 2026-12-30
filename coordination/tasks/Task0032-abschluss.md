# 0032 und 0039 gemeinsam abschließen

**RF2000 Solo · 30.12.2026 · H1 bis H4 offen · Druckerversuch zurückgestellt.**
Erstes Ziel ist das Standardprogramm RF2000-X44 mit einem Hotend.
X44 Auto mit Volcano ist die erste Konfiguration, X19 On eine Einstellung
desselben Programms. Die [Abnahmekriterien in 0032](Task0032.md#h-completion-gate--all-open-until-exact-image-closure)
bleiben verbindlich. Die Varianten RF1000 und Dual folgen getrennt.
Die gemeinsamen Builds und Regressionstests laufen wie bisher.

## Nächste Entscheidungen

**Der gemeinsame Zeitnachweis bleibt der Engpass.** An den beiden
direkten Interruptsperren fehlen noch Aussagen über das gemeinsame
Auftreten von Abschaltung, Z-Probe und Byteende. Für die beobachteten
frühen Timer1-Aufrufe ist die Auswahl des Sendeinterrupts geklärt.
Die Modellläufe ersetzen keine Abnahme am Drucker.

| Bereich | Was bereits belegt ist | Woran der nächste Schritt gemessen wird |
|---|---|---|
| A · H2 · Zeitverhalten | [Die vier Fahrten](Task0032-auto.md#senderegister-und-bytephase) erklären alle 722 langen inneren X-Schritte mit aktiviertem TX. Bei den drei verbliebenen Kombinationen ist der Eintritt vor CLI unter den bisherigen Zeitgrenzen abgedeckt. | [Die zwei direkten Sperren](Task0032-auto.md#zwei-direkte-sperren) bei `0x1168a` und `0x27812` mit wirklicher Paketphase, vorherigem COMPB und Z-Probe zusammenführen. Daraufhin die Folge bis zum erneuten Abbau des Rückstands prüfen. |
| B · H1 · Bewegung und Extruder | [Advance bei wechselndem Fluss](Task0032-auto.md#e-grundmenge-bei-wechselndem-fluss) begrenzt den Rückstand der Grundmenge auf elf Schritte. Für den gehaltenen Einzelschritt ist die Strecke bis zur Deckung bei fortgesetztem Profil begrenzt. | Dienstzeiten unter gemeinsamer Last, Richtungswechsel, Pause und Zeitpunkt der Entleerung belegen. [Bremsung, Nachschub, Gruppierung und Zahlenbereiche](Task0032-solo-groups.md#folgerung-für-den-abschluss) mit den zulässigen Abweichungen abgleichen. |
| C · H3 · Bauwege und Start | [P0, Stack, Recovery, vier Linkläufe und sechs Watchdog-Neustarts](Task0032-solo-audit.md) sind an #3000 und #1436 nachgeprüft. 720 Byte rechnerische SRAM-Reserve unter den geprüften Annahmen. | Den unabhängigen lokalen CMake-Neubau vom älteren Vergleich trennen. Alle Nachweise an die endgültig gewählten Bilder und Eingaben binden. |
| C · H4 · Aufräumen und Übergabe | [Die Testnutzer und 512 Abhängigkeitslisten](Task0032-solo-audit.md#h4--welche-prüfungen-erhalten-bleiben) sind verglichen. | Benötigte Tests und Belege erhalten, jede Ablösung einzeln prüfen und die gemeinsame Abnahme mit [0039](Task0039.md) dokumentieren. |
| D · Kaltstart vorbereiten | [Start, Bedienung und Sicherungsgrenzen](https://github.com/Nibbels/Repetier-Firmware/blob/a004b764656af50fcb8c1368e579310c5bfbe67a/research/task0032-ports/joint/wait_coldpair.md) im Modell geprüft. | T0 am konkreten Gerät und Entscheidung über T1 bleiben offen. |

### Reihenfolge für H2

1. Für einen TX bei `0xe802` zuerst das Senderegister und die wirkliche
   Zeitlage der Eingangsbytes prüfen. Bei gleicher Phase braucht ein
   wiederholter TX mit Empfangsüberschneidung unter den nachgewiesenen
   Bedingungen einen späten COMPB. Fehlt er, entfällt dieser Ablauf.
2. Ersten und wiederholten TX getrennt untersuchen. Bei COMPB die Synchronisierung
   der Heizprobe und den Zeitpunkt des letzten COMPA prüfen.
   Für direkte Sperren die [Bytefristen](Task0032-auto.md#zwei-direkte-sperren)
   je Aufrufer anwenden. Verschobene Bytephasen und Neufreigaben
   erhalten eigene Grenzen. Bei nicht erfüllter Frist den Ablauf bis
   zu einem erreichbaren Start zurückverfolgen.
3. Die Abläufe ab Start und bei unterbrochenem Nachschub, die leere Queue
   mit Z-Korrektur und die Prüfungen nach der ersten Empfangslücke
   zusammenführen. Den Status von H2 erst anhand des gesamten
   [Abnahmekriteriums](Task0032.md#h-completion-gate--all-open-until-exact-image-closure)
   ändern.

Die letzte gemeinsame CI für die Integration bleibt
[`c48c392c`](Task0032-auto.md) mit Arduino #3000, Native #1436 und
Simulation #1956. Seitdem haben sich auf dem Integrationszweig nur
Aufgabenprotokolle geändert. Die neuen Bewegungs- und UART-Befunde
beziehen sich auf die gesicherte Arduino-Referenz #2995. Eine Übertragung
auf #3000 erfordert jeweils einen eigenen Abgleich. Der ergänzende
Prüflauf umfasst 954 Tests in `joint`, 58 in `solo_auto` und acht für
die neuen Advance-Rechnungen. Die Firmware blieb unverändert.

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
