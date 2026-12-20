# Einzelne RX-Lesung bei laufendem PWM-Dienst im geöffneten E-Wartepfad

Kann ein COMPB-Dienst mit ADC-Veröffentlichung und Kompensation bereits laufen, wenn ein Byte im aktiven E-Wartepfad ankommt? Im neu geöffneten E-Helfer ja. Bei einem beliebigen Unterbrechungspunkt des gesamten Wartepfads braucht dieselbe Abschätzung weitere Lastannahmen.

Die Tabelle enthält hergeleitete Obergrenzen in CPU-Takten vom RX-Abschluss bis zur ersten UDR-Lesung. Bei 16 MHz, 250 kBaud, mindestens 640 Takten pro Zeichen und zuvor leerem Empfangspuffer gilt die strikte Grenze von 1280 Takten. Die knappste Reserve dieser Tabelle beträgt zehn Takte. Das ist eine Teilprüfung des gelinkten Programms. Die Tabelle trifft keine Aussage über den weiteren Datenstrom oder den Softwarepuffer.

| RX-Abschluss und zugelassene PWM-Ereignisse | RF1000 | RF2000 | RF2000v2 | RF2000-X44 |
|---|---:|---:|---:|---:|
| PWM läuft bereits im E-Helfer, alle zulässigen Ereignisse | 1122 | 1265 | 1265 | 1191 |
| RX trifft im CALL oder E-Helfer ein, PWM kann noch ausgewählt werden, alle Ereignisse | 1127 | 1270 | 1270 | 1196 |
| PWM läuft bereits vor der positiven E-Rückgabe, ADC aktuell | 1177 | 1258 | 1258 | 1225 |
| RX trifft vor der positiven E-Rückgabe ein, PWM kann noch ausgewählt werden, ADC aktuell und phasengleich | 1161 | 1242 | 1242 | 1209 |
| PWM läuft bereits irgendwo im aktiven E-Wartepfad, ADC aktuell und phasengleich | 1115 | 1196 | 1196 | 1163 |
| PWM läuft bereits im Vordergrund vor Timer1, ADC aktuell | 1187 | 1268 | 1268 | 1235 |
| Beliebiger Zeitpunkt im Wartepfad, PWM läuft oder kommt hinzu, ohne ADC-Veröffentlichung | 1178 | 1192 | 1192 | 1200 |
| Gleicher Zeitpunkt mit phasengleicher ADC-Veröffentlichung, keine TOV3-Behandlung | 1233 | 1252 | 1252 | 1260 |

## Bezug

Die Werte stammen aus dem vollständigen CI-Archiv von Lauf #2952, Testmerge `67dfd05ec956c7ec7939debe17346897646fde0e`, SHA-256 `7ed778c405b22d910d14942b8dd51c26f961fa066162a5cfdee9d37c0e33de52`. `tools/task0032-timer-arms.py` führt die Zusatzprüfung `tools/task0032-wait-carry.py` für die vier 1280er-Bilder direkt aus. Die Ausgaben für #2943 und #2947 mit 1000 Takten Wartewert bleiben unverändert.

Der gesonderte Warmup-Fall aus `WAIT_RX` bleibt auf RF2000-X44 mit 1271 Takten noch knapper. Dieser Fall gehört zu einem anderen Aufruf von Timer1.

## Gültigkeit

- Gesunder regulärer Druck, aktive erschöpfte Queue mit positiver E-Restschuld, unveränderte Eigentümer und Taktgeber, kein konkurrierender Direktfahr- oder Fehlerpfad. RX bleibt freigegeben. Ein nicht verschachtelbarer COMPB-Dienst ist erlaubt. Kein weiterer konkurrierender Vektor bis zur ersten Lesung.
- Die ersten vier Fälle brauchen keine Annahme über den nächsten Timer1-Eintritt oder das Vordergrundprogramm. Für alle übrigen Zeilen vergehen nach Rückkehr in den Vordergrund höchstens fünf eigene Takte bis zur nächsten Auswahl. Ein beliebiger regulärer Timer1 darf dabei sofort folgen. Aus dem angeforderten TOP wird kein Mindestabstand abgeleitet.
- Alle Ereignisse umfassen auch das gemeinsame Auftreten von ADC-Veröffentlichung, Kompensation und Taste. Der bekannte Phasenausschluss zwischen Heizrahmen und Taste bleibt bestehen. Bei Timer3 mit Teiler 256 sind ein bereits gesetztes TOV3 und ein neuer Überlauf einbezogen. Die PWM-Kosten folgen aus ganzen Ereignispfaden einschließlich Eintritt.
- Für „aktuell“ gilt der bestehende Nachweis aus `sample_limits`. Seit der vorigen Veröffentlichung gibt es je vier PWM-Dienste mindestens einen ADC-Erfolg. Das PWM-Raster beträgt 4096 Takte mit höchstens einer Periode Eintrittsverzug. Seit dem vorigen Prüfen oder Löschen von TOV3 kann höchstens ein Überlauf auftreten. „Phasengleich“ fordert zusätzlich die Veröffentlichung bei durch vier teilbarer Dienstnummer ab Heizphase null, also ohne Heizrahmen und Taste. Kompensation bleibt zulässig.

## Herleitung und Gegenproben

Ab PWM-RETI wird der erste Befehl auch bei offenem I-Bit vollständig gezählt. Der Helfer erreicht die nächste Auswahl in höchstens 33 Takten. Bei Ankunft während CALL oder Helfer darf eine weitere Auswahl durch PWM verbraucht werden. Dafür genügen 38 Takte. Die erste UDR-Lesung kostet 33 weitere Takte ab RX-Auswahl. Die maximale PWM-Dauer beträgt 1199 Takte. Beide Abschätzungen enden vor Timer1-RETI. Fünf einzeln veränderte Sperrklassifikationen je Bild müssen scheitern.

„Vor der positiven E-Rückgabe“ endet vor dem ersten der vier LDI-Befehle, die 1280 laden. Alle vier sind als mögliche Unterbrechungsstellen belegt. Ein laufender Befehl und ein PWM-Dienst können höchstens zwei dieser Stellen verbrauchen. So kommt RX noch im ersten Timer1 zum Zug, auch wenn PWM bereits am ersten Timer1-Freigabepunkt vor dem E-Helfer startete.

An einer beliebigen Stelle des aktiven E-Wartepfads können nach PWM-RETI statt der nächsten RX-Auswahl noch ein Timer1-Reststück und ein weiterer Timer1-Eintritt folgen. Das kostet einschließlich erster UDR-Lesung höchstens 364 Takte zusätzlich zur PWM. Ein erst auswählbarer Dienst erfordert das umfassendere Budget von 601 Takten aus `open_tail`.

Die ADC-Erfolgsquote allein sichert keine gemeinsame Phase. Nach Veröffentlichung bei Dienst 2528 und zwei ausgelassenen Wandlungen bei 2531 und 2533 fallen die nächste Veröffentlichung, Taste und Kompensation bei Dienst 2562 zusammen. Ohne gemeinsame Phase liefert der Ansatz mit bereits laufendem PWM-Dienst und höchstens einer TOV3-Behandlung bis zu 1382 Takte. Bei erst auswählbarem PWM-Dienst und gemeinsamer Phase sind es bis zu 1433 Takte. Beides sind gescheiterte hinreichende Kriterien. Daraus folgt kein beobachteter Byteverlust.
