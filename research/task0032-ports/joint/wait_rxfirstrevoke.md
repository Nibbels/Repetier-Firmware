# X44 · Vordergrund nach abgelehnter Druckbeobachtung

**170, 171 und 173 eigene Takte reichen bis zu den ersten drei
Öffnungen nach RETI.** Die Rechnung gilt durchgehend vom
[Schleifenkopf nach B26979](wait_rxwakecut.md) bei C + 455.030
bis einschließlich C + 1.975.001 vor B27370. Sie umfasst den
Feature-Tick B27175. C ist 120.474.342 auf Arduino #2995.

| Nummer der Öffnung | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Eigene Takte ab RETI | 170 | 171 | 173 | 175 | 177 | 179 | 203 |
| Ab beliebigem Anschnitt | 176 | 177 | 179 | 181 | 183 | 185 | 209 |
| Nur ab Planersperre `0x22b16` | 170 | 171 | 173 | 175 | 177 | 179 | 180 |

Für j verdrängte Öffnungen gilt die Spalte j+1. Die erste Zeile
umfasst den Pflichtbefehl nach RETI. Hinzu kommen die konkurrierenden
Interrupts. Der [Prüfer](wait_rxfirstrevoke.py) übergibt die neuen
Zweige und Planerpreise direkt an [wait_rxnextfg](wait_rxnextfg.md).
Dieser Graph erlaubt beide Ausgänge des Feature-Tests und enthält
damit auch die Wege vor B27175. Bei der siebten Öffnung bestimmt
`0x24788` den Höchstwert.

## Voraussetzungen der beiden Zeitabschnitte

Es gelten das normale G1-Profil nach G28 und M104 S210, der
[aktive Vordergrund](wait_rxfirstfg.md) mit belegter Queue und die
[Schreiberbedingungen](wait_rxmotionfg.md) für intakte Objekte,
Stapel, Rücksprünge und Register. Insbesondere keine Bedienaktion,
Pause, Direktfahrt, Fremdausgabe, Änderung des Werkzeugs oder
zusätzlicher Temperaturbefehl. Die Queue-Prüfungen im Wartepfad und
beim Standby sehen einen positiven Zähler. Die Aktivierung von N15
und die erste E-Buchung sind zulässig.

Am gebundenen Schnitt ist erst eine Probe im Druckstoppfenster
vorhanden. Der einzige Feature-Tick kann daher den Druckschutz
noch nicht auslösen. Wie im [Kalender](wait_rxnextgrid.md) wird
die Fortsetzung des Timer0-Rasters bis zum nächsten Temperaturtick
vorausgesetzt. Die Antwortzeiten muss die gemeinsame Rechnung
einhalten.

## Temperaturprüfung am Anfang des Messdienstes

E0 bei `0x02a1` ist ausgewählt. Die beiden binären Gleitkommawerte
ab `0x02c4` sind **190 °C Ist und 210 °C Soll**. Die zulässige
Differenz beträgt zwei Grad. Der Prüfer bindet die Werte an dieselben
Speicher- und Registerbytes wie den Druckzähler.

* Die nächste Auswertung einer ADC-Veröffentlichung für die
  Temperaturregelung braucht einen neuen Temperaturtick. Bei
  gesperrtem Tick bleibt `sampleForControl` mit seinen vier Aufrufern
  unerreichbar. Die [ADC-Lesung des anderen Kanals](wait_rxsample.md)
  veröffentlicht keinen neuen E0-Istwert.
* Der M104-Auftrag ist bereits verarbeitet. Ohne weiteren M104
  oder Bedienaktion ist die Zieleinstellung bei `0x2b168` im
  verbleibenden Profil unerreichbar. Das prüft der Graph getrennt
  ohne Feature-Tick und bei zugelassener Feature-Arbeit. Im zweiten
  Fall verhindert der positive Bewegungszähler den Stillstandspfad
  bei `0x32bb4`. Ohne Pause überspringt `0x32cda` die Absenkung.
  Selbst eine bloße Löschung auf null würde die Toleranz verfehlen.
* Bei einem vorzeitigen Abbruch der Prüfung bei `0x27b84` lädt
  `0x27baa` null. Im letzten Test ab `0x27c3c` liefern die
  verknüpften Gleitkommaoperationen ebenfalls eine Ablehnung.
  Als Gegenprobe akzeptieren sie bei Soll 210 beide Randwerte
  208 und 212. Der Weg über `0x91d8` setzt r24 auf null, sodass
  `0x91e2` den Sprung zum kostspieligen Kontexttest überspringt.

## Warum der Widerruf nicht zweimal geprüft werden muss

Nach dem ersten Widerruf steht r13 auf null. Die
[Registerprüfung](wait_rxfirstfg.md) erhält es bis `0x929c`.
Somit wird r12 bei `0x92a0` ebenfalls null.

1. Alle Wege von `0x9034` nach `0x9344` durchlaufen den
   Widerruf bei `0x92c8`. Die Folge `0x1ebdc…0x1ebe4` setzt
   die beiden niedrigen Bits von `0x0439`. Der Prüfer erfasst alle
   neun direkten Schreiber. Im Interrupt ist höchstens dieselbe
   Setzoperation erreichbar.
2. Zwischen Rückkehr und Abfrage gibt es nur die Zeitabfrage
   und die Probenkopie im Aufruf bei `0x92d8`. Deren indirekter
   Schreibzugriff bei `0x1eeda` kopiert auf den lokalen Stapel.
   Keiner dieser Wege löscht die beiden Bits. Deshalb führt
   `0x9344` über `0x9346` zur Ablehnung.
3. Bei `0x93aa` gibt es dagegen einen zusätzlichen Eingang über
   `0x92a6` ohne zweiten Widerruf. Beide Ausgänge von `0x93b2`
   bleiben offen. Für die spätere Prüfung bei `0x93b8` genügt
   r12. Nach Ausschluss der vorigen Kontextprüfung verwenden
   `0x92c4` und `0x93b6` dieses Register nur lesend. Der Zweig
   bei `0x93b8` setzt daher über `0x93ba` fort.

## Kürzere Sperre bei der Planung

Das bereits geprüfte `unused_` ist null. Der Zweig bei `0x22be6`
überspringt die erste Einrichtung. Das höchste Byte des
Schichtminimums bleibt negativ, sodass `0x22e5a` weiter zu
`0x22e5c` führt. Die übrigen Wege einschließlich der alternativen
Veröffentlichung bei `0x22bf8` bleiben im Graphen.

Der längste Pfad von `0x22b16` bis vor `0x22e96` sinkt damit
von 199 auf 170 Takte. Eingerechnet sind der Aufruf bei `0x22b42`
mit bis zu 16 Takten im Unterprogramm, die Statuswiederherstellung
aus dem unveränderten r17 bei `0x22e90` und der erste Befehl danach.
Die nächsten sechs Anweisungen ergeben die restlichen Spalten der
Planerzeile. Die Rückwärtsrechnung berücksichtigt auch einen
Anschnitt vor der Sperre.

## Wiederholung

Mit aktiven Assertions ab `research/task0032-ports` und den Eingaben
aus [wait_rxwakecut](wait_rxwakecut.md). Für den gespeicherten
Schnitt genügt `sample` mit gleichen Metadaten, Speicher- und
Registerbytes. `REVOKECUT` enthält nur die markierte Zeile samt LF.

```sh
python3 -B -m unittest joint.wait_rxfirstrevoke_test joint.wait_rxnextfg_test joint.wait_rxfirstfg_test
python3 -B joint/wait_rxfirstrevoke.py replay "$FW2992" "$ZIP2992" "$BOOT" "$OBJDUMP" "$APP2995" "$ZIP2995" | grep '^WAIT_RXREVOKECUT ' > "$REVOKECUT"
python3 -B joint/wait_rxfirstrevoke.py check "$W/source" "$W/2995.zip" "$W/Csrc" "$W/observe4" "$REVOKECUT" | sha256sum
```

SHA-256 der Zeilen einschließlich LF

* Schnitt `33a61c548fd7b525e23e3c22fa52fe85868f0e296cfa42be4e8b14481ea884c2`
* Ergebnis `85244af6f7848b712353038e71ad6eb4db709dab2996702f7799b547dcc84c16`

Die [Tests](wait_rxfirstrevoke_test.py) prüfen auch abweichende
Messwerte und die Weitergabe der Schnittdaten. Keine Hardwarefreigabe.
