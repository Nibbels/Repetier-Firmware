# X44 · Welche Vordergrundwege beim Wiederanlauf entfallen

**Bis N244 kann auch der leere Ring die Sperre in M400 nicht
auslösen.** Das Ergebnis gilt für den regulären G1-Dispatcher
auf Arduino #2995, sofern der frühere ASCII-Auftrag abgearbeitet
ist und die Pakete in Reihenfolge und unverändert eintreffen.
Der [Prüfer](wait_rxforkfgquiet.py) bindet den verknüpften
Kontrollgraphen und vergleicht die bisher eingetroffenen V2-Bytes
in jeder der vier Aufzeichnungen mit den [erzeugten Paketen](wait_job.py).
Die Prüfung des gesamten Drahtinhalts ist eine Eingangsbedingung.
Eine rechtzeitige Lesung oder richtige Ausführung folgt daraus nicht.

## Leere Queue und Wartefunktion

Die ersten 256 V2-Aufträge N15 bis N270 sind G1. N271 ist das
erste binäre M400. Zu den ersten Folgen nach der Pause gehören
22, 132, 132 und 154 Bytes. Die [Aufrufprüfung](wait_rxfront.md)
liefert für die normalen Fälle mit M400 39.736 Adressen. Ohne
dessen Einstieg bei `0xb346` bleiben 39.427. Darunter fehlen der
Aufruf bei `0xb34e`, die Wartefunktion bei `0x9f90` und ihre
Sperre bei `0x9fe0`. Bei einem Einstieg am äußeren Schleifenkopf
ohne begonnenes oder noch wartendes M400 gilt dieser Ausschluss
auch bei null belegten Ringplätzen.

Ohne Temperatur- und Feature-Arbeit entfallen außerdem die
Standby-Abfrage bei `0x32bb4`, die Motorabschaltung und das
Watchdog-Füttern. Der [Graph mit 33.165 Adressen](wait_rxfeed.md)
enthält den Planer und die Veröffentlichung bei `0x1707a`.
Die angenommene Belegung in der Zeile `queued` der
[aktiven Rechnung](wait_rxcruisefg.py) wird in diesem Graphen
nur für die nun ausgeschlossene M400-Sperre gebraucht.
Der [Temperaturvergleich](wait_rxfirstrevoke.md) ist auch ohne
Feature-Tick und ohne Belegungsannahme überprüft. Bei E0 mit
190 °C Ist und 210 °C Soll, negativem Schichtminimum und
`unused_` null verbleiben ab RETI für eine bis sieben Öffnungen
**170, 171, 173, 175, 177, 179 und 203** eigene Takte.
Ein beliebiger Anschnitt kostet bis zu sechs Takte zusätzlich.

Mit E-Saldo und Vorhalt null, keiner COMPA-Freigabe und aktivem
Zeiger null bei jeder Vordergrundfortsetzung liefert die frühere
Rechnung auch bei zugelassenem M400 208, 210, 212, 214, 218,
220 und 222 Takte. Für diese alternative Zeile gelten ebenfalls
die Voraussetzungen des [ruhigen Vordergrunds](wait_rxfeed.md).

## Wenn ein Tick während des Empfangs eintrifft

Die [Temperaturmeldung](wait_rxtick.md) hat genau einen direkten
Setzer bei `0xe2e4`. Der Aufruf der Temperaturverwaltung erfordert
das vorherige Löschen bei `0x70dc`. Die [Feature-Meldung](wait_rxstop.md)
entsteht bei `0xe002`. Der Aufruf erfordert das Löschen bei `0x9f66`.
Eine weitere Löschung bei `0x8fea` kann keine Meldung erzeugen.
Bei einem einzelnen gemeinsamen Termin und einem zunächst leeren
Tick-Wort schließen daher **beide noch gesetzten Bits nach dem
Fenster** eine Bedienung innerhalb des Fensters aus. Dazu müssen
die Schreiberbedingungen für direkte und indirekte Zugriffe, der
Timer0-Kalender und die Beobachtung am späteren Schnitt gelten.
Bei anderem Endzustand ist diese Verfeinerung nicht zulässig.

## Wiederholung

```sh
python3 -B -m unittest joint.wait_rxforkfgquiet_test
python3 -B -m joint.wait_rxforkfgquiet source 2995.zip observe4
```

SHA-256 von `WAIT_RXFORKFGQUIET` einschließlich LF
`59756aba792611dfbbef889660a255a6290f0b04210636a5876c1739ef5e1ae5`.
