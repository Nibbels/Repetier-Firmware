# Task0032 und Task0039 · Übergabe an vier Chats

Stand 02.01.2027. Die vier früheren Chats werden durch
**einen alleinigen Chat für 0032/0039** ersetzt. Er übernimmt die
Integrationsrolle von A und führt die offenen Prüffragen aller
Bereiche selbst fort. B, C und D sind pausiert. Die nachfolgenden
Aufträge und Arbeitsregeln beschreiben die historische Aufteilung;
die Branches und gepinnten Befunde bleiben als Forschungsgrundlage
erhalten. Kein erneuter Start der drei Teilchats und keine
Unteragenten im aktuellen Auftrag.

Zum Wiedereinstieg die [Arbeitsweise für H1 und H2](Task0032-abschluss.md#arbeitsweise-für-h1-und-h2) lesen.
Der Arbeitsvorrat unten verlinkt vorhandene Nachweise. Nur die für
die offene Bedingung benötigten Details nachlesen.

**Stand der Integration.** Vor neuen Programmläufen den
[A-Status](https://github.com/Nibbels/Repetier-Firmware/blob/task/Task0032-rf2000-single/research/task0032-ports/parallel/a/STATUS.md)
abgleichen. [f37aed6b](Task0032-abschluss.md#schichtstand-f37aed6b) enthält
die ECMP-Korrektur, die Bestätigung nach Z-Hub und den gespeicherten
Übergang. A hat [die drei Übergaben](Task0032-abschluss.md#abgleich-der-drei-übergaben)
auf den neuen Programmstand bezogen. Die [Abnahme von H3](Task0032-solo-audit.md#h3-für-rf2000-x44-auf-64cd6eef)
verknüpft #3006/#1442 mit den identischen Programmen in #3007/#1443. Für den Werkzeugwechsel sind keine weiteren
Druckfahrten von B, C oder D beauftragt.
Die Eingaben unter Punkt 2 bleiben als Vergleich erhalten.

**Gemeinsame Entscheidung.** A hat [B d9390045](https://github.com/Nibbels/Repetier-Firmware/blob/d9390045f541f077a711130020d97b95c3238bcf/research/task0032-ports/parallel/b/STATUS.md),
[C 8602cc7f](https://github.com/Nibbels/Repetier-Firmware/blob/8602cc7fa1dae243e10ff3ad468abf8cb02908a9/research/task0032-ports/parallel/c/STATUS.md) und [D cba02d1b](https://github.com/Nibbels/Repetier-Firmware/blob/cba02d1b960f84ca32a2f83df1a748c66e188fcc/research/task0032-ports/parallel/d/STATUS.md)
im [aktuellen Abschlussplan](Task0032-abschluss.md#abnahmeentscheidung-für-solo)
zusammengeführt. [A 687eefb2](https://github.com/Nibbels/Repetier-Firmware/blob/687eefb2977a9cb8be52cda8f449418c4f0293c0/research/task0032-ports/parallel/a/STATUS.md) enthält
die gemeinsame Zeitrechnung einschließlich der zehn Enden bei M400.
H1 und H2 bleiben für die dort genannten Zeitlagen offen. H4
behält die benötigten Belege und wartet auf die gemeinsame Abnahme.
Vor weiteren Arbeiten das gewählte Paar #3007/#1443 verwenden.

**Arbeitsvorrat.** Die neueren Ergebnisse sind im
[Abschlussplan](Task0032-abschluss.md#reglerkopf-vor-n59) und
[A-Status](https://github.com/Nibbels/Repetier-Firmware/blob/task/Task0032-rf2000-single/research/task0032-ports/parallel/a/STATUS.md)
gesichert. Von 58 Reglereintritten der 16 C-Folgen liegen
45 vor N59-Aufruf (aktives reines Z oder leer), 13 ab N59
(6 Z, 7 X). Die spätere X/TX-Kombination fehlt in allen
diesen konkreten Eintrittszuständen. Der erste R0-Regler ist
über die 640 einzelnen Startphasen bis zum Watchdog-Aufruf
erneut ausgeführt; die sieben offenen Pufferbytes am
RX-Schnitt sind im [Nachlauf](https://github.com/Nibbels/Repetier-Firmware/blob/8180d397c32c85cddad6d19208dc1cedbf00bbfa/research/task0032-ports/parallel/a/reloc_reg_tail.md)
vollständig bis RX-RETI geprüft. [N138 bei aktiver X-Fahrt](Task0032-abschluss.md#n138-bei-aktiver-x-fahrt)
ist in 21.246 dichten Startlagen bis zur Watchdog-Rückkehr
auf beiden Bildern geprüft. [N197 mit E-Dienst und ADC](Task0032-abschluss.md#n197-mit-e-dienst-und-adc)
ergibt für 2.560 Lagen je 48.640 gelesene Bytes einschließlich
Nachlauf. Die engste Zweiergruppe endet 53 Takte vor dem dritten
Byteende. [Mit laufendem Bauteillüfter](Task0032-abschluss.md#n197-mit-laufendem-bauteillüfter)
sind weitere 12.160 Lagen je Bild geprüft. Mindestens 22 Takte
vor einem tatsächlich folgenden Byte, bedingt acht. Vier vollständige
Fortsetzungen mit gefüllter Queue enden ohne E- oder Z-Rest.
Bei [N55 bis N59 mit Lüfter](Task0032-abschluss.md#n55-bis-n59-mit-früher-lüfterfreigabe)
ergeben 46 Startzeiten 16 Anschlüsse und 30 erneute Anläufe.
[640 benachbarte Starts](Task0032-abschluss.md#das-letzte-byte-von-n58-im-parser)
zeigen, wie der Zeitpunkt des Registerzugriffs beim letzten Byte
von N58 die spätere Planerentscheidung beeinflusst.
[222 Reglerdurchläufe](Task0032-abschluss.md#regler-und-empfang-bei-b33248)
mit RX, TX und ADC enthalten drei verschiedene Reihenfolgen der
Messwertübernahme. [Sieben Fortsetzungen bis N62](Task0032-abschluss.md#wiederanlauf-bis-n62-und-zweiter-heizdienst)
prüfen beide Quittungsreihenfolgen und die wiederholte Y-Bahn.
[Bei verspätetem N88](Task0032-abschluss.md#n88-während-der-extrusion)
rückt N84 vor. Die Grenzfälle für B33632 und den zweiten Regler
liegen dadurch in getrennten Fenstern. [182.505 RX-Gruppen](Task0032-abschluss.md#gemeinsame-rx-grenzen-für-n58-und-n88)
sind nach Timerkosten und Restarbeit eingeordnet.
[Drei Fortsetzungen bis zum Abschalten](Task0032-abschluss.md#von-n88-bis-zum-abschalten)
belegen die acht Wiederholungen, 842 E-Schritte netto und den
getrennten Widerruf beider Heizfreigaben. In zehn Gruppen ab
N88 ist der Abstand zum benachbarten E-Dienst wesentlich.
Für H2 diese Bedingungen bei anderer Sendelage neu prüfen.

Für H1 gelten die [bedingte M400-Frist](Task0032-abschluss.md#endliche-restarbeit-nach-regulärem-queue-retirement)
und die [Rechnung zur flachen Folgefahrt](Task0032-abschluss.md#folgefahrt-nach-lower-und-m400)
einschließlich Veröffentlichung des neuen Z-Ziels und
E-Reservierung. [1.920 M400-Abläufe](Task0032-abschluss.md#m400-mit-neuer-z-korrektur)
erreichen bei eingesetzter Bedienung das korrekte Ende.
[Die AVR-Prüfung](https://github.com/Nibbels/Repetier-Firmware/blob/1ab709f3f802b14139e61a66f6d4b767ad326069/research/task0032-ports/parallel/a/reloc_lower_dir.md) schließt einen Widerruf
vor DIR bei neu aktivierter COMPA im regulären Z-Pfad aus.
[Mit laufendem Nachlauf](Task0032-abschluss.md#m400-mit-neuer-z-korrektur)
gilt das bei tatsächlicher Formabfrage ebenfalls. Bei erneutem
drain kann derselbe Vergleich auch auf dem kurzen Z-Pfad keinen
zweiten Widerruf vor DIR tragen. Beim [regulären letzten Bewegungsslot](Task0032-abschluss.md#letzter-bewegungsslot-vor-m400)
ist nach einem Widerruf vor DIR auch der alte Vergleich vor dem
nächsten Versuch abgearbeitet. 200 zusätzliche Funktionstests
mit vorab geändertem Offset. [Die acht Fortsetzungen
bis N61](Task0032-abschluss.md#e-buchungen-von-n59-bis-n61)
zeigen bei gefüllter Queue mindestens 42.395 Takte vom letzten
offenen Rückpuls nach N59 bis zur nächsten Grundbuchung.
Der [A-Status vom 02.01.](https://github.com/Nibbels/Repetier-Firmware/blob/6ca88e57ad9b97dcdd3d3f5fe8ac68ae4db2aef1/research/task0032-ports/parallel/a/STATUS.md)
verlinkt die Prüfer und ihre Eingaben.

H4 bleibt bis zur gemeinsamen
Abnahme offen. Nicht wieder in getrennte Chats aufteilen;
die gepinnten B/C/D-Befunde weiter verwenden.

## Gemeinsamer Start

1. Im Repository `Nibbels/Repetier-Firmware` den aktuellen Stand von
   `ai-firmware-review` prüfen. Dort [AGENTS.md](../../AGENTS.md),
   [TASKS.md](../TASKS.md), [Übergabe](../MANAGER_HANDOVER.md),
   [Modulreferenz](../../docs/firmware-worker-reference.md),
   [0032 einschließlich Abschnitt H](Task0032.md), [0039](Task0039.md),
   [Bewegungsgrenzen](Task0032-motion-domain.md) und den
   [aktuellen Abschlussplan](Task0032-abschluss.md) lesen. Relevante
   Mechanismusdokumente, offene PRs, Branches und Zuständigkeit abgleichen.
2. Ausgangsstand der Dokumentation vor der Aufteilung ist
   [a46790cf](https://github.com/Nibbels/Repetier-Firmware/commit/a46790cf2e1fd6a7b05d51d588e8bf1712cac7a4).
   Getestete Firmware ist [c48c392c](https://github.com/Nibbels/Repetier-Firmware/commit/c48c392c0f0d8cd2fa074e57079126c48d5ed70c).
   [Eingaben](Task0032-auto.md#eingaben-für-die-gemeinsame-abnahme-von-0032-und-0039)
   für Arduino #3000, Native #1436 und Simulation #1956 verwenden.
   Originalarchive und Prüfsummen abgleichen. Der Forschungsbranch
   liefert die Prüfer. Seine Firmwarequellen sind kein Ersatz für die
   getestete Version. Keine lokalen Dateien eines früheren Chats voraussetzen.
3. [Gemeinsame Forschungsbasis](https://github.com/Nibbels/Repetier-Firmware/tree/da1be9862c0d32691a700fae8f18ca82482cea24/research/task0032-ports)
   ist `da1be9862c0d32691a700fae8f18ca82482cea24`. B, C und D prüfen zuerst ihren Branch aus der Tabelle.
   Fehlt er, beim Start genau dort von diesem Commit abzweigen. Existiert
   er, Herkunft und letzten Stand prüfen und den eigenen Auftrag fortsetzen.
   Bei fremdem Inhalt keine Referenz überschreiben. Unabhängige Analyse
   parallel fortsetzen. Alle Chats können ohne Vorleistung der anderen beginnen.

| Chat | Forschungsbranch | Eigene Dateien unter `research/task0032-ports/` |
|---|---|---|
| A | `task/Task0032-rf2000-single` | `parallel/a/` |
| B | `task/Task0032-b-motion` | `parallel/b/` |
| C | `task/Task0032-c-transport` | `parallel/c/` |
| D | `task/Task0032-d-timing` | `parallel/d/` |

## Historische Zusammenarbeit der vier Chats

* Jeder Chat arbeitet autonom und darf unabhängige Teile an Unteragenten
  verteilen. Pro Chat koordiniert genau eine Instanz die Commits. Kleine
  überprüfbare Zwischenstände zeitnah per Fast-Forward sichern, vor jedem
  Schreiben den erwarteten Branchkopf abgleichen und danach zurücklesen.
  Kein Force-Push. Keine Rohspuren, CI-Archive oder Binärdateien in Git.
* Je Chat eine `STATUS.md` im eigenen Verzeichnis führen. Beim Start dort
  den übernommenen Umfang festhalten. Je Befund Programm und Eingaben,
  Zeitnull und Einheiten, Voraussetzungen, Ergebnis, Gegenprobe,
  reproduzierbaren Prüfer und offene Abhängigkeit nennen. Messung,
  bedingte Grenze und Gegenbeispiel trennen. Die Commit-ID ergibt sich
  aus Git. Bei Übernahme fremder Ergebnisse immer die gelesene SHA nennen.
* Andere Branches nur lesen. Bei Bedarf die Statusdateien auf GitHub
  prüfen. Sie ersetzen eine direkte Verbindung der Chats. Bei einem
  reproduzierbaren Defekt den kleinsten Auslöser, die Auswirkung und
  einen Regressionstest sofort im eigenen Branch sichern und im Status
  hervorheben. A prüft und integriert. B, C und D ändern weder Firmware
  noch gemeinsame Tests, Workflows oder Integrationsdokumente. Keine
  Forschungsbranches als Ganzes in die Integration übernehmen.
* Ziel ist RF2000-X44 mit einem Hotend, Volcano und Repetier-Server.
  Keine Geschwindigkeitsoptimierung und keine Mindestdatenrate.
  Bei 98 mm/s Soll sind im Modell [58,379 mm/s auf dem gewählten Paar](Task0032-motion-domain-working.md#rf2000-x44-on-arduino-3006-and-native-1442)
  erklärt. Die [sechs früheren V1-Konturen](https://github.com/Nibbels/Repetier-Firmware/blob/da1be9862c0d32691a700fae8f18ca82482cea24/research/task0032-ports/joint/solo_native_contours.md)
  sind ausgewertet. Wiederholen bei neuen Eingaben, konkreten
  Widersprüchen oder geändertem Programm. Einzelne Schritte nur verfolgen,
  wenn davon eine Grenze, ein Fehler oder eine kumulative Abweichung abhängt.
  RF1000 und Dual folgen später. Pflicht-CI bleibt bestehen.
  Kein Flashen, Hardwareversuch oder Release.

## Chat A · Integration und Gesamtabschluss

Du übernimmst 0032/0039 einschließlich der integrierten 0044-Anteile.
Nur du schreibst auf `ai-firmware-review`. Starte mit einem Abgleich
der offenen H1–H4-Kriterien, dem [Solo-Audit](Task0032-solo-audit.md)
und den noch ausstehenden Belegen für 0039. Kläre zuerst, welche
Annahmen B, C und D jeweils liefern müssen. Nutze die Wartezeit für
H3/H4, Herkunft, Ressourcen, Prüfabhängigkeiten und Aufbewahrung.

Führe die Beiträge auf derselben Zeitachse zusammen. Prüfe, ob
die von C erreichbaren Ankünfte mit den von B erreichbaren
E-Zuständen und den von D vorausgesetzten Timerständen **im selben
Ablauf** vereinbar sind. Löse zirkuläre Annahmen auf. Prüfe den ersten
möglichen Fehler ab Start und seine Folgen. H1–H4 bleiben bis zum
jeweils vollständigen Nachweis offen.

Übernimm belastbare Befunde mit stabilen Commitlinks in die
Aufgabenprotokolle. Repariere belegte Firmwarefehler gezielt, prüfe
die betroffenen Belege neu und beachte die vorgeschriebene CI auf dem
exakten neuen Stand. Eine geänderte Basis den anderen über den
A-Status mitteilen. Abschlussbericht mit Entscheidung je Kriterium,
Restbedingungen und getrennter Geräteabnahme.

## Chat B · Bewegung und Extrusion

Du bearbeitest H1. Lies [Betriebsgrenzen](Task0032-motion-domain-working.md),
[Bewegungsprofile](Task0032-solo-groups.md), [E-Dienst](https://github.com/Nibbels/Repetier-Firmware/blob/da1be9862c0d32691a700fae8f18ca82482cea24/research/task0032-ports/advance/solo_finish.md)
und [Intervallgrenzen](https://github.com/Nibbels/Repetier-Firmware/blob/da1be9862c0d32691a700fae8f18ca82482cea24/research/task0032-ports/advance/interval.md).
Beginne mit den offenen Mischfahrten. Bestimme, wann nach einer
Unterbrechung erstmals ein neuer Vorhalt oder eine Grundbuchung
entsteht. Nimm die frühere der beiden Möglichkeiten. Prüfe
Richtungswechsel, fortgesetzte Anforderung, gehaltene Einzelschritte,
Flussänderungen und den Übergang in die Entleerung bis M400.
Begründe, wann eine endliche Frist überhaupt gilt.

Liefere je Bewegungsklasse Grenzen für E-Saldo, Vorhalt, nächste
zulässige Bedienung und Entleerung samt benötigter Timerleistung.
Prüfe Schicht- und Konturbilanzen auf Drift. Übergib D die erreichbaren
E-Zustände beim Wiederanfahren und A die Bedingungen für H1.
Die Berechnung der tatsächlichen Interruptlatenz gehört D.

## Chat C · Transport und Nachschub

Du bearbeitest den Host- und Empfangsteil von H2. Lies den
[Serverversuch](Task0032-server-host.md), die [Wiederanläufe](https://github.com/Nibbels/Repetier-Firmware/blob/da1be9862c0d32691a700fae8f18ca82482cea24/research/task0032-ports/joint/solo_restart_six.md)
und die [offenen Übergänge](Task0032-auto.md#vier-eingänge-ab-n238).
Beginne mit Nachschub, der noch bei laufender Bewegung einsetzt.
Trenne das beobachtete Binary V1 des Servers von den bedingten
V2-Rechnungen. Im Versuch waren einschließlich M105 bis zu sechs
Befehle offen. Prüfe die Fälle mit Statusausgabe und Restbytes beim
Übergang zum Leerstand. Unterscheide verlorene Antworten,
fehlende Befehle, Prüfsummenfehler und echten UART-Überlauf.

Liefere für A und D zulässige Zeitfenster für RX und TX, Belegung,
Quittungen, Wiederholung und erstes abweichendes Byte. Gib die
Zeitpunkte von Empfang, Annahme und nutzbarer Bewegungsfortsetzung
getrennt an. Bei einem Halt zählt die letzte sichere Entscheidung
des Planers. Begründe, ob ein geprüfter Nachfolger noch anschließbar
war. Verfolge den Fehlerfall bis zur Erholung oder zum definierten
Stopp. Die Berechnung der Interruptkosten gehört D.

## Chat D · Interrupts und Heizfreigabe

Du bearbeitest die Zeitgrenzen von H2. Lies [automatische Nachweise](Task0032-auto.md),
[Wiederanlauf](https://github.com/Nibbels/Repetier-Firmware/blob/da1be9862c0d32691a700fae8f18ca82482cea24/research/task0032-ports/joint/solo_restart_idle.md), [leere Queue mit offenem Z](https://github.com/Nibbels/Repetier-Firmware/blob/da1be9862c0d32691a700fae8f18ca82482cea24/research/task0032-ports/joint/wait_vacant.md)
und [vorbereiteten Byteverlust](https://github.com/Nibbels/Repetier-Firmware/blob/da1be9862c0d32691a700fae8f18ca82482cea24/research/task0032-ports/joint/wait_powered.md).
Beginne mit der ersten neuen E-Anforderung bei ausstehender
Z-Korrektur und gleichzeitiger Heizfreigabe. Prüfe auch das
Zeitfenster unmittelbar vor dem Leerstand. Bisher sind 1.251 Takte
bis RX1 nur unter den dokumentierten Bedingungen für den Leerlauf
belegt. Ein neuer Vorhalt kann diese Voraussetzung aufheben.

Leite die erreichbaren Timerstände, ausstehenden Flags und
Unterbrechungszeiten für Timer1, COMPA, COMPB, Überlauf, RX/TX,
ADC/PWM und Heizüberwachung her. Prüfe eigene und verschachtelte
Laufzeiten, Folgedienste und den Übergang nach der ersten
Empfangslücke. Timer0-Überlauf bis Quittung muss unter 16.384
CPU-Takten bleiben. Liefere A die benötigten Bedingungen an B und C,
die gedeckten Klassen und gegebenenfalls den kleinsten erreichbaren
Gegenfall. Ein vorbereiteter Zustand allein belegt keinen Fehler
im Druck.
