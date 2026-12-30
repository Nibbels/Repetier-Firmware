# 0032 und 0039 gemeinsam abschließen

**RF2000 Solo · 30.12.2026 · H1 bis H4 offen · Druckerversuch zurückgestellt.**
Erstes Ziel ist das Standardprogramm RF2000-X44 mit einem Hotend.
X44 Auto mit Volcano ist die erste Konfiguration, X19 On eine Einstellung
desselben Programms. Die [Abnahmekriterien in 0032](Task0032.md#h-completion-gate--all-open-until-exact-image-closure)
bleiben verbindlich. Die Varianten RF1000 und Dual folgen getrennt.
Die gemeinsamen Builds und Regressionstests laufen wie bisher.

## Nächste Entscheidungen

| Bereich | Was bereits belegt ist | Woran der nächste Schritt gemessen wird |
|---|---|---|
| A · H2 · Zeitverhalten | [Vier Fahrten](Task0032-auto.md#statusuhren-und-timer1-während-der-x-bewegung) mit je 5.734 empfangenen Bytes. Bei 26 Besuchen offener Paare war TX deaktiviert. Bei den 360 TX-Diensten an den 14 überwachten Stellen endete kein RX-Byte. | Für den langen inneren X-Schritt die drei Fälle bei `0xe802` nach Aufrufer und wirklichem Folgedienst trennen. Danach für die frühen Wiedereintritte prüfen, wann TX tatsächlich gewählt werden kann. |
| B · H1 · Bewegung und Extruder | [Fahrten, E-Saldo und verworfene Varianten](Task0032-solo-groups.md). Der Einzelschritt bleibt die Referenz. 98 mm/s ist der angeforderte Prüfpunkt. | Die Grenzen für E-Buchungen mit den realen Schrittzahlen, Faktoren und Übergaben verbinden. Zulässige Verzögerung, Richtung, Nachschub, Bremsung, Takt, Gruppierung und Zahlenbereiche jeweils mit Beleg oder konkreter Lücke festhalten. |
| C · H3 und H4 · Programmstand | [Bauwege und P0](Task0032-auto.md#eingaben-und-abgleich) sind für die zugeordneten Programme geprüft. | Gültigkeit am letzten Programm, Start und Recovery, Stack, IRQ-Annahmen und verbleibende Werkzeugnutzer unabhängig abgleichen. Pflichtfälle vor jeder Ablösung erhalten. [0039](Task0039.md) gemeinsam abnehmen. |
| D · Kaltstart vorbereiten | [Startmodell und Sicherungsgrenzen](Task0032-98-kaltstart.md) liegen vor. | T0 und T1 vorab am Rechner prüfen. Offene Punkte am konkreten Gerät und die Entscheidung über den Versuch getrennt ausweisen. |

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
| T0 | Rückkehr zur bisherigen Firmware, interne Einstellungen und externe Bettgitter getrennt sichern und prüfen. Board, Bootloader, X4, freies X8, Sensor und Kühlung abgleichen. | Offen. Im Modell bildete ein 4.096-Byte-Dump nur 2.048 verschiedene Adressen ab. Externe Markierungen können schon vor Dialogbestätigung verändert werden. |
| T1 | Beaufsichtigter Kaltstart mit Startmeldungen, Anzeige, Identität und Messwerten, ohne automatische Hostverbindung, Heizauftrag oder Bewegung. | Nur Vorbereitung. T0, Prüfung des gewählten Programms und gesonderte Zustimmung zum Geräteversuch stehen aus. |
| T2 | Verbindung mit Repetier-Server, ohne Altauftrag oder Wiederaufnahme. | Zurückgestellt |
| T3 | Beaufsichtigte Bewegung. | Zurückgestellt |
| T4 | Heizbetrieb und Extruder. | Zurückgestellt |
| T5 | Erster Testdruck. | Zurückgestellt |

Keine Stufe gibt die folgende automatisch frei. Auch ein abgeschlossener
Solo-Nachweis ersetzt weder die spätere Geräteabnahme noch 0036.
