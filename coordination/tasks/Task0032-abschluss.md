# 0032 und 0039 gemeinsam abschließen

**RF2000 Solo · 31.12.2026 · H1 bis H4 offen · Druckerversuch zurückgestellt.**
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
ASCII-Blocks. Für den festen Start ist das [Teilziel ASCII](https://github.com/Nibbels/Repetier-Firmware/blob/b5cadc5e51939cb93001fea837df8431fe9421e6/research/task0032-ports/joint/wait_rxprefix.md)
erreicht. Alle vier G28-Bytes und alle 64 weiteren Bytes sind im
jeweils geprüften Profil abgedeckt. Bei den letzten fünf Positionen
als erstes wartendes Byte genügen höchstens 1.276 Takte.

**Die erste V2-Sendefolge ist abgedeckt.** Unter den [Bedingungen
der Übergabe](https://github.com/Nibbels/Repetier-Firmware/blob/b5cadc5e51939cb93001fea837df8431fe9421e6/research/task0032-ports/joint/wait_rxhandoff.md) und mit ausgeglichener Korrektur
halten die [110 Bytes N15 bis N19](https://github.com/Nibbels/Repetier-Firmware/blob/b5cadc5e51939cb93001fea837df8431fe9421e6/research/task0032-ports/joint/wait_rxnext.md) die Lesefrist ein.
Die [Fortsetzung](https://github.com/Nibbels/Repetier-Firmware/blob/a7cf9a321e9b412f3aa4c7d6a7e9ed47bdaea4da/research/task0032-ports/joint/wait_rxwaiting.md) verwendet zusätzlich
den Timer1-Verlauf bis zum Ende von N19. Sie reicht einschließlich
Temperaturtick bis zum ersten regulären Vergleich. Der
[Wecknachweis](https://github.com/Nibbels/Repetier-Firmware/blob/d27b297022b73a16081946e54ef2c177379547b8/research/task0032-ports/joint/wait_rxsettle.md) erfasst N29. Mit dem veröffentlichten
X/E-Segment N15 und abgeschlossener Temperaturverwaltung reicht die
[Aktivierung](https://github.com/Nibbels/Repetier-Firmware/blob/d27b297022b73a16081946e54ef2c177379547b8/research/task0032-ports/joint/wait_rxengage.md) bis zum Byteende C + 942.889, in den vier
Sendefolgen bis Ende N35. Mit dem belegten Ring und den
gebundenen DMS- und Temperaturwerten erweitert sich die
[gemeinsame Rechnung](Task0032-auto.md#beschleunigung-von-n15-und-empfang-bis-n44)
bis C + 1.973.082. Das sind 660 V2-Bytes bis Ende N44.
Mit [Konstantfahrt, Bremsung und Richtungswechsel](Task0032-auto.md#gemeinsame-lesefrist-von-n45-bis-n61)
sind weitere 374 Bytes abgedeckt. Bei N45 reichen selbst mit dem
ADC-Termin B27456 und dem Überlauf O7493 für die erste Lesung
1.259 von 1.279 Takten. Die [nächsten 88 Bytes](Task0032-auto.md#empfang-im-raster-von-n17-bis-n19)
fallen in die Bewegungen N17 bis N19. [Ab N66](Task0032-auto.md#temperaturdienst-und-empfang-von-n66-bis-n106)
sind weitere 902 Bytes bis N106 abgedeckt. Die
[131 folgenden Pakete](Task0032-auto.md#gemeinsamer-empfang-von-n107-bis-n237)
bringen den bedingten Nachweis auf Arduino #2995 bis zum
[Ende des gemeinsamen Abschnitts bei N237](https://github.com/Nibbels/Repetier-Firmware/blob/9e2f0b8f64f4eabef1b2a635e8c1bdc379744531/research/task0032-ports/joint/wait_rxlastspan.md).
Zu den 4.906 gemeinsamen Bytes kommen ab N238 je 760 hinzu.
Damit sind **alle 5.666 V2-Bytes je Referenzfahrt** unter den
[jeweiligen Eingangsbedingungen](Task0032-auto.md#vier-eingänge-ab-n238)
erfasst. Im letzten Abschnitt ist N269 bei 200 ms mit vier
Takten Reserve am engsten. Die alternative Rechnung mit früherem
Temperaturdienst bei 275 ms erreicht die Grenze von 1.279 Takten.
Bei [500 ms ab N238](Task0032-auto.md#wiederanlauf-aus-dem-zustand-vor-n238)
genügt im geprüften Profil ein Eingang für alle 330 Bytes bis
N252. Die Rechnung lässt dort 52 Takte bis zur ersten Lesefrist.
Der [Übergang über B34604](Task0032-auto.md#verschobene-starts-bis-n243-und-erster-x-puls-nach-n253)
deckt unter einer weiteren Zeitbedingung auch N253 und die erste
steigende X-Flanke ab. Bei 275 ms sind alle 640 Startlagen
einschließlich der 95 frühen X8108-Fälle bedingt abgedeckt.
Der Ausschluss früherer Transportfehler über den gesamten Auftrag
bleibt offen.

| Bereich | Was bereits belegt ist | Woran der nächste Schritt gemessen wird |
|---|---|---|
| A · H2 · Zeitverhalten | [Beide direkten Sperren](Task0032-auto.md#zwei-direkte-sperren) bei TX an `0xe802` sind bedingt abgedeckt. Im Profil entfällt der Einstellungsfehler. Für den [Transportstopp](Task0032-auto.md#wann-ein-transportstopp-den-ersten-fehler-erklären-kann) sind die drei Auslöser bis zum ersten Fehler getrennt. | Die [Eingangsbedingungen der 128 Folgen](Task0032-auto.md#vier-eingänge-ab-n238) aus den vorherigen Abschnitten herleiten. Andere Zeitlagen und den realen Host prüfen. |
| B · H1 · Bewegung und Extruder | [Advance bei wechselndem Fluss](Task0032-auto.md#e-grundmenge-bei-wechselndem-fluss) begrenzt den Rückstand der Grundmenge auf elf Schritte. Für den gehaltenen Einzelschritt ist die Strecke bis zur Deckung bei fortgesetztem Profil begrenzt. Die vier E-Grundschritte von N15, [zwei Vorhaltspulse beim Richtungswechsel](https://github.com/Nibbels/Repetier-Firmware/blob/9d74f59de87b3301d059eef69725bbf35ecc082d/research/task0032-ports/joint/wait_rxjoinservice.md) und [sieben Freigaben in N16](https://github.com/Nibbels/Repetier-Firmware/blob/9d74f59de87b3301d059eef69725bbf35ecc082d/research/task0032-ports/joint/wait_rxn16.md) sind für die geprüfte Fahrt belegt. Am [stehenden X-Ende](Task0032-auto.md#e-pulse-am-stehenden-x-ende) sind ausführbare Schritte in 52.881 Takten erledigt. Alle vier Kurzfahrten erfüllen die [Endrate für 25.193 Takte ab Freigabe](Task0032-auto.md#letzter-e-schritt-bei-neutralem-fluss) bei neutralem Fluss. | Bei gemischten Linien und 80 mm die Raten prüfen. Für andere Lasten die Dauer bis zur Entleerung und den durchgehenden E-Dienst klären. [Bremsung, Nachschub, Gruppierung und Zahlenbereiche](Task0032-solo-groups.md#folgerung-für-den-abschluss) mit den zulässigen Abweichungen abgleichen. |
| C · H3 · Bauwege und Start | [P0, Stack, Recovery, vier Linkläufe und sechs Watchdog-Neustarts](Task0032-solo-audit.md) sind an #3000 und #1436 nachgeprüft. 720 Byte rechnerische SRAM-Reserve unter den geprüften Annahmen. | Den unabhängigen lokalen CMake-Neubau vom älteren Vergleich trennen. Alle Nachweise an die endgültig gewählten Bilder und Eingaben binden. |
| C · H4 · Aufräumen und Übergabe | [Die Testnutzer und 512 Abhängigkeitslisten](Task0032-solo-audit.md#h4--welche-prüfungen-erhalten-bleiben) sind verglichen. | Benötigte Tests und Belege erhalten, jede Ablösung einzeln prüfen und die gemeinsame Abnahme mit [0039](Task0039.md) dokumentieren. |
| D · Kaltstart vorbereiten | [Start, Bedienung und Sicherungsgrenzen](https://github.com/Nibbels/Repetier-Firmware/blob/a004b764656af50fcb8c1368e579310c5bfbe67a/research/task0032-ports/joint/wait_coldpair.md) im Modell geprüft. | T0 am konkreten Gerät und Entscheidung über T1 bleiben offen. |

### Reihenfolge für H2

1. Die [automatische Rechnung für N238 bis N273](https://github.com/Nibbels/Repetier-Firmware/blob/e6a73e0e2c54247b83e054476ece5414fb4c40d7/research/task0032-ports/joint/wait_rxforkcheck.md)
   umfasst alle vier Wiederanläufe. Die [Zeitgrenzen](Task0032-auto.md#verschobene-starts-bis-n243-und-erster-x-puls-nach-n253)
   bei 275 ms für X8093, X8103, X8106 und X8108 aus dem früheren
   Verlauf herleiten. Bei X8108 zuerst die untere Grenze relativ
   zum verschobenen Byteende prüfen. Bei 500 ms den Zeitpunkt der
   ersten Warteentnahme begrenzen und von der ersten X-Flanke bis
   zum [Eingang vor X8171 bei N254](https://github.com/Nibbels/Repetier-Firmware/blob/10a5126835c2d792382c24f4e9667039332c440e/research/task0032-ports/joint/wait_rxforkidleup.md)
   insbesondere E-Vorhalt und Abschalten herleiten. Die übrigen
   Sendelücken einschließlich der Fälle mit offener Z-Korrektur
   weiter absichern.
2. Die Eingangsbedingungen für andere Zeitlagen prüfen. Für N45
   entfällt die frühere Zusatzannahme von höchstens 512 TX-Diensten
   durch die [beobachtete Rückkehr nach X457](https://github.com/Nibbels/Repetier-Firmware/blob/9d74f59de87b3301d059eef69725bbf35ecc082d/research/task0032-ports/joint/wait_rxcruisecut.md).
   Für abweichende Abläufe bleiben die
   [Voraussetzungen des ersten Fehlers](https://github.com/Nibbels/Repetier-Firmware/blob/9d74f59de87b3301d059eef69725bbf35ecc082d/research/task0032-ports/joint/wait_rxreview.md)
   und die [direkte Rechnung mit TCNT1 und Z-Zeitbasis](https://github.com/Nibbels/Repetier-Firmware/blob/38e961aa4bf781154acafbf703b9b5ff0c88fe22/research/task0032-ports/joint/wait_activepair.md)
   relevant. Die vollständige Dienstgeschichte, Statusausgaben und
   das Sendefenster des realen Repetier-Servers bleiben offen.
3. Empfang über Temperaturverwaltung, Anzeige und Rückkehr in frühere
   Aufrufer hinweg prüfen. Leere Queue mit offener Z-Korrektur,
   unterbrochener Nachschub sowie andere Befehle und Heizprofile
   bleiben eigene Fälle in H2. Den Status erst anhand des gesamten
   [Abnahmekriteriums](Task0032.md#h-completion-gate--all-open-until-exact-image-closure)
   ändern.

Die letzte gemeinsame CI für die Integration bleibt
[`c48c392c`](Task0032-auto.md) mit Arduino #3000, Native #1436 und
Simulation #1956. Seitdem haben sich auf dem Integrationszweig nur
Aufgabenprotokolle geändert. Die [gemeinsame ASCII-Prüfung](https://github.com/Nibbels/Repetier-Firmware/blob/b5cadc5e51939cb93001fea837df8431fe9421e6/research/task0032-ports/joint/wait_rxprefix.md)
bindet 14 Berichte. Im [Vergleich der Z-Eingänge](https://github.com/Nibbels/Repetier-Firmware/blob/b5cadc5e51939cb93001fea837df8431fe9421e6/research/task0032-ports/joint/wait_rxcurrent.md)
stimmen auf #2995 und #3000 die Lesezeiten aller 73.728 Pfade
überein. Der [Speichervergleich](https://github.com/Nibbels/Repetier-Firmware/blob/b5cadc5e51939cb93001fea837df8431fe9421e6/research/task0032-ports/joint/wait_rxstate.md) bestätigt im
Referenzlauf auf #2995 die 149 Planerbytes und die erste Entnahme.
Die statischen Grenzen bleiben bildgebunden. Auf dem
[Prüferstand 10a51268](https://github.com/Nibbels/Repetier-Firmware/commit/10a5126835c2d792382c24f4e9667039332c440e)
bestanden 2.057 lokale Tests in `joint`, 27 in `advance` und
58 in `solo_auto`. Die Firmware blieb unverändert.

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
