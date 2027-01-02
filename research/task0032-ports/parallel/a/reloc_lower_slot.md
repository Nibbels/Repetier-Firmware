# H1 · Letzter Timer1-Aufruf und flache Z-Korrektur in M400

RF2000-X44 Solo, 64cd6eef, 02.01.2027. **Nach einem Widerruf vor
der Richtungswahl ist der alte E-Vergleich vor dem nächsten
Freigabeversuch schon abgearbeitet.** Die wiederholte Freigabe
kann daher mit der kürzeren Anlaufzeit gerechnet werden. Für
einen schon vor dem letzten regulären Bewegungsslot abgeschlossenen
Vorwärtspuls entfällt unter den unten genannten Timerbedingungen
auch der erste Widerruf vor DIR.

## Welcher Eintritt wird geprüft?

Der [flache Test](reloc_lower_flat.md) setzt einen noch nicht
veröffentlichten Offsetwechsel ein. Der [ELF-Prüfer](reloc_lower_slot.py)
untersucht die notwendige Zeit dazu. Es gelten die Voraussetzungen
des [regulären M400-Wegs](reloc_drain_bound.md) und des
[aktiven Vergleichs](reloc_lower_warm.md) mit folgenden Präzisierungen.

* Letzter regulärer logischer Bewegungsslot über 0x2c144,
  0x1a93a und 0x375f4. Kein direkter Auftrag, keine Pause,
  kein Scan, kein Stopp, kein weiterer Queue-Eintrag,
  keine Störung. Abschluss mit festem Rückgabewert 1.000.
* Der letzte Vorwärtspuls hat DIR positiv, I = 36 bis 40,
  OCIE0A aktiv und keinen weiteren Abschnitt in cooldownRemaining.
  Er ist vor dem gesperrten Abbau des Vorhalts fertig. Zu dessen
  Beginn gilt h zwischen 1 und 16.383 und p = h − 1. Das
  ungeänderte Vergleichsziel bleibt bis zur Bedienung gültig.
  Keine weiteren E-Buchungen ab dem Abbau. Die Subtraktion im
  verknüpften Code ergibt für jeden dieser Werte h = 0 und p = −1
  vor dem Austragen der Bewegung.
* M400 stellt zunächst die leere Queue und das bisher erreichte
  Z-Ziel fest und gibt den letzten Gegenschritt frei. Ein regulärer
  Processing-Besuch veröffentlicht ein anderes Ziel. Nur ein
  dadurch bedingter Widerruf wird betrachtet. Die Rechnung setzt
  weder eine bestimmte Häufigkeit des Falls noch eine zusätzliche
  Änderung von Mesh oder Nominalposition voraus.

## Uhr ab der letzten positiven TCNT0-Probe

Vom Zeitpunkt unmittelbar nach 0x2b2f8 bis zum nächsten offenen
Aufruf bei 0x1149c gelten folgende Untergrenzen. Gegenüber
[der früheren Rechnung](reloc_lower_warm.md) liegt der Abbau
des Vorhalts im Timer1. M400 erreicht bereits den kürzeren
[Weg mit h = 0](reloc_lower_rearm.md).

| Abschnitt | Mindestens CPU-Takte |
|---|---:|
| Ende des E-Dienstes einschließlich RETI | 47 |
| CLI bei 0x1a6f2 bis vor CALL bei 0x1a73e | 49 |
| CALL, Abbau und Rückkehr | 51 |
| Rest von finishQueuedSegment einschließlich CALL von finishMove | 38 |
| finishMove mit Queue-Entnahme und Leerlaufmeldung | 138 |
| Timer1 ab 0x2c148 bis einschließlich RETI | 105 |
| Erste Prüfung mit drain und periodischer Veröffentlichung | 1.336 |
| **Summe ohne weiteren Interrupt** | **1.764** |

Der kürzeste Weg wird je Abschnitt getrennt gerechnet. Ausgelassene
Aufrufrümpfe, Zeit bis zum nächsten Abschnitt und nicht erzwungene
Interruptarbeit dürfen null dauern. Die Zeitanteile überlappen
nicht. Die Rückkehr des letzten positiven Pulses kann auch
innerhalb von Timer1 liegen.

## Wenn der erste Widerruf tatsächlich erfolgt

Am ersten offenen Aufruf beginnt die folgende Rechnung. Das
neue Z-Ziel ist noch offen. Der leere Queue-Zweig liest den
Z-Zustand, springt über 0x11552 und 0x1155c nach 0x114ce und
löscht draining. Die Warteprüfung hat keinen Erfolg gemeldet.
Vor der nächsten Freigabe muss daher wieder ein Processing-Aufruf
erfolgen. Er darf den nächsten CMP-Tick auch auslassen.

| Abschnitt bis zur nächsten offenen Prüfung | Mindestens Takte |
|---|---:|
| 0x1149c bis vor 0x114ce | 51 |
| Widerruf und Aufruf des Dienstes | 54 |
| Bis 0x11394 ohne CMP-Tick, mit Tick mindestens 332 | 261 |
| Gemeinsamer Rest ab 0x11394 | 584 |
| Rückkante bis zum nächsten 0x1149c | 6 |
| **Zusätzlich** | **956** |

1.764 + 956 = **2.720**. Das alte Flag ist spätestens bei 2.688
fällig. Die offene Strecke über commandsBlocked erlaubt die Auswahl
vor dem nächsten CLI. Ein vorrangig gewählter regulärer Timer1
maskiert sich und öffnet für COMPA. Bis dahin bleibt p = −1 bei
positiver Richtung und gelöschter Entleerungsfreigabe. Der
[Ablehnungsweg](reloc_lower_rearm.py) maskiert den E-Vergleich.
Das gilt auch bei Z-Ausgleich noch während des ersten Besuchs
nach dem Widerruf. Für diesen Schluss wird kein weiterer Timer1
zur Mindestdauer addiert.

## Wann entfällt bereits der erste Widerruf vor DIR?

Zusätzlich seien Timer1 sauber fortgeschrieben, kein Restauftrag
in stepperWait, keine verlorene Gleichheit, keine Zählerüberläufe
während der kurzen TOP-Transaktion und der reguläre leere Eingang
beim nächsten Aufruf gegeben. Bei 0x2c172 wird der Zähler gelesen,
als TOP folgt der größere Wert aus 1.000 und Zähler + 160.
Damit ist der nächste Termin spätestens 1.001 Takte nach der
Probe fällig. Schon der Vordergrund benötigt ab dem nachfolgenden
ersten Warte-CLI 1.336. Bis zur offenen Fortsetzung bei 0x1149c
oder der unmittelbar anschließenden Auswahl muss der zusätzliche
Timer1 somit bearbeitet werden. Auch nach seiner Rückkehr bleiben
offene Befehle vor dem CLI. Bei bereitem Z-Motor kostet er wenigstens
470 Takte, bei freier Wahl der Bereitschaft mindestens 439.

Mit bereitem Motor ergeben sich 2.234 Takte. Für I = 36, 37,
38, 39 und 40 genügen daher weitere **199, 263, 327, 391 und
455** bis zur offenen Auswahl. War COMPA schon vor Beginn des
letzten Bewegungsslots zurück, zählen mindestens weitere 520
Takte bis 0x1a6f2. Darin enthalten sind 212 im Timer1-Eingang,
45 in performQueueMove, 174 in performMove, 67 in
finishQueuedSegment und 22 in updateAdvanceSteps. Insgesamt
2.754 und auch ohne die Bereitschaftsannahme noch 2.723.

Für einen im letzten Timer1 verschachtelten Puls dienen die
folgenden Marken als hinreichende Bedingungen bei bereitem Motor.
Die jeweilige Stelle muss nach seiner Rückkehr tatsächlich noch
durchlaufen werden. Es wird kein Interrupt innerhalb einer Sperre
eingesetzt.

| Noch ausstehende Stelle | Zusätzlich mindestens | DIR vor Widerruf für I bis |
|---|---:|---:|
| Prüfung bei 0x2c034 | 394 | 39 |
| Beginn von performMove bei 0x36c22 | 263 | 37 |
| 0x36e7e nach der Basisbuchung | 217 | 36 |
| 0x36f22 nach dem ECMP-Zusatz | 213 | 36 |

Unterhalb einer hinreichenden Zeit bleibt die Reihenfolge offen.
Die Rechnung nach dem Widerruf deckt auch diese Lücke ab, falls
es tatsächlich zur Sperre und zur Wiederfreigabe kommt.

## Ab der wirksamen Freigabe

Mit den [COMPA-Fristen](reloc_timer.md#compa-für-laufende-e-bedienung)
und den verknüpften Kosten aus dem Arduino-Bericht gelten ab
0x18378 im jeweils wirksamen drain folgende Obergrenzen.

* Bleibt die erste Freigabe bis DIR wirksam, sind vom ursprünglichen
  Vergleich höchstens 2.688 − 428 Takte übrig. Mit 4.234 für
  die Bedienung, 6.922 für die folgende Bedienung und einem
  zusätzlichen Takt ergeben sich **13.417 Takte**.
* Nach dem Widerruf startet der Vergleich mit höchstens 192
  Takten. Damit genügen **11.349 Takte** bis zum Rückpuls.
  Das gilt auch bei einer Ablehnung bereits vor dem ersten drain.

Nach DIR bleibt die Flanke trotz erneut geänderter Z-Höhe
ausführbar, solange die anderen Bedingungen erhalten bleiben.
Die beiden Zahlen schließen die Wartezeit auf Z und die nächste
erfolgreiche Vordergrundprüfung aus. Dafür gelten weiterhin die
[getrennten Fortschrittsbedingungen](reloc_drain_bound.md).
Ein erfolgreicher Druck oder eine solche verschachtelte Ankunft
in einem realen Auftrag folgt daraus noch nicht.

Beide X44-Programme, 36 Gegenproben und alle 64 Timer0-Phasen
je Intervall. Eingaben wie bei der [DIR-Prüfung](reloc_lower_dir.md).

    python3 -B parallel/a/reloc_lower_slot.py "$FW" "$OBJDUMP" 3006.zip 1442.zip 3007.zip 1443.zip
