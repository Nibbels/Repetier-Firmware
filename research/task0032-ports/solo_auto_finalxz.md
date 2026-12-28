# Solo X44 · Zweiter Durchgang für Ereignisse, Messwerte und Befehle

[Der Prüfer](solo_auto_finalxz.py) ordnet bei Arduino #2997 und
Native #1433 je **33 Schreibstellen und 83 Lesestellen** zu. Aus den
[vorherigen 63 und 330 offenen Stellen](solo_auto_rest.md) werden
**30 Schreibstellen und 247 Lesestellen**. Die Mengen der Zielbytes
und die verbleibenden Befehlsadressen stimmen in beiden Bildern überein.

| Neue Zuordnungen je Bild | Schreiben | Lesen |
|---|---:|---:|
| Ereignisse und Seitenspeicher | 8 | 22 |
| Druckmessung, Regression und Drift | 10 | 35 |
| Maschinenbefehle, EEPROM und Ausgänge | 14 | 11 |
| Temperaturkanäle und Achsen | 1 | 15 |
| Zusammen | 33 | 83 |

## Freigabe des Seitenzeigers im Kontrollfluss

Die elf bisher offenen Leser in `EventLog::Service` hängen von der
erneuten Statusabfrage bei `0x18778` ab. Auch der Pfad für eine bereits
ausgewertete Seite verlangt bei `0x186f0` den Rückgabewert 4.
Die Funktion bei `0x67ce` liefert ihn ausschließlich für Status 12.
Der andere Pfad führt über die erfolgreiche Dekodierung bei `0x309f2`,
die denselben Status verlangt. Zwischen den Abfragen findet sich
auch in den aufgerufenen Funktionen und den geprüften Interrupts
kein direkter Schreiber des Statusbytes. Damit zeigt die Seite auf
`0x1723`, der 26 Byte lange Nutzbereich auf `0x172d`. Das gespeicherte
Zeigerpaar bei Y+66 und Y+67 bleibt bis zu den Zugriffen erhalten.

Der Dekoder legt zwei vier Byte große Zähler bei Y+1 und Y+5 ab.
Beim Vergleich entscheidet eine Null oder Eins über die Auswahl.
Die Medienroutine belegt für die Seite bis zu 56 Bytes ab `0x1723`.
Ihre beiden Adressbytes stehen unmittelbar davor. Der Konstruktor
hinterlegt die Basis der Historie. Der Dienst speichert den Zeiger
vor dem Übergang in den aktiven Zustand. Der Wiederholungszweig
aus Zustand 3 benutzt dasselbe Zeigerpaar.

## Druckmessung

Der Zähler bei `0xa09` hat vier direkte Rücksetzungen und einen
Inkrementpfad. Bei 24 Messwerten ist noch ein Lesen des vorigen
Wertes möglich. Der Sprung vor dem Inkrement verhindert eine weitere
Speicherung. Die 24 Einträge zu je vier Bytes beginnen bei `0x972`.
Für die beiden festen Driftdurchläufe werden je acht Positionen
geprüft. Zugriffe über den davon unabhängigen Ringindex bleiben offen.

Die Regression übernimmt einen optionalen Zeiger auf vier Bytes bei
`0x9ee`. Beide Nullargumente überspringen das Schreiben. Für die
Fehlerberechnung liegen die beiden Geraden im Aufrufer bei Y+17 und
Y+29, der 16-Byte-Kandidat bei Y+1. Bei der Messung teilen sich drei
Wege die Aufrufstelle `0x1cf04`. Die beiden zusätzlichen Sprünge
übergeben Y+23 oder Y+27, der direkte Weg Y+25. Alle drei Varianten
gehören zur Zielmenge der beiden Schreibbefehle.

## Befehle und Einstellungen

Drei Zeiger auf Achsenwerte werden auf dem Stack abgelegt. Leere
Einträge überspringen das Lesen. Für die Beschleunigung werden die
ersten drei Werte der gewählten Tabelle in Viererschritten beschrieben.
Die Panelkopie schreibt höchstens 20 Zeichen und ein Nullbyte.
Die Eingabeadresse des gesonderten Lesebefehls bei `0xc880` bleibt offen.

Bei den Werkzeugeinstellungen speichern fünf Zweige unterschiedliche
Feldzeiger auf Y+69 und Y+70. Die gemeinsame Fortsetzung lädt dieses
Paar und schreibt vier Bytes in das ausgewählte Feld. Der Prüfer
berücksichtigt außerdem die aufruferspezifischen Ausgangsnummern,
die fünf Stromwerte und die bereits geprüften Regler und Kanalnummern.
Die beiden Aufrufe von `outputRate` benutzen die Achsen 2 und 1.

## Reproduktion

```sh
python3 -IB fw/research/task0032-ports/solo_auto_finalxz.py 2997.zip 1433.zip
```

Je Bild müssen 21 Gegenproben scheitern. Sie umfassen 13 veränderte
Befehle, vier entfernte Objektbytes und vier zusätzliche Vorgänger.
Die manuellen Pfadargumente sind an die geprüften Befehlsfolgen
gebunden. Weiter gelten die vorausgesetzten Objektgrenzen, die
Gültigkeitsdauer lokaler Daten, die AVR-Aufrufregeln und der Ausschluss
fremder indirekter Änderungen an Status, Zählern und Zeigern.
Die verbleibenden Zugriffe schließen eine vollständige Aussage über
solche Änderungen weiterhin aus. Aus dieser Prüfung folgt keine
Druckfreigabe.
