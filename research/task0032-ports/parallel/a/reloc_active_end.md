# H1 und H2 · Von N88 bis zum Abschalten beider Heizungen

RF2000-X44 Single, 64cd6eef, 02.01.2027. Die drei vollständigen
V1-Verläufe erreichen M400, M114, M104 S0 und M140 S0. Nach dem
durch die N58-Pause verursachten Leerstand erfolgt die nächste
vollständige Entnahme erst am Auftragsende. Ein letzter E-Rückpuls
kann **schon vor der Entnahme** liegen. Und zwischen den beiden
Abschaltbefehlen kann die Regelung einmal nur das Bett freigeben.

## Vom Draht zum ausgeführten Segment

Gleicher Auftrag wie [beim verschobenen N88](reloc_active.md).
M106 S128 als N15, fünf Sendekredite, 640 CPU-Takte je Byte,
zusätzliche Pause vor N58 bis 146.449.280. Je Bauweg ein neuer
Start ab Reset. Ab 147.980.137 drei Fortsetzungen mit identischem
Zustand vor der nächsten Sendewahl. Alle Zeiten in CPU-Takten.

| Ereignis | Ohne zusätzliche Pause | Größte UDR-Wartezeit bei N88 | Empfang im Regler |
|---|---:|---:|---:|
| Start N88 | 148.019.629 | 148.070.422 | 148.114.879 |
| N88 vollständig am Draht | 148.031.789 | 148.082.582 | 148.127.039 |
| Aufnahme in den Befehlsplatz | 148.522.778 | 148.498.836 | 148.498.663 |
| Aufruf | 148.526.946 | 148.503.168 | 148.502.995 |
| LF der Quittung | 148.528.234 | 148.504.292 | 148.504.119 |
| FLAG_REPEAT an N87 | 148.581.027 | 148.558.781 | 148.558.608 |
| FLAG_REPEAT_DONE vor der zweiten Hälfte | 158.970.193 | 158.974.307 | 158.970.267 |
| Gemeinsame Entnahme | 159.183.838 | 159.187.871 | 159.183.869 |

Das spätere N88 kann früher geplant sein. Die zwei verschobenen
Folgen haben schon vor dem Heizdienst N84 verarbeitet. Bei der
Aufnahme von N88 sind jeweils 25 Queue-Einträge vorhanden. Das
geschützte Schreiben des Wiederholungsbits erfolgt 52.793 bzw.
54.489 Takte nach dem LF. Der Zeitpunkt ist die tatsächliche
Übernahme in diesem Fall. Eine letzte zulässige Ankunftszeit
bei geänderter Vorgeschichte lässt sich daraus allein nicht ableiten.

Der [Mitschnitt](reloc_active_end.py) beobachtet den Schreibzugriff
bei 0x29946, im Vordergrund bei gesperrten Interrupts. Er betrifft
den Vorgänger des Schreibindex. Bei 0x36a2c markiert Timer1
denselben Eintrag am Leseindex für die zweite Hälfte. Das gilt
für N35, 62, 88, 115, 141, 168, 194 und 221. Jedes Paar ergibt
zweimal 62 positive Y-Flanken und zweimal vier Basisbuchungen.
Die übrigen sechs beobachteten Flagwechsel löschen beide Bits beim
Wiederverwenden der Plätze. Auch für [N62](reloc_thermal_resume.md)
ist die Zusammenlegung jetzt direkt gemessen. 209 Einträge mit
acht Warteplätzen, maximale Tiefe 40. 218 Quittungen zu N15 bis
N232, Ringmaximum 95 Bytes. Ab N88 enthält jede Folge 2.645 Bytes.

## Zeit bis zur RX-Rückkehr

Die [Rechnung](reloc_active_cost.py) übernimmt die
[gemeinsamen Bedingungen](reloc_active_budget.md). U umfasst die
gemessene übrige Arbeit einschließlich Timer1, TX und Vordergrund.
Für eine geänderte Auswahl muss U erneut begrenzt werden.
Im Fenster von 1.280 Takten zählen auch zuvor fällige oder schon
laufende Dienste. Nach N88 werden zwei RX zu je 82, ein Überlauf
zu 85, der zur ADC-Phase gehörende B-Weg mit mindestens 322
und zunächst ein E-Dienst zu 262 angesetzt.

| Ab dem ersten Byte von N88 | Ohne Pause | UDR-Fall | Reglerfall |
|---|---:|---:|---:|
| Gruppen | 2.638 | 2.642 | 2.643 |
| Davon mit vollem E-Ansatz unter 1.280 | 2.635 | 2.638 | 2.640 |
| Größte Summe dieser Teilmenge | 1.265 | 1.279 | 1.278 |
| Maximal gemessenes U | 228 | 220 | 214 |
| Späteste gemessene RX-Rückkehr ab Gruppenbeginn | 833 | 974 | 753 |
| Größte bedingte Grenze mit den tatsächlichen Timerlagen | 1.036 | 1.177 | 1.055 |

Zehn von 7.923 Gruppen verlangen für diesen Kostenansatz
den Ausschluss eines zusätzlichen E-Dienstes. Jeweils B bis 708.
Der vorige E-Dienst ist seit mindestens 879 Takten beendet.
Das nächste E-Flag folgt frühestens 273 Takte nach der berechneten
Rückkehr. Beide Minima liegen beim Gruppenbeginn 148.081.942.
Die 1.279 aus der Tabelle sind ein vorsorglicher Ansatz mit
zusätzlicher Last. Der gemessene Abstand zur dritten Ankunft
beträgt über alle Gruppen mindestens 306 Takte bei vollem Drahttakt.

Über alle 4.056 Bytes je Auftrag sind zwei Gruppen der gemeinsamen
Startsequenz gesondert zu behandeln. Bei 114.662.736 und 114.698.576
liegt noch kein E-Dienst vor. Der vorherige Überlauf ist beendet,
der nächste erst 12.400 bzw. 9.328 Takte entfernt. Mit zwei RX
und dem vollen B-Ansatz reichen 1.223 bzw. 1.210 Takte.
Die engere Rechnung mit der tatsächlichen Flaglage ergibt 1.223
bzw. 674. Für die ausgewerteten Timer1-Paare ab dem Druckbeginn
bleiben mindestens 512 Takte gegenüber Auswahlverzug plus 404
und 17 Takte zwischen Rückkehr und nächstem Timer1-Flag.

## Die Reihenfolge am Schichtende

Alle drei Aufträge haben 64 Ecken, 840 Basisbuchungen, zwei
ECMP-Zusätze und 1.202 physische E-Pulse. Bei 825 der 842
Buchungen ist die Menge schon dauerhaft gedeckt. Die 17 übrigen
sind jeweils vor der nächsten Buchung gedeckt, spätestens nach
26.136 Takten und mit mindestens 153.909 Takten Abstand zu ihr.
Der letzte Saldo ist null. XYZ in Schritten ist 5.054, 194, 2.560.

In der Reglerfolge liegt die letzte Y-Flanke der 14. Schicht
bei 204.544.968. Während Timer1 läuft, beginnt B bei 204.545.537.
Das E-Flag wird bei 204.545.664 fällig. B kehrt bei 204.545.826
zurück. COMPA beginnt einen Takt später und setzt die E-Flanke
bei 204.545.942. Bei der Entnahme 204.546.093 sind 737 bereits
ausgegeben, p = h = 0. Die anderen zwei Folgen haben in derselben
Schicht 738, p = −1 und h = 0. Die Identität Motor + p − h = 737
gilt jeweils. Die alte Voraussetzung eines ausstehenden Pulses
an jeder Schichtgrenze bleibt auf die alten Folgen beschränkt.
Der [Prüfer](reloc_active_end_check.py) verlangt hier explizit den
frühen Puls, seinen ISR-Rahmen und die ausgeglichene Schicht.

Bei M400 sind zunächst 40 Plätze belegt. Bei der letzten Entnahme
sind es null und E steht in allen drei Fällen auf 843 mit p = −1
und h = 0. DIR steht bereits rückwärts. Ab dieser Entnahme gilt

| Abstand in Takten | Ohne Pause | UDR-Fall | Reglerfall |
|---|---:|---:|---:|
| E-Rückpuls | 351 | 351 | 352 |
| Erste Prüfung der leeren Queue | 4.662 | 1.338 | 4.153 |
| Ausgang M400 | 5.630 | 2.675 | 5.121 |
| Aufruf M114 | 16.628 | 13.386 | 16.056 |

Im UDR-Fall endet der leere E-Nachlauf 302 Takte nach dem
M400-Ausgang. Auch hier liegen beide Pulsflanken davor. Alle
drei Läufe beenden den Nachlauf vor M114. Die andere Richtung
und das noch unveröffentlichte Z-Ziel aus dem [flachen Test](reloc_lower_flat.md)
sind eigene Fälle.

## Getrennte Heizfreigaben

Der [Temperaturprüfer](reloc_active_power.py) ordnet jeden positiven
Vorschlag der geschützten Übernahme, dem Vergleichswert und der
Freigabemaske seines Kanals zu. Im UDR-Fall entzieht M104 S0 bei
215.318.914 die Hotend-Freigabe. Der Regler beginnt bei 215.327.179.
Die Hotend-Vorgabe bleibt null. Das Bett wird bei 215.342.663
erneut programmiert, M140 S0 entzieht die Freigabe bei 215.357.682.
Das ergibt 62 positive Übernahmen am Hotend und 63 am Bett.
In beiden anderen Fällen kommen die letzten beiden Nullvorschläge
nach beiden Abschaltbefehlen. Es bleiben je 62 positive Übernahmen.
Die Ausgänge und Freigaben sind am Ende aus, ohne Wiederfreigabe.

Über alle drei vollständigen Aufträge bleiben mindestens 1.523.849
und 1.507.757 Takte bis zu den geschützten Timer3-Grenzen.
Ab der Verzweigung jeweils 43 Watchdog-Erneuerungen mit mindestens
1.525.840 Takten Reserve. Von 253 positiven Übernahmen in diesem
Abschnitt verwenden 16 noch die reservierte Probe trotz neuerer
Veröffentlichung. Maximal 2.088 von 6.250 zulässigen Timer3-Ticks.

## Wiederholung und Grenze

Umgebung und Verzeichnisse RA/RN, PA/PN und HA/HN wie bei
[N88](reloc_active.md). Zwei neue leere Ausgabeorte EA und EN.
Die X44-Bilder der älteren Aufzeichnung werden erneut gegen die
beiden ausgewählten Originalarchive geprüft.

    pypy3 -B parallel/a/reloc_active_end.py "$BOOT" 2992.zip 1436.zip "$OBJDUMP" 3006.zip 3006.zip "$EA"
    pypy3 -B parallel/a/reloc_active_end.py "$BOOT" 2992.zip 1436.zip "$OBJDUMP" 3006.zip 1442.zip "$EN"
    python3 -B parallel/a/reloc_active_end_check.py "$OBJDUMP" 3006.zip 1442.zip 3007.zip 1443.zip "$RA" "$RN" "$PA" "$PN" "$HA" "$HN" "$EA" "$EN"

Jeweils bytegleich auf beiden Bauwegen. SHA-256 in der Reihenfolge
148070422, 148114879, 148019629
`6c008605d59b6c7ebadd99314064fd05cb59b6720eb7a302fd97da586d044b68`.
Auch ohne die zusätzlichen Wiederholungs- und M400-Messpunkte
stimmen die übrigen Felder mit dem ersten unabhängigen Lauf
überein. 56 Gegenproben verworfen. Die vier alten N197-Folgen
und ihre zehn Gegenproben bestehen unverändert. Drei ausgewählte
vollständige Sendefolgen, kein Beweis für alle 2.560 Startlagen,
keine allgemeine Druck- oder Gerätefreigabe.
