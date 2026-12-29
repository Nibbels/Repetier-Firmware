# X44 · Kann CR von ACK16 bis zum vorigen Z-Aufruf warten?

**Unter den folgenden Bedingungen beginnt CR der Antwort auf N16
zu früh.** Der [Zwei-Aufruf-Versuch](wait_prior.md) setzt es bei
−3.090 ins Schieberegister. Dieser Einstieg ist für den geprüften
Reglerweg und die angegebenen Interruptgrenzen ausgeschlossen.
Das erklärt den Widerspruch zwischen einem tatsächlich ausgeführten
Verlust im Ausschnitt und dem davor nötigen Senderzustand. Für andere
Ausgabezeichen, Einstiege und Bewegungen bleibt die Frage offen.

## Gemeinsame Voraussetzungen

Im [Fünf-Paket-Betrieb](../solo_endpoint_binary.py) reagiert der
Sender frühestens nach 640 Takten auf die vollständige Antwort.
N20 hat 22 Bytes und endet bei −486 + x, mit x von 1 bis 10.
Daher endet LF von ACK15 spätestens bei −476 − 23 × 640 = **−15.196**.
Von dort bis zum angesetzten CR von ACK16 sind es 12.106 Takte.
Nach ACK15 folgen nur die beiden regulären Antworten auf N16 und
N17 in dieser Reihenfolge. Bis einschließlich des CR der ersten
Antwort sind es höchstens sechs neue Zeichen. Bei belegtem Sendering
ist UDRE freigegeben, jedes Schreiben kostet 74 Takte, davon 42 bis
zur Übergabe. Das nächste Zeichen beginnt beim späteren von
Schreiben und bisherigem Zeichenende.

Der [Prüfer](wait_chain.py) verwendet exakt den Vordergrundweg vom
Beginn der Reglerfunktion bis zum vorbereiteten Eintritt an
`0x3ba38`. Die frühere Ausführung muss dieselben 5.051 eigenen
Takte und die geprüften Auswahlgrenzen haben. Sie veröffentlicht
keine Ausgabe. Auch kein eingeschobener Dienst darf nachfüllen.
Die Antworten müssen daher zu Reglerbeginn bereits veröffentlicht
sein. Andere Sperren, geänderte Registerbesitzer, zusätzliche
Unterbrechungsquellen oder ein Resend sind ausgeschlossen.

## Reglerbeginn ab −15.196

Von den 3.055 möglichen Auswahlstellen können höchstens sechs
TX-Schreibvorgänge jeweils bis zu 640 eigene Takte überdecken.
Ein weiteres freies Intervall deckt einen möglichen Anfangsrückstand
in UDR ab. Selbst bei beliebiger Lage dieser sieben geschlossenen
Intervalle bleiben nach der [dynamischen Rechnung](wait_ack.md)
mindestens 247 Stellen. Jede davon muss ein höher priorisierter
Dienst verbrauchen, wenn das CR noch warten soll. Ein Dienst braucht
mindestens 66 Takte. Schon 5.051 + 247 × 66 = **21.353** überschreitet
die verfügbaren 12.106. Mit acht Intervallen greift die Rechnung
nicht mehr.

## Reglerbeginn vor −15.196

Hier wird nur das feste Intervall von 12.106 Takten betrachtet.
Dafür gelten zusätzlich folgende **Obergrenzen einschließlich
angeschnittener Dienste**. Sie sind Voraussetzungen. Insbesondere
folgen sie nicht allein aus dem späteren Eintritt in die Heizfunktion.

| Interrupt | Höchstens so viele | Eigene Takte je Aufruf bis RETI |
|---|---:|---:|
| Timer1 im selben Z-Wartezweig, ohne Flanke | 4 | 1.040 |
| Autonomer E-Dienst | 6 | 231 |
| PWM bei freier Timer3-Probe | 3 | 691 |
| Überlauf | 1 | 111 |
| RX | 23 | 82 |

Bei 3.001 Takten Periodenlänge liegen die vier Z-Vergleiche
bei −14.965, −11.964, −8.963 und −5.962. Das [warme
PWM-Raster](pwmprice.md) liefert drei B-Vergleiche und einen
Überlauf. Ein überhängender weiterer Dienst kann die Grenzen
verletzen. Für RX genügen die höchstens 19 neuen Byteenden,
bis zu drei ältere fertige Bytes und eine bereits laufende Lesung.

### Warten auf einen freien TX-Platz

Die vier isolierten Z-Aufrufe mit Gutschriften von 36.012 bis
45.015 in Schritten von 3.001 ergeben je zehn offene Stellen bei
165, 166, 167, 230, 231 und 428 bis 432 eigenen Takten. Diese
Zeitgrenzen und die Reihenfolge müssen auch bei Unterbrechungen
gelten. Zwischen der ersten und zehnten Stelle darf höchstens je
ein A, B und Überlauf gewinnen. Die lokalen Voraussetzungen zu
[Flagalter und E-Abstand](wait_prefix.md) sind getrennt von den
Gesamtzahlen zu prüfen. Aus den Gesamtzahlen allein folgt das nicht.

Wäre TX durchgehend auswählbar und käme nie zum Zug, müssten
mindestens sieben RX die zehn Stellen besetzen. Bei höchstens
drei zuvor fertigen Bytes erfordert das vier weitere Abschlüsse,
also mindestens 1.920 Takte. Bis zur zehnten Stelle vergehen
höchstens 432 − 165 + 231 + 691 + 111 + 6 × 82 = **1.792** Takte.
Damit kann kein Warten auf TX alle zehn Stellen umfassen. Das setzt
die gezeigten separaten Auswahlgelegenheiten einschließlich der
Rückwege nach RETI voraus.

### Summe der sechs Abstände

Die Zeit bis zum CR zerfällt in höchstens sechs Abschnitte bis
zum jeweils nächsten Zeichenstart. Der erste beginnt bei −15.196.
Ein Abschnitt bis 640 Takte zählt voll mit 640. Bei jedem längeren
Abschnitt ist UDR ab Beginn bis zum Schreibdienst frei. Bis zu
32 Takte Rest des vorigen TX und 42 bis zum neuen Schreiben zählen
zusammen als 74. Bei k langen Abschnitten gelten außerdem folgende
Obergrenzen für deren Wartezeiten.

* Jeder Abschnitt kann höchstens das Ende eines ersten Timer1
  ab der ersten Öffnung und den Anfang eines letzten bis zur
  zehnten treffen. Ein vollständiger dazwischen wäre unmöglich.
  Das sind höchstens 1.040 − 165 + 432 = 1.307 eigene Takte.
  Ein einzelner angeschnittener Timer1 passt ebenfalls darunter.
  Insgesamt zählen höchstens min(4.160, 1.307 × k) Takte.
* Alle übrigen Dienste dürfen ihre gesamte Zeit verbrauchen.
  Bis zur nächsten freien Grenze zählen zunächst fünf eigene
  Takte pro Abschnitt und pro unterbrechendem Dienst. Jeder
  höhere Dienst kann eine weitere Auswahlstelle besetzen.
  Die fünf größeren Abstände des Reglerwegs von 15, 15, 15,
  31 und 163 kosten zusammen zusätzlich 214. Die disjunkten
  Wartezeiten können jeden dieser Mehrtakte nur einmal verbrauchen.

| k | 0 | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Obergrenze | 9.695 | 10.441 | 11.187 | 11.933 | 11.611 | 11.050 | 10.489 |

Die Tabelle zählt die übrigen Dienste auch bei k = 0 großzügig
mit. **Mindestens 173 Takte fehlen**, selbst im teuersten Fall.
Die [Gegenproben](wait_chain_test.py) variieren alle 64 Verteilungen,
die RX-Zahl und den Timer1-Pfad. Bei bis zu 28 zusätzlichen eigenen
Takten je Timer1 und einer ebenso viel späteren zehnten Stelle,
erster Stelle weiterhin frühestens bei 165, reichen 12.101 Takte.
Mit 29 zusätzlichen Takten genügt diese Schranke nicht mehr.
Auch ein zusätzliches Ausgabezeichen kann die Rechnung aufheben.

## Wiederholung

Der [Gesamtlauf](wait_history.md) enthält den Vergleich der vier
Programme mit 3.408 abgerufenen Befehlsadressen je Bild. Das
Einzelergebnis einschließlich Zeilenumbruch hat SHA-256
`532214e02441631e5597e52333b7c02773f0333fe7e1e139bd813406082f3168`.
Keine Aussage über beliebige Reglerwege oder die Häufigkeit im Druck.

`prepared=True`, `conditional=True`, `runHistory=False`,
`physicalAcceptance=False`, `releaseProof=False`.
