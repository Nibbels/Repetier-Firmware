# Task0032 · Gemeinsame RX-Prüfung für X44

**[Aktuelle Fortsetzung mit 280 bzw. 219 offenen Paaren](continuation.md).**
Die folgenden Zahlen dokumentieren den dafür benötigten Zwischenstand.

Bei TX bis 84 bleiben in dieser Stufe breit 315 Paare und bei
fortgesetzter Fahrt 251 Paare offen. Für [ebene Fahrt](plane.md) mit regulärem
ADC-Vorlauf, zweitem Widerruf, E-Reserve und freier Timer3-Probe
sind alle 10.196 gemeinsamen Phasen bis zur ersten Empfangslücke
abgedeckt. Die Voraussetzungen sind einzeln nachzuweisen. Das
schließt weder beliebige Phasen noch spätere RX-Folgen ein.

| Modell | TX bis | Ausgang | Nachlauf | Paar-Phasen offen | Mit Z15 offen |
|---|---:|---:|---:|---:|---:|
| Breit | 84 | 328 | 315 | 2.426.066 | 311 |
| Fortgesetzte Fahrt | 84 | 259 | 251 | 1.991.751 | 247 |
| Breit | 74 | 310 | 306 | 2.359.784 | 306 |
| Fortgesetzte Fahrt | 74 | 247 | 244 | 1.947.725 | 244 |

Alle Zeilen erlauben eine sofortige COMPA-Auswahl. Ein offenes Paar
bedeutet, dass sich für mindestens eine Phase die Zeitgrenze mit
diesem Modell noch nicht nachweisen lässt. Die Zeilen überlappen sich.
Für TX bis 74 gelten die [Markerbedingungen](txready.md). Die letzte
Spalte setzt die [Z-Kalibrierung](../solo_auto_zlimit.md) voraus.

## Wiederholen

Ab dem Verzeichnis `research/task0032-ports` die [Eingaben des
Grundlaufs](../solo_auto.md#wiederholen) und den Bericht mit
Gegenprüfung verwenden. Referenz sind Arduino #2995 und Native #1431.
Die geprüfte Umgebung war Python 3.12.16 mit NetworkX 3.4.2.
Die beiden sauberen Arbeitskopien, die Archive und der Cache liegen
außerhalb des Forschungszweigs. Assertions müssen aktiv sein.

```sh
python3 -B joint/verify.py "$W/source" "$W/observer" "$W/2995.zip" "$W/1431.zip" \
    "$W/cache" "$W/pruefung.json" --jobs 4 --report "$W/nachlauf.json"
python3 -B -m unittest discover -s joint -p '*_test.py'
```

Der Eingangsbericht darf auch `referenz.json` oder `vergleich.json`
sein. [Die Eingangsprüfung](recheck.py) entnimmt daraus ausschließlich
die gemeinsame RX-Referenz und kontrolliert deren vollständige
Prüfsumme. Sie übernimmt keine Aussage über spätere Firmwarestände.
Die [gesonderte Übertragungsprüfung](../solo_auto_transfer.md)
für die frühere statische Tabelle bleibt bestehen. Für geänderte
Archive und Skripte gilt eine neue Prüfung der betroffenen Annahmen.

Mit `--jobs 1` werden die Schritte seriell wiederholt. Mit
`--refresh` werden beide Stufen über den bisherigen RX-Zwischenständen
neu berechnet. Für die vollständigen Kurven vor dem letzten Nachlauf
denselben Aufruf mit `joint/recheck.py` und dem Ziel `"$W/joint.json"`
verwenden. Der Schlussbericht enthält die Änderungen je Modell und
die verbleibenden Grenzen. Beim erneuten Aufruf genügen zwei lokale
Zwischenberichte mit fest geprüften SHA-256-Werten. Ein beschädigter
Bericht stoppt den Lauf. Neue Werte werden nie selbständig freigegeben.

| Geprüfter Inhalt | SHA-256 |
|---|---|
| RX-Grundbericht | `a44f0c89ccecfd1a75c7f3e93e8939432b044d68c2e784f8f4f0aba5de2e3599` |
| Gemeinsame Zeitrechnung | `844b38a835c30a03cb4e68774253ad66cf22ea74f9167e363965e25e01f53b50` |
| Nachlauf | `754b77caab553ade7935c6fe388dacf0fe178d92cc37b053796f0ad4bd66d8fa` |

## Welche Rechnung sich wiederverwenden lässt

[Die gemeinsame Zeitrechnung](run.py) vergleicht die bisherige
Paartabelle vor jeder Änderung. Die Paare stammen aus den zwölf
Grundmodellen und den zwölf zugehörigen Z-Varianten. Die
[Timerkosten](timer.md), der [vorangegangene Timer1](timer_phase.md)
und die [lange Z-Korrektur](timer_warm.md) wirken nur auf die jeweils
zulässigen Reihenfolgen. Für jedes verbliebene Phasenbit müssen die
Zustandsrechnung und die unabhängige Prüfung der 210 Reihenfolgen
übereinstimmen. Neu offene Phasen sind ausgeschlossen.

[Der Nachlauf](finish.py) prüft zwei [Rückgabepaare](timer_retire.md)
mit ursprünglichen Masken und Zeitkurven sowie die
[M116-Abschaltung](heatwait_duty.md) nach der [Warteprüfung](heatwait.md).
Er entfernt nur vollständig abgedeckte Paare. Anschließend berechnet
er die gemeinsamen Zeitgrenzen der übrigen Paare erneut. Die engste
gemeinsame Grenze bleibt bei `0xec26 × 0xe438`. Für TX bis 84 genügen
jeweils 1.415 Takte bis COMPA und zum nächsten Timer1 für 303 der
315 Paare. Für alle 251 bei fortgesetzter Fahrt reichen jeweils 1.398.
Die tatsächlichen Abstände sind weiterhin zu prüfen.

## Wann die Vorgeschichte bereits reicht

- [Bereits anstehender erster TX](txready.md) mit den dortigen
  Flagbedingungen und einem [vorherigen E-Dienst](booking.md) deckt
  die fortgesetzte Fahrt ab. Im breiten Modell bleibt bei TX bis 84
  `0x2d216 × 0x27812`. Bei einem gespeicherten Z-Alter ab −2.487,
  erhaltener Heizteilnahme oder TX bis 74 entfällt auch dieses Paar.
  Unter [regulärem Dispatch](heatwait_marker.md) ist es für jeden TX
  abgedeckt. Bei angenommener M116-Abschaltung kann kein TX-Marker
  anstehen. Auf dem langen Weg sind es höchstens 74 + 386 + 783 + 33
  = 1.276 Takte. Für die anderen Abschaltungen sowie den kurzen
  Abbruch bleibt die 84er-Grenze erhalten. Diese Zusatzannahme ergibt
  im breiten Modell 314 statt 315 Paare und im ersten wartenden TX
  null. Der Bericht hält sie in `conditionalDispatch` getrennt.
- [Anfangs belegtes Senderegister](late.md) und erneutes TX-Angebot
  innerhalb von [640 Takten nach dem vorherigen UDR-Schreiben](late_clock.md)
  schließen drei TX-Stellen für den ersten TX aus. Die Rechnung
  erfasst unter diesen Bedingungen 62 Paare breit und 50 bei
  fortgesetzter Fahrt.
- [Ebene Fahrt](plane.md) umfasst auch spätere TX desselben alten
  Timer1. Die [40 geprüften Sperrbits](faultflags.md) beseitigen die
  letzte zusätzliche COMPA-Frist für die [zwölf Fehlerpaare](faults.md)
  innerhalb dieser Klasse. Wahlweise genügt eine passende
  [Vorgeschichte des E-Dienstes](ages.md) ohne weitere Timer1-Frist.

Die Auswahl eines Beispiels oder ein beobachteter Lauf belegt keine
dieser Bedingungen für alle Druckzustände. Die Prüfung umfasst keine
Hardwareabnahme. `releaseProof=False`.
