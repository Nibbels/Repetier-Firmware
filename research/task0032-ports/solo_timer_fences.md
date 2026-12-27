# Solo · Timer0 während einer Einstellungs- oder mechanischen Sperre

**Die bisher vorausgesetzte Höchstzahl mechanischer Rückwege entfällt.** Für RF2000-X44 im geprüften Betrieb einschließlich einer andauernden Sperre bleiben mindestens 194 CPU-Takte bis zum nächsten Vergleich von B und 845 bis zum nächsten Überlauf. Bei E-Intervall 36 beträgt die zweite Reserve 1.083 Takte. Das sind Rechengrenzen für das verknüpfte Abbild, keine gemessenen Laufzeiten.

[solo_timer_fences.py](solo_timer_fences.py) wiederholt die [Grundrechnung](solo_timer_carry.md) und die [Prüfung der frühen Rückwege](solo_timer_bypass.md). Dieselben Eingaben, Python ab 3.11 mit aktiven Assertions und NetworkX 3.4.2 verwenden.

```sh
python3 -B "$R/solo_timer_fences.py" "$CURRENT" "$ARDUINO"
```

CURRENT ist der saubere Checkout `1b16d032`, ARDUINO das vollständige Archiv #2995. Weiter gelten die dort geprüften Vektoren, Registerzugriffe und Eigentümer, gültige Objektzugriffe und Stack, der initialisierte CTC-Modus von Timer1 ohne Vorteiler und das laufende Timer0-Raster. Alle wirksamen E-Intervalle liegen zwischen 31 und 254 Timer0-Ticks, einschließlich eines etwaigen positiven Rests für die autonome Fortsetzung. Die Wartezeit nach Richtungswechsel ist 40. Das absichtliche Abschalten der Uhren beim Neustart ist ausgenommen.

## Ergebnisse bis zur jeweiligen Frist

A bezeichnet COMPA, B bezeichnet COMPB. Die Spalten unterscheiden den Fall ohne mechanischen Rückweg, eine schon beim Schnitt bestehende Sperre und die erste Sperre während des Wartens. Die zweite Zeile ist bereits auf das Zielflag umgerechnet. Einheit ist ein CPU-Takt.

| Ereignis | Ohne mechanischen Rückweg | Schon gesperrt | Neu gesperrt | Strikte Frist |
|---|---:|---:|---:|---:|
| B bis OCR0B ohne laufenden Vorgänger | 3.708 | 3.628 | 3.838 | 4.032 |
| B bis OCR0B mit laufendem Vorgänger | 2.819 | 1.935 | 3.436 | 4.032 |
| Überlauf bis Quittung, I zwischen 31 und 254 | 15.457 | 9.603 | 15.539 | 16.384 |
| Überlauf bis Quittung, I = 36 | 15.220 | 9.603 | 15.301 | 16.384 |

## Warum A nach der Sperre wegfällt

Das Fehlerbyte bei `0x0aa2` gehört `PrintJob`. Die Methoden in `PrintJob.h` erlauben den Übergang von null auf 7 oder 8, die Freigabe des Rückzugs von 8 auf 9 und seinen Abschluss mit 10. Einstellungen können eine mechanische Sperre ablösen. Aus 1 bis 6 gibt es keinen Übergang zu 7 bis 10. Kein Fehlerzustand wird in diesem Boot auf null zurückgesetzt.

Die Schreibstellen für 7, 8 und 9 liegen ausschließlich im Vordergrund. Der Prüfer kontrolliert die sieben Vektorgraphen und folgt in allen betroffenen Vordergrundkontexten den Wegen von `0x116a0` bzw. `0x3307e` über `0x246ba` bzw. `0x1ec84` zum Abschalten von OCIE0A bei `0x1ec6e`. Bis dahin bleibt I gelöscht. Ein Schnitt nach dem Fehlerbyte, aber vor dem Löschen von OCIE0A, zählt bereits als gesperrt. Dazwischen kann kein A ausgewählt werden. Die einzige erneute Freigabe im laufenden Betrieb bei `0x2ee72` liegt hinter dem Test bei `0x2edde`. Ein gesetztes Fehlerbyte führt direkt zum RET.

Bei durchgehend freigegebenem, wartendem A kann daher kein mechanischer Rückweg dazwischenkommen. Für eine letzte terminale Rückkehr mit Abschalten von Timer1 reicht der Eintritt aus der Grobsumme zuzüglich eines weiteren Vordergrundabschnitts. Mit A selbst ergeben sich höchstens `4369 + 1006 + 262 = 5637` Takte. Für ein beibehaltenes Ziel gilt einschließlich der Freigabe `5637 + 9 < 16320`. Die für die Abtastprüfung verwendete gröbere Zahl 9.573 genügt damit unabhängig von jeder Annahme zur Wiederholrate.

## Wie viele frühe Rückwege in die Wartezeit passen

Die Zählung beginnt mit der **ersten mechanischen Timer1-Auswahl**. Bei einem angeschnittenen Rückweg zählt dieser Aufruf ganz. Bis zur Zielauswahl wartet durchgehend B oder der Überlauf, oder ein früherer B der betrachteten Folge läuft noch. Der letzte terminale Weg schaltet Timer1 ab. Ein neuer regulärer Timer1 müsste an den drei ersten offenen Stellen drei B einschieben, um überhaupt weiterzukommen. Selbst zwei aufeinanderfolgende B mit einer ADC-Veröffentlichung und den beiden Fortsetzungsbefehlen brauchen höchstens `1402 + 690 + 2 = 2094` Takte. Auch bei einem schon wartenden B ist ein dritter erst nach mindestens 4.096 Takten möglich. Der reguläre Weg schreibt vor der ersten Öffnung zwar den vorläufigen TOP 61.000, hat sich dabei aber schon selbst gesperrt. Bis zur Zielauswahl kann er OCIE1A nicht wieder freigeben. Zwischen zwei mechanischen Auswahlen in dieser Folge kann er daher nicht liegen.

Damit schreiben alle bis dahin wiederholten mechanischen Aufrufe denselben TOP 3.000. Die erste Auswahl quittiert das alte Flag. Bis zum ersten neuen TOP kann noch ein altes Flag hängen bleiben. In diesem Fall hat der zugehörige Vergleich den Zähler erneut begonnen. Ohne altes Flag kann die nächste Gleichheit unmittelbar nach dem Schreiben liegen. In beiden Fällen brauchen j Auswahlen ab der ersten mindestens `(j − 2) × 3000` Takte. Ein verpasster TOP oder zusammenfallende Flags können die Zahl der Auswahlen nur verringern.

Sei b die Zahl der noch möglichen verdrängenden B. Bis unmittelbar vor der j-ten Auswahl kostet die gesamte Folge höchstens

```text
(j − 1) × 306 + F(j + b) + 6 + B(b)
```

F ist die gemeinsame Vordergrundkurve ohne Zuschlag für A. Jede frühere Rückkehr kann einen offenen Befehl ermöglichen, hinzu kommt ein angeschnittener Befehl. B(0) ist null, sonst gilt `B(b) = 1402 + (b − 1) × 690`. Sobald diese Summe kleiner als die Mindestzeit ist, kann Auswahl j nicht stattfinden. Für b von 0 bis 5 folgen der Reihe nach **2, 3, 3, 3, 3 und 4** höchstens mögliche Rückwege. Diese Zahlen gelten während des zusammenhängenden Wartens. Sie sind keine Aussage zur Anzahl in einem beliebigen gleitenden Zeitfenster.

## Kosten bis zur Auswahl

Die drei Fenster aus der Grundrechnung verwenden H = 4.032, 8.128 und 16.384 Takte und b = 0, 1 und 5. Für einen schon laufenden B wird bei den beiden längeren Fenstern ein weiterer B bezahlt. Der gemeinsame Anteil besteht aus 111 für einen anderen laufenden Dienst, sechs für einen angeschnittenen Befehl, den B-Kosten und 112 bis OCR0B bzw. 74 für Sichtbarkeit und Quittung des Überlaufs. Beim zweiten Fenster werden nach der Rechnung 4.096 Takte abgezogen.

**Ohne mechanischen Rückweg** genügt die alte Rechnung mit j = 0 und einer möglichen letzten Notverriegelung. Dazu zählt auch ein alter regulärer Timer1, der das ganze Fenster über aktiv bleibt. Sein beliebiges Teilstück wird durch die Fragmentkurve begrenzt.

**Sperre schon aktiv.** Ein vor der ersten Öffnung angeschnittener regulärer Timer1 kann die drei offenen Stellen wegen der fehlenden A nicht vollständig passieren. Ein älterer Timer1 ab der ersten Öffnung darf zurückkehren. Sein Endstück hat höchstens 1 + b offene Befehle. Hinzu kommen F(1 + b + 1 + j + 1), j mal 306 und höchstens 404 für einen letzten Eintritt, etwa durch eine zwischenzeitliche Freigabe des Rückzugs. Die beiden zusätzlichen Einsen in F berücksichtigen die Rückkehr des alten Timer1 und eine etwaige letzte terminale Rückkehr.

**Erste Sperre im Fenster.** Bis zur Veröffentlichung müssen alle früher ausgewählten Timer1 beendet sein. Wie in der Grundrechnung kostet jeder neue reguläre Durchgang mindestens zwei B. Mit m solchen Durchgängen bleibt für die mechanischen Aufrufe das Budget b − 2m. Das schließt einen vor der ersten Öffnung angeschnittenen regulären Eintritt in m ein. Die bereits erklärte Abstandsrechnung für A liefert `a = 1 + floor((H + 262) / g)`, mit g gleich 2.150 oder 2.470.

Der Prüfer bewertet die 107.545 Vordergrundzustände einschließlich der 60 vollständig gesperrten Aufrufkontexte erneut. Jede Veröffentlichung von 7 oder 8 erhält 1.048.576 zusätzliche Takte, jede Freigabe von A oder des Rückzugs 65.536. Bis zu 23 offenen Befehlen beträgt der größte Wert 1.048.576 + 1.041. Damit ist auf einem Weg mit Veröffentlichung weder eine zweite Veröffentlichung noch eine der beiden Freigaben möglich. Der Prüfer zieht den Zuschlag für die Veröffentlichung wieder ab. Die so gewonnene Kurve bezahlt die gesamte Vordergrundarbeit dieses Falls einschließlich EEPROM.

Damit reichen `n = a + 1 + m` Auswahlen von A. Die Eins und m decken die erneuten Freigaben im alten Endstück und in den neuen Aufrufen ab. Deren Zeitkosten sind in den Timer1-Kurven bereits enthalten. Die Grenzen für offene Befehle sind

- `kT = 1 + n + b` für die regulären Timer1-Durchgänge zusammen,
- `kF = 1 + n + b − 3m + 1 + m + j + 1` für den Vordergrund.

Mindestens 3m Rückkehren führen in Timer1. Im Vordergrund zählen die Rückkehr eines alten Timer1, die m regulären und j mechanischen sowie eine letzte terminale Rückkehr. Auch mit zwei vorsorglich mitgezählten Vordergrundfreigaben bleiben beide Grenzen bei höchstens 23. Ein erster 24. offener Befehl würde schon vorher mehr Rückkehren verlangen. Auch eine erste Rückzugsfreigabe nach der Veröffentlichung wäre bis zu ihrer Ausführung auf einen solchen Weg angewiesen. Daher darf die engere Kurve ohne diese beiden Zuschläge benutzt werden.

Das alte Endstück erhält höchstens 1 + a + 1 + b offene Befehle. Jeder der m neuen Durchgänge kostet 400 bis zur ersten Öffnung zuzüglich seiner Präfixkurve. Bei m = 2 kann einer der beiden höchstens die Hälfte von kT verbraucht haben. Der andere erhält die ganze Grenze. Dazu kommen die Vordergrundkurve für kF, je 236 für a, je 306 für j und höchstens 306 für eine letzte terminale Rückkehr. Bei wechselndem Intervall und H = 16.384 ergeben sich für m = 0, 1 und 2 die Werte 11.525, 13.642 und 15.539.

Die Rechnung ersetzt die bisherige Zählbedingung für mechanische Rückwege unter den genannten Voraussetzungen. Sie qualifiziert keine kürzeren oder aufgeteilten E-Intervalle, keine UART-Dauerlast und keine physische Rückzugsfahrt. `releaseProof=False`.
