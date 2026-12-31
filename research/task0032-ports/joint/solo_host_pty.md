# RF2000-X44 · Repetier-Server 1.4.18 am virtuellen Anschluss

[Serverlauf 2](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52994522534/job/164085186262)
auf [ccee71a9](https://github.com/Nibbels/Repetier-Firmware/commit/ccee71a97c6586a79c2b7881176094026c9254b8)
bestand in vier getrennten, flüchtigen Containern. Der Linux-Server
sah eine synthetische Gegenstelle mit der [Identität von #2995](solo_host_identity.md).
Die [Messung](solo_host_pty.py) nutzte das mitgelieferte Projektprofil,
umgestellt auf Repetier-Firmware und PTY, mit 250.000 Baud und 127 Byte.
Das Verbindungsskript enthielt die [Kontur ab X33,17](solo_contour_job.md)
mit 16 Schichten. Die Anzeige der IP-Adresse war deaktiviert.
Es wurde kein Profil vom Drucker oder Raspberry Pi eingelesen.

## Format und Sendefenster

In jedem Lauf sendete der Server alle **209 G1 als Binary V1**.
Alle Feldmasken, Nummern, Fließkommawerte und Fletcher-Summen stimmten.
17 Fahrten ohne E zu 15 Byte und 192 mit E zu 19 Byte ergeben
3.903 Byte. In der früheren V2-Folge waren es 4.530 Byte für dieselben
Bewegungen. Ein mitgeteiltes REPETIER_PROTOCOL 3 legt das Format
einzelner Befehle nicht fest.

| Einstellung | Offene Befehle bei fehlender Quittung N48 | Vor / nach busy in Byte | M105 nach G1 Nummer im Auftrag |
|---|---|---|---|
| Ping-Pong an, Maximum 0 | N48 | 19 / 19 | 38, 87, 137, 186 |
| Ping-Pong aus, Maximum 0 | N48 bis N52 | 95 / 95 | 42, 92, 142, 192 |
| Ping-Pong aus, Maximum 6 | N48 bis N52 | 95 / 95 | 42, 92, 142, 192 |
| Wie oben, Prüfsummenfehler gemeldet | N48 bis N52 | 95 / 95 | 41, 91, 141, 191 |

Der Empfänger hielt die Quittung jeweils 120 ms vor und nach
`busy: processing` zurück. Die Zahl der gesendeten Bytes blieb dabei
gleich. Fünf offene Befehle sind eine Beobachtung in diesem Fenster.
Die [sechs offenen V1-Befehle](solo_server_window.md) bleiben als
zusätzlicher Lastfall sinnvoll.

In der letzten Variante meldete das Gegenstück einen Prüfsummenfehler
und forderte N48 erneut an. Nach 64 Nullbytes kamen N48 bis N52
bytegleich wieder. Die erste vollständige Wiederholungszeile lag
17,160 ms nach Beginn der Anforderung vor. Dies ist ein einzelner
PTY-Messwert. Die Quittungen bei G1 waren künstlich um jeweils
20 ms verzögert, damit periodische Statusanfragen im Versuch auftreten.
Die Lage der Anfragen kann sich bei erneutem Start ändern.

Der Server sendete vor dem Auftrag N15 M114, dann den ersten G1
als N16. Am Ende kam N229 M400 als nummeriertes ASCII mit Prüfsumme,
N230 M114 und N231 M104 S0 in V1. Alle vier M105 im jeweiligen
Bewegungsabschnitt verwendeten V1. Der [erste Lauf](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52994345492)
hatte G92 E0 aus der Initialisierung als ersten G1 behandelt.
Der Prüfer unterscheidet die Operationen jetzt ausdrücklich.

## Aussagegrenze

Der [Workflow](../../../.github/workflows/task0032-x44-server.yml)
prüft das unveränderte Herstellerpaket und die ausführbare Datei
anhand ihrer SHA-256-Werte. Die Installation entfällt. Nur der
virtuelle Anschluss ist vorhanden. Es gibt keine externe
Netzverbindung im Servercontainer. Position, Temperatur und ACK-Zeiten
werden vorgegeben. Die Messung belegt Hostverhalten bei diesem
Verbindungsskript. Auswirkungen des Spoolers, reale USB-Laufzeiten
und Einstellungen der konkreten Installation sind damit offen.

## Wiederholung mit frühen Antworten aus dem AVR-Modell

[Serverlauf 3](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52995167975/job/164087385229)
übernahm zusätzlich das anfängliche Ausbleiben der Temperaturzeile
und die Rückmeldungen zu M220 und M221 aus dem
[Verbindungsversuch](solo_host_start.md). Der erste Befehl bildet
im Serverversuch den Zeitnullpunkt für die Temperaturunterdrückung.
Alle vier Profile erreichten M400, M114 und M104 S0. Das Format aller
209 Bewegungen, die Größe der Fenster an N48 und die unveränderte
Wiederholung der fünf offenen Zeilen blieben gleich. Bis zur ersten
vollständigen Wiederholung vergingen hier 17,262 ms. Die vier M105
lagen zum Teil an anderen Stellen. In beiden gepufferten Läufen ohne
Fehler beantwortete die Gegenstelle nur zwei davon mit Temperaturdaten.
Alle bekamen ihre nummerierte Quittung. Die folgenden AVR-Versuche
verwenden die festgehaltenen Befehlsfolgen aus Lauf 2.
