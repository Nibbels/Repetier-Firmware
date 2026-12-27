# Solo #2995 · TX in Timer1 vor dem ersten Byte

Die [bisherige Zeitrechnung](solo_m400_timing.md) ließ für COMPB mit bis zu 793 Takten 360 von 4.070 möglichen Rückkehradressen offen. **13 dieser 360 Adressen scheiden aus. Für weitere 88 genügt die neue Rechnung unabhängig von der Timer0-Phase. Bei 259 bleibt die zeitliche Lage wichtig.** Die folgenden Bedingungen reichen für alle Adressen gemeinsam. Ihre Einhaltung an jeder tatsächlichen Ankunft ist offen.

[solo_tx_phase.py](solo_tx_phase.py) baut auf [solo_m400_timing.py](solo_m400_timing.py) mit denselben Eingaben und aktiven Assertions auf. Die zwei Positionsargumente sind der saubere Firmware-Checkout `1b16d0320fe91624862b47eaf07987b5c74c0f00` und das [vollständige Arduino-Archiv #2995](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52119778279). Der Prüfer bindet die Eingaben, die 3.710 bisher bestandenen Adressen, die Selbstsperre, die Auswahlstellen sowie die RX- und TX-Pfade erneut an den RF2000-X44.

## Gemeinsame Zeitbedingungen

Zeit null ist die **Auswahl des in Timer1 eingeschachtelten TX**. Das erste Byte wird während dieses TX fertig. Das beschleunigt keine Frist im Modell. Es wird bereits ab Zeit null gerechnet. A ist COMPA, B ist COMPB und O der Überlauf von Timer0. Jede Tabellenzeile setzt früheste mögliche Auswahlen ab Zeit null voraus. Die drei Mindestabstände gelten unabhängig voneinander. Die Tabelle verwendet weiterhin die größeren Gesamtpreise A 262, B 793, O 87, TX 90 und RX 86. Alle Angaben sind CPU-Takte.

| Ziel | A frühestens | B frühestens | O frühestens | Späteste Lesungen ab TX-Auswahl | Letztes RX-Ende |
|---|---:|---:|---:|---|---:|
| Erstes Byte | 1.218 | 1.218 | 1.218 | 1.250 | – |
| Ganze Folge | 1.685 | 1.685 | 1.685 | 1.250, 1.625, 1.717 | 1.770 |
| Ganze Folge bei früherem A | 1.218 | 2.204 | 2.204 | 1.250, 1.893, 1.985, 2.236 | 2.289 |

Beispielsweise genügen für die letzte Zeile bei fortlaufendem Raster höchstens 1.892 Takte seit dem vorherigen B-Flag und 14.180 seit dem vorherigen O-Flag. Beide Vorgänger müssen ordnungsgemäß bedient sein. Seit der letzten A-Auswahl dürfen höchstens 1.252 Takte vergangen sein, sofern das volle autonome Intervall bei I = 36 gilt. Für die mittlere Zeile genügen entsprechend 2.411, 14.699 und 785 Takte. Das setzt den vollständigen Abstand von 2.470 für A ohne fremde Neuaktivierung, Richtungsneustart oder alten kurzen Rest voraus.

Bei `0x2d32c` reichen nach TX bis zur ersten Auswahl höchstens 1.127 eigene Takte. Mit 90 für TX und 33 bis zur UDR-Lesung ergibt das 1.250. Die späteren Maxima stammen von `0xe7a8`. Der Prüfer verkürzt für jede Tabellenzeile jeden einzelnen Mindestabstand um einen Takt und hält die anderen fest. Beide Rechenverfahren verwerfen die jeweilige Schranke in allen neun Gegenproben. Diese Grenzfälle beziehen sich auf die Rechnung mit unabhängigen Mindestabständen. Sie belegen weder ein gemeinsames Auftreten auf einem realen Timer noch einen Byteverlust.

## Was die 360 Stellen einschränkt

[solo_tx_edges.py](solo_tx_edges.py) wertet die Befehle und die eingehenden Kanten in den Aufrufkontexten des verknüpften Programms aus.

- Zwölf offene Adressen folgen ausschließlich auf SEI. Die CPU führt den Folgebefehl aus, bevor sie einen Interrupt zulässt. An der dreizehnten Stelle `0xe7ba` haben die beiden exklusiven Tests eine aktive und sichtbare E-Anforderung festgestellt. Bis zur Auswahl gibt es keinen anderen Zugang oder Schreibzugriff. A hat Vorrang vor TX. Auch 19 bereits bestandene Adressen entfallen durch die Eingangsprüfung. Es verbleiben 4.038 potenzielle TX-Stellen.
- Die drei Konstantenfolgen bei `0x28908`, `0xe8a4` und `0xe8dc` liefern 1.000, 1.000 und 2.000. Die geprüften Befehle bis `0xe8f4` erhalten die Werte und vergleichen sie mit 3.000. Nur bei diesem nachgewiesenen Verlauf ist der Zweig für den kurzen Abstand zwingend.
- Vor der ersten erfolgreichen Aktivierung des E-Timers ist der Ausgang offen. Hat aber der Aufruf bei `0x2d45a` das Freigabebit OCIE0A gesetzt, bleibt es im durchgehend gesperrten Abschnitt bis zum zweiten Test gesetzt. Von den dazwischenliegenden Speicherbefehlen kann keiner das Bit löschen. Der Test überspringt dann den zweiten Aufruf bei `0x2d4fa`. Erfolglose Aktivierungen bleiben in der Rechnung.
- Für jeden anderen Eintritt bleiben beide Verzweigungen möglich. Die Analyse behält die bisherigen Schranken für den Vordergrund und einen weiteren Timer1 einschließlich Z. Für jede der sieben Auswahlen wird das Maximum aller zugehörigen Kontexte gebildet.

## Was die Timerphase noch entscheidet

Bei Auswahl von TX darf keine ältere, sichtbare und freigegebene höher priorisierte Anforderung warten. B und O bleiben freigegeben und folgen dem [gemeinsamen Timer0-Raster](solo-reach.md). Liegt das nächste O-Flag bei Takt p aus 1 bis 16.384, ist das nächste B-Flag bei `1 + ((p + 63) mod 4096)` sichtbar. Eine spätere Auswahl bleibt möglich. Die Tabelle erlaubt A ohne weitere Phaseninformation bereits ab dem ersten Takt.

| Preise und Ziel | Alle Phasen | Teil der Phasen | Keine Phase mit ausreichender Schranke |
|---|---:|---:|---:|
| Bisherige Preise, erste Lesung | 70 | 255 | 22 |
| Bisherige Preise, ganze Folge | 0 | 325 | 22 |
| Verzweigungen einzeln geprüft, erste Lesung | 87 | 239 | 21 |
| Verzweigungen einzeln geprüft, ganze Folge | 30 | 296 | 21 |
| Zusätzlich Heizfrist im selben A verfolgt, erste Lesung | 145 | 196 | 6 |
| Zusätzlich Heizfrist im selben A verfolgt, ganze Folge | 88 | 253 | 6 |

Bei einzeln geprüften Verzweigungen gelten die acht [COMPA-Pfadklassen](solo_pair.py) einschließlich des längsten Arms mit 250 Takten sowie alle vier TX-Pfade mit 61 bis 84 Takten. Die früheste zweite A-Auswahl liegt dann bei 61 + 2.470 = 2.531 ab TX-Auswahl, weil A erst nach dem ununterbrochenen TX beginnen kann. Die Rechnung verlangt das Ende der RX-Folge strikt vorher. B, O, RX, das unveränderte autonome A-Intervall und die strikte Lesegrenze von 1.280 bleiben erhalten. Die erste Tabelle benutzt weiterhin die strengere Endgrenze von 2.470 ab TX-Auswahl.

### Warum 236 Takte für A ausreichen

Die längsten beiden rechnerischen A-Pfade verbinden eine abgelaufene Heizfrist mit einem E-Puls. Der verknüpfte Code schließt diese Kombination aus. Der Prüfer verfolgt dazu nur einen einzigen, vollständig gesperrten Aufruf ab `0xd8cc`.

1. Der Eintritt setzt `r1` auf null. Bei Fristablauf laden und speichern `0xd8fe` und `0xd900` eine Eins nach `0x0809` (`heaterLeaseFailed`). Bis zum nächsten Zugriff schreibt kein Befehl eine andere Zahl dorthin.
2. Ist die Ausgabe bereits gesperrt, springt `0xd92e` nach `0xd99e`. Andernfalls lädt `0xd930` das gesetzte Byte. Weil Eins und Null verschieden sind, überspringt `0xd934` den Sprung bei `0xd936` nicht. Beide Wege führen zum Zurücksetzen ohne Puls.
3. Der vollständige Wegvergleich liefert zunächst wieder 250 Takte. Erst mit dieser einen Abhängigkeit fällt die Schranke auf 236. Sowohl der Fehlerfall als auch der lange Pulszweig bleiben einzeln berücksichtigt.

Damit bestehen 58 zusätzliche Adressen über alle Phasen. Für 15 der 21 bisher in jeder Phase offenen Adressen genügt nun ein Teil der Phasen. Die übrigen sechs verlangen eine zusätzliche Untergrenze für die erste mögliche A-Auswahl. Die Tabelle nennt je Adresse den kleinsten Abstand ab TX, bei dem die Rechnung für mindestens eine gemeinsame B/O-Phase ausreicht. Der Prüfer kontrolliert jeden Wert und den Takt davor mit beiden Verfahren.

| Rückkehradresse | A frühestens in CPU-Takten |
|---|---:|
| `0xe7a6` | 86 |
| `0xe7a8` | 1.158 |
| `0xec24` | 86 |
| `0xec26` | 1.180 |
| `0x2d328` | 87 |
| `0x2d32c` | 1.212 |

Ab A frühestens bei 1.212 genügen bei einer A-Dauer von höchstens 236 Takten gemeinsam 7.636 der 16.384 Phasen für die ganze Folge an allen Adressen. Bereits bei 1.211 ist die gemeinsame Menge leer.

Für die ganze Folge und die bisherigen Preise genügt bei A ab Takt 1.218 eine gemeinsame Menge von 7.508 der 16.384 Phasen für alle Rückkehradressen. Bei A ab 1.685 sind es 9.584. Die Mengen geben hinreichende Bedingungen an. Ihre Größe entspricht keiner Wahrscheinlichkeit.

## Gegenrechnung und Grenzen

Die erste Rechnung führt für jede Menge bereits bedienter Konkurrenten und jede Anzahl gelesener Bytes die möglichen Timerphasen mit. Eine Anforderung darf nur dann vor RX liegen, wenn sie bis zur oberen Zeitschranke der aktuellen Auswahl sichtbar sein kann. Eine mögliche frühere Bedienung wird nicht vorausgesetzt. Die zweite Rechnung ordnet vier RX und drei mögliche Timer0-Dienste auf 210 Arten an. Sie speichert für jede scheiternde Reihenfolge die spätesten noch passenden Freigabezeiten. Beide Rechnungen müssen für jede Adresse und die drei untersuchten A-Grenzen exakt dieselben Phasenmengen liefern. Jede universell bestandene Adresse muss zusätzlich ohne Bindung zwischen B und O bestehen.

Für die Zuordnung einer realen Ankunft braucht der Beobachter die TX-Auswahl innerhalb des noch laufenden Timer1, die unterbrochene Befehlsadresse, den ersten Byteabschluss und die Zeit bis zum nächsten O-Flag. An den sechs Stellen ist zusätzlich der früheste A-Termin nötig. Die letzte A-Auswahl kann ihn nur bei nachgewiesenem vollem Folgeintervall ohne Neuaktivierung begründen. Einzelne Lesezeiten oder die Spitzenauslastung eines Fensters reichen dafür nicht aus.

Wie [bisher](solo_m400_timing.md) gilt nomineller Empfang bei 250.000 Baud ohne älteres Byte, durchgehend wartend bis zur Rückkehr vor dem nächsten möglichen Abschluss. Ab einer Lücke sind die Voraussetzungen neu zu prüfen. Für B gelten weiterhin die Bedingungen an ADC, Heizfreigabe, freie Tasten, X24 und höchstens eine Synchronisierung ohne Wiederholung. Die gemeinsame Zeitbedingung entscheidet keine außerhalb dieser Klassen liegende Ankunft. `releaseProof=False`.
