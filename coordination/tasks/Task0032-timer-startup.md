# Task0032 · Start der Heizung und Timer0-Überlauf

**20.12.2026 · Entwicklungsstand [#2943](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49956613411).** Die Firmware startet weiterhin mit OCR0B = 64. Der alternative Startwert 95 bleibt ein [Versuch im Modell](Task0032-timer-phase.md). Die Prüfungen für [Überlauf](#kurze-timer1-wiederholungen-und-wartezustände), [PWM](#pwm-bei-kurzen-timer1-aufrufen) und [UART](#erstes-uart-byte-während-einer-wartephase) ergänzen die Startprüfung vom 17.12. Punkt 5 bleibt offen.

## Vom Start zur ersten Heizflanke

Der [Prüfer](https://github.com/Nibbels/Repetier-Firmware/blob/c826848ebecdcca5a509326b9ca4d5c58a3ed4c2/tools/task0032-boot-phase.py) führt getrennte Ausschnitte von `main` sowie die verknüpften PWM-, Messwert- und Freigabepfade auf allen vier Boards aus. Die Zwischenstücke der Initialisierung und konkurrierende Interrupts fehlen. Vorausgesetzt sind ein gültiger Stack, die initialisierten Daten, r1 = 0, ein regulärer Start ohne Wiederanlauf nach Fehler und anfangs ausgeschaltete Heizpins. Die Prüfung kontrolliert die Registerschreibvorgänge am Port, auch ein kurzes Einschalten vor einem späteren Ausschalten.

- Vor der PWM-Freigabe werden die angeforderten Leistungen gelöscht. Timer3 ist bereit. Das Löschen des alten COMPB-Flags und die Freigabe erfolgen unter Interruptsperre. Beide anderen Timer0-Flags bleiben im Test gesetzt.
- Der Startcode programmiert den Fortschrittsvergleich von Timer5 auf 12.500 und startet den Zähler, bevor er den Watchdog als aktiv markiert. Die beiden WDTCSR-Schreibvorgänge liegen drei CPU-Takte auseinander. Erst anschließend lässt der Code Interrupts zu.
- Für beide Startwerte laufen je Board 256 PWM-Aufrufe vor und getrennt davon 256 nach Watchdog-Aktivierung. Alle 4.096 Aufrufe ohne Freigabe bleiben an sämtlichen Heizpins aus. Pro Aufruf ist eine abgeschlossene ADC-Wandlung mit Rohwert 512 vorgegeben. Die Firmware wählt die Kanäle, bildet die 32er-Blöcke und veröffentlicht die Werte. Timerstände sind Eingaben. Die Zeit bis zur Wandlung und der restliche Bootablauf werden nicht nachgebildet.
- Zehn Heizkanäle über die vier Boards, zwei Startwerte und sieben Bedingungen ergeben 140 erste Anforderungen. Die Firmware reserviert den Messwert selbst. Mit gültiger Freigabe entstehen alle 20 erwarteten Einschaltflanken am richtigen Ausgang. Ohne aktiven Watchdog, bei gesperrten Einstellungen, fehlendem oder zu altem Messwert, gesetztem Timer5-Flag oder nur vier verbleibenden Timer5-Ticks bleibt die Flanke aus. Eine verbrauchte Reservierung erneuert die Freigabe nicht.
- Aus jedem gültigen Zustand vor der ersten Flanke werden vier Gegenproben abgezweigt. Ein anstehendes Vergleichsflag oder vier Restticks an Timer3 oder Timer5 verhindern in allen 80 Fällen die Flanke und löschen die Leistung.

[Alle vier CI-Jobs](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50007328726) verwenden das unveränderte Artefakt `17075476178` zu [32aaa27b](https://github.com/Nibbels/Repetier-Firmware/commit/32aaa27be99367a2d2836580fc2b2e042d80c9e8). SHA-256 `e19fcbb3ca9a244423fba8005ae640c6f735ca6f5fab251f85fe06eef7e9f870`. Der Prüfablauf lädt die Eingabeprüfungen und Kostentabellen aus genau diesem Quellstand. Ein voriger Lauf mit älteren Prüfsummen vom Diagnosezweig brach beim Quellvergleich ab.

Die 256 Vorab-Aufrufe sind eine Belastungsprobe für den ausgeschalteten Zustand. Sie geben keine gemessene Startdauer wieder. Bei 95 wird OCR0B im Modell nach dem Einrichtungsausschnitt und vor dem ersten simulierten PWM-Dienst gesetzt. Es gibt keinen kompilierten 95er-Build. Die Lage des ersten Flags wurde [getrennt untersucht](Task0032-timer-phase.md). Aussagen über Stromfluss am Drucker sind damit ausgeschlossen.

## Timer0-Überlauf unter überlagerten Interrupts

Die [Rechnung vom 17.12.](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50007783566) erweitert den Kreis der zulässigen Timer1-Pfade. Die strengere alte Grenze von 14.422 Takten bleibt für die [bisherige reine Queue-Bedingung](Task0032-planner-cost.md) erhalten. Die Werte unten gelten für den größeren Bereich. Sie sind obere Rechengrenzen bis zur Bestätigung des Überlaufs in CPU-Takten.

| Board | Bei höchstens 11 E-Diensten | Bei 12 E-Diensten | Kleinste Reserve vor 16.384 |
|---|---:|---:|---:|
| RF1000 | 15.470 | 14.846 | 914 |
| RF2000 | 16.316 | 15.716 | 68 |
| RF2000v2 | 16.316 | 15.716 | 68 |
| RF2000-X44 | 15.635 | 15.014 | 749 |

**Geltungsbereich.** Es gelten die [Grundannahmen der verknüpften Analyse](Task0032-point5.md#wann-die-interruptgrenzen-gelten) über Code, gültige Daten, Timerbesitz, Prioritäten und ungestörten Druck. Timer1 maskiert sich selbst. Alle anderen betrachteten Dienste laufen ohne Verschachtelung oder zusätzliche Wartezeit. Für Timer1 gilt die geprüfte Gruppe mit einem Slot. E-Periode fest bei 36 bis 254 Timer0-Ticks, Anfangsrest null oder ebenfalls 36 bis 254. Keine externen E-Starts, keine Umkonfiguration, Störung, Abschaltung oder Rücksetzung. Die regulären PWM-, ADC-, Kompensations- und Tastenzähler laufen durch. OVF und COMPB bleiben freigeschaltet, der vorherige Überlauf wurde vor dem nächsten bereits bestätigt. Ein noch laufender Rest ist berücksichtigt. Für Timer1 genügt eine der beiden Bedingungen.

- Höchstens vier Aufrufe schneiden die Wartezeit, einschließlich eines bereits laufenden Aufrufs.
- In je drei aufeinanderfolgenden vollständig innerhalb der Wartezeit liegenden Timer1-Aufrufen gibt es zusammen mindestens 20 Instruktionen, an denen ein anstehender Interrupt zugelassen ist. Die Endstücke dürfen beliebige geprüfte Pfade nehmen. Das genügt insbesondere bei einem Wechsel der bisherigen markierten Queue-Pfade mit dem Pfad durch `idleCorrectionAdmissionGate`. Beide liefern auf allen vier Boards mindestens acht solche Instruktionen je vollständigem Aufruf.

### Wie die Grenzen zustande kommen

1. **PWM bei Überlauf.** Der [Prüfer für den Überhang](https://github.com/Nibbels/Repetier-Firmware/blob/f60387718fbcad8b0b137a77ddc4c7c056a9f688/tools/task0032-timer-carry.py) betrachtet einen physischen Überlauf und höchstens 16.383 Folgetakte. Die letzte mögliche PWM-Anforderung vor dem Überlauf liegt 4.032 Takte zurück, mit Startwert 95 noch 2.048. Ein PWM-Dienst benötigt einschließlich Eintritt höchstens 1.786 Takte. Wenn er noch läuft, kann hinter ihm kein weiteres altes Flag entstanden sein. Bei noch ausstehender Auswahl hält das Flag nur eine Anforderung. Es gibt also höchstens einen alten und vier neue Dienste.
2. **Getrennte Kosten.** Bis zur Sichtbarkeit des Überlaufs werden 64 Takte berechnet. Ist ein alter PWM-Dienst dann noch aktiv, kann kein niedriger priorisierter Dienst gleichzeitig laufen. Wartet das alte Flag noch, hatte es seit mindestens 2.048 Takten Vorrang. Ein zuvor gestarteter niedrigerer Dienst braucht höchstens 120 Takte. Ist das alte PWM-Ereignis dagegen bereits erledigt, bleiben maximal vier neue und ein niedrigerer Dienst. Berechnet wird das Maximum aus beiden Fällen. Ein neues Flag genau bei Takt 64 zählt als neu. Die Tastenabfrage tritt wegen der Zählerrotation in fünf Aufrufen höchstens dreimal auf. Beim RF2000 und v2 kosten die beiden Alternativen höchstens 3.858 und 3.337 Takte.
3. **Zahl der Aufrufe.** Der [Prüfer für E-Neustarts](https://github.com/Nibbels/Repetier-Firmware/blob/f60387718fbcad8b0b137a77ddc4c7c056a9f688/tools/task0032-timer-arms.py) arbeitet auf dem vollständigen verknüpften Timer1-Graphen. Vor dem ersten fünften Timer1- oder dreizehnten E-Aufruf sind höchstens zwölf E- und fünf PWM-Dienste beteiligt. Zwei weitere Zulassungsstellen decken die Anfangssituation ab. Timer1 kann nicht in einen zweiten Timer1 zurückkehren. Somit gibt es höchstens 19 offene Instruktionen innerhalb von Timer1. Vor dem fünften Timer1 wären drei innere Aufrufe abgeschlossen, die unter der zweiten Bedingung mindestens 20 brauchen. Bei höchstens vier Timer1-Aufrufen findet der Graph selbst mit 19 offenen Instruktionen höchstens vier Aufrufe von `startTimer`. Auch erfolglose Versuche zählen.
4. **Zwölfter E-Dienst.** Ein bereits laufender sowie der erste neu ausgewählte E-Dienst werden separat gezählt. Danach liegen zwischen zwei Auswahlen mindestens 2.304 Takte oder es ist ein Neustart nötig. Selbst die kurze Variante kostet mindestens 97 Takte im vorherigen E-Dienst. Sieben lange und drei kurze Abstände benötigen 16.419 Takte. Daher braucht der zwölfte E-Dienst mindestens vier Neustarts und der dreizehnte mindestens fünf. Für zwölf werden auf jedem Pfad pro Startversuch 20.000 Recheneinheiten addiert und erst nach der Maximierung über alle Ausführungswege viermal 20.000 abgezogen. Jeder mögliche Pfad mit wenigstens vier Versuchen bleibt so vollständig abgedeckt. Bei pauschaler Kombination unabhängiger Maxima ergäben sich auf RF2000 und v2 16.813 Takte. Die gemeinsame Rechnung ergibt 15.716.

Die [unabhängig vorgegebene Anzahl der Dienste](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50006790099) und die [gemeinsame Pfadauswertung](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50007328783) sind getrennt nachprüfbar. Die 68 Takte sind keine allgemeine Reserve für zusätzliche Firmwarearbeit und keine UART-Reserve.

## Kurze Timer1-Wiederholungen und Wartezustände

**20.12.2026 · Für den regulären Queue-Betrieb auf #2943 ist die Wartezeit bis zur Bestätigung des Timer0-Überlaufs auch bei wiederholten kurzen Aufrufen begrenzt.** Die Rechnung benötigt weder eine vorgegebene Aufrufzahl noch die Dreierbedingung. Sie erlaubt beliebige Mischungen der unten erfassten Pfade. Die Werte sind obere Rechengrenzen in CPU-Takten. Am Code des Druckers hat sich nichts geändert.

| Board | Höchstens ein Timer1-Aufruf | Mehrere Aufrufe | Reserve vor 16.384 |
|---|---:|---:|---:|
| RF1000 | 9.775 | 14.546 | 1.838 |
| RF2000 | 10.618 | 15.362 | 1.022 |
| RF2000v2 | 10.618 | 15.362 | 1.022 |
| RF2000-X44 | 9.885 | 14.706 | 1.678 |

**Welche Aufrufe zählen.** Es gelten die obigen Annahmen zu Timerbetrieb, E-Periode, Vorrang, Stack, gültigem Kontrollfluss und einem Slot. Von den beiden Zusatzbedingungen zur Aufrufzahl wird keine übernommen. Jeder angeschnittene Aufruf muss mit seinem vollständigen Weg zu einer der folgenden Gruppen gehören, auch an beiden Fensterrändern. Der aktive Eintrag bleibt während der Auswahl stabil und zählt zur Queue. Ausgeschlossen sind Fehlerzustände, Rückzug, Direktbetrieb, Pause, Bremsen und das Verwerfen einer vorbereiteten Bewegung.

- **Kein aktiver Eintrag.** Vor dem Zugriff auf die Queue liegt die Leerlaufkorrektur mit mindestens acht offenen Instruktionen. Das deckt eine leere Queue, ein blockiertes erstes Element, den unterfüllten oder abgeschlossenen Warmup und einen erneuten Versuch nach `releaseFront()` ab. Der Prüfer vergleicht beide Adressbytes des aktiven Zeigers und die Freigabewege im verknüpften Code. Auch eine CMP-Fortsetzung besitzt mindestens acht Öffnungen.
- **Aktiver Eintrag.** Planung, Start und Abschluss des Energieprofils sowie der gesamte Queue-Schritt sind erfasst. Der Einstieg in den Schritt zählt auch dann, wenn die Z- oder E-Prüfung ihn vor der ersten Flanke zurückstellt. Dafür reichen im Graphen zwei Öffnungen.
- **Warten auf den E-Rest.** Nach dem letzten logischen Schritt kann ein neuer Aufruf den aktiven Eintrag behalten. Der geprüfte Rücksprung bei ausstehenden E-Schritten liefert 1.000 und führt ohne CMP-Fortsetzung über den kurzen Vergleichspfad. Schon eine Öffnung reicht aus. Bei einer Öffnung kostet der Rumpf höchstens 539 Takte, mit weiteren Öffnungen höchstens 540. Der Eintritt kommt hinzu. Der Rückgabewert begründet keinen Mindestabstand zum nächsten Aufruf. Ein altes Vergleichsflag darf eine Fortsetzung auslösen.

### Warum kurze Aufrufe die Frist einhalten

1. Der erste Timer1-Aufruf darf bei Sichtbarkeit des Überlaufs bereits laufen. Ab dem zweiten Aufruf braucht jede ausgeführte offene Timer1-Instruktion die Rückkehr aus einem vorrangigen E- oder PWM-Dienst. Andernfalls wäre der Überlauf bereits ausgewählt. Timer1 kann sich selbst nicht unterbrechen.
2. Vor dem siebten solchen Dienst in einem neu begonnenen Aufruf gab es höchstens sechs Rückkehrmöglichkeiten. Bis dahin zeigt der Graph keinen E-Neustart. Bei `a` E- und `b` PWM-Auswahlen müssen mindestens `max((a−1)·2304, (b−2)·4096)` Takte verstrichen sein. Für PWM dürfen ein altes und ein sofort folgendes neues Flag zusammentreffen. Für alle Aufteilungen mit höchstens fünf PWM-Diensten fehlen mindestens 1.872 Takte bis zur siebten Auswahl. Der siebte Dienst entfällt damit ebenso wie ein E-Neustart in diesen Aufrufen.
3. Über die gesamte Folge ab dem zweiten Aufruf ist auch die zehnte Auswahl ausgeschlossen. Vorher sind höchstens neun Öffnungen in Timer1 und neun im Vordergrund möglich. Eine Vordergrundöffnung benötigt einen dort unterbrechenden Dienst oder einen zurückgekehrten Timer1-Aufruf, der selbst mindestens einen Dienst benötigte. Der Prüfer kombiniert vollständige Aufrufe mit einem letzten Anfangsstück. Eine zweite Rechnung zählt alle 1.023 Verteilungen für null bis neun Öffnungen auf und vergleicht die Maxima je Aufrufzahl. Beim RF2000 und v2 rechnet der Prüfer mit 5.273 Takten Timer1-Arbeit, 1.305 Vordergrundtakten, 90 Takten Zuschlag und den früheren Diensten. Zur zehnten Auswahl fehlen selbst dann mindestens 220 Takte. Der letzte Dienst darf seine eigene Auswahl nicht mit seiner Laufzeit begründen.
4. Vor einem zwölften E-Dienst wären höchstens 18 Timer1-Öffnungen möglich. Nur das erste Teilstück kann neu starten, dort höchstens zweimal. Acht lange Abstände benötigen bereits 18.432 Takte. Damit sind höchstens elf E-Dienste möglich. Schneiden mehrere Timer1-Aufrufe das Fenster, muss der erste bis RETI laufen. Dieses Endstück hat bei höchstens 18 Öffnungen maximal einen Startversuch. Dadurch sinkt die Grenze auf zehn E-Dienste. Die gemeinsame Zeitrechnung enthält auch die Sichtbarkeit, den PWM-Überhang, den Vordergrund und den Eintritt zur Überlaufbestätigung.

[Prüfer mit Pfadkontrollen](https://github.com/Nibbels/Repetier-Firmware/blob/35d3a4bfa1802bda463c1c28c01e9252caaeb35a/tools/task0032-timer-waits.py) · [Vier Boardprüfungen](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50558669987) · [Start- und Überhangkontrollen](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50558395828). Alle verwenden das oben bezeichnete Archiv #2943. Die Abstände von 1.872 und 220 Takten dienen dem Ausschluss weiterer Dienste. Sie sind keine zusätzlichen Reserven.

## PWM bei kurzen Timer1-Aufrufen

**20.12.2026 · Auf #2943 bleiben mindestens 55 CPU-Takte bis zum nächsten Vergleich.** Die Grenze von 3.738 Takten bleibt für die früher geprüften Bewegungspfade bestehen. Unter den obigen Bedingungen für Wartepfade erreicht die neue Obergrenze 3.977 Takte. Das betrifft die Zeit vom sichtbaren COMPB-Flag bis zum Schreiben von OCR0B. Heizleistung, Perioden und Startwert 64 sind unverändert.

| Board | Ohne Überhang | Ein Vorgänger | Zwei Vorgänger | Kleinste Reserve vor 4.032 |
|---|---:|---:|---:|---:|
| RF1000 | 3.650 | 3.315 | 1.822 | 382 |
| RF2000 | 3.977 | 3.962 | 2.528 | 55 |
| RF2000v2 | 3.977 | 3.962 | 2.528 | 55 |
| RF2000-X44 | 3.706 | 3.458 | 1.936 | 326 |

Der [PWM-Prüfer](https://github.com/Nibbels/Repetier-Firmware/blob/3a1d7b1c3974bb5cf327d8c3b22419719853abe6/tools/task0032-wait-pwm.py) setzt ein sauberes PWM-Raster oder bereits rechtzeitig bediente Vorgänger voraus. Für ein erstes hypothetisch verspätetes Schreiben verfolgt er überlappende Dienste bis zu zwei Rasterpunkte zurück. Beim zweiten Vorgänger lässt er zusätzlich einen schon laufenden PWM-Dienst als möglichen Überhang zu. Je Vorgänger sind 4.096 Takte abgezogen.

- Ab dem ersten nach Sichtbarkeit neu ausgewählten Timer1-Aufruf fehlen für einen siebten verschachtelten Dienst die nötigen Takte. Bis dahin kommt kein E-Neustart vor. Für die gesamte Folge dieser neuen Aufrufe lassen sich in den drei Spalten höchstens ein, drei bzw. vier neue E-Dienste unterbringen. Ohne Überhang würde ein zweiter E-Dienst mindestens 2.304 Takte erfordern. Die Folge bis zu seiner Auswahl kostet mit dem ersten Dienst auf RF2000 und v2 höchstens 2.249 Takte.
- Der beim Anstehen des Flags bereits laufende Timer1 kann einen anderen Weg nehmen. Sein Endstück bis RETI erhält eine zusätzliche Anfangsinstruktion. Bleibt ein aktiver Eintrag möglich, gibt es im relevanten Endstück keinen E-Neustart. Bei reiner Leerlaufarbeit ist ein Neustart zulässig. Da nur Timer1 einen neuen Eintrag aktiviert, führt der nächste Aufruf dann zuerst über die Leerlauf- oder CMP-Freigaben. Beide haben mindestens acht offene Instruktionen, auch wenn danach eine Aktivierung folgt. Eine Wiederholung des E-Wartens direkt nach der Freigabe desselben Eintrags ist damit ausgeschlossen.
- Liegt das betrachtete Intervall vollständig in einem Timer1-Aufruf, verwendet der Prüfer separat ein beliebiges inneres Teilstück mit bis zu zwei E-Neustarts. Alle Wege rechnen mit den Kosten des Schreibens und der vorrangigen E-Dienste.

[Prüfung der Aufrufwechsel](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50559377393) · [PWM-Rechnung](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50559486775) · [Kontrolle beider Freigabewege](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50559646563).

## Erstes UART-Byte während einer Wartephase

**Für die geprüften Kombinationen endet die erste UDR-Lesung spätestens nach 1.274 von 1.280 Takten.** Das gilt für einen anfangs leeren Empfangspuffer und eingeschalteten RX bei 250.000 Baud, 8N1. Das dritte Zeichen kann zwei Zeichenzeiten nach dem ersten fertig sein. Die 33 Takte von der RX-Auswahl bis zur Lesung sind enthalten. Die [acht Takte aus der Phasensuche](Task0032-timer-phase.md) betreffen andere Lastfolgen und bleiben maßgeblich für diese Replays.

Die erste Tabelle zeigt die Maxima über alle vier Boards. Sie erlaubt jede Ankunftsphase innerhalb des angegebenen Timer1-Aufrufs, auch während eines verschachtelten Dienstes. Ein solcher Dienst zählt bereits zum angegebenen Budget. Neben Timer1 sind höchstens die genannten Dienste bis zur Lesung oder Frist zulässig. Basis-PWM enthält weder Heizrahmenwechsel noch ADC-Veröffentlichung, Kompensationswechsel oder Tastenabfrage. PWM mit Tasten erlaubt zusätzlich die Abfrage.

| Timer1-Pfad | Weitere Dienste | Takte bis UDR | Reserve |
|---|---|---:|---:|
| Blockiert oder Warmup noch unterfüllt | Basis-PWM | 1.187 | 93 |
| Blockiert oder Warmup noch unterfüllt | E und Überlauf | 1.242 | 38 |
| Warmup beendet | E | 1.227 | 53 |
| Warmup beendet | E und Überlauf | 1.252 | 28 |
| Warmup beendet | Basis-PWM | 1.269 | 11 |
| Aktiver E-Rest | Basis-PWM | 1.216 | 64 |
| Aktiver E-Rest | PWM mit Tasten | 1.274 | 6 |
| Abgelehnter Schritt mit kurzem Vergleichspfad | Basis-PWM | 1.167 | 113 |
| Abgelehnter Schritt, beide Vergleichspfade | Keine | 993 | 287 |
| Abgelehnter Schritt, beide Vergleichspfade | E | 1.232 | 48 |

**Warum nach dem Warmup eine CMP-Fortsetzung folgt.** Auf allen vier Boards liefert der verknüpfte Code nach dem Entfernen des Warmup-Eintrags 100.000. Bei einem alten Flag speichert er 100.001 Resttakte, sonst mindestens 100.000 − 65.535 = 34.465. Solange niemand diese Restzeit verwirft, führt der nächste Aufruf in jedem Fall durch das CMP-Fenster. Der Prüfer verteilt die konkurrierenden Dienste auf Warmup-Aufruf, Vordergrund und Fortsetzung. Er rechnet den Eintritt nur dort an, wo dieser tatsächlich noch im betrachteten Intervall liegen kann. Ein vollständiger Warmup-Aufruf ab Eintritt bräuchte mehr Freigaben als hier verfügbar sind. Der Vergleich mit einem beliebigen Leerlauf- oder CMP-Folgepfad bleibt als Gegenprobe erhalten.

Das erlaubt die Kombination aus E und Überlauf auch bei gesetztem Flag. Die engste Warmup-Schranke ergibt sich mit Basis-PWM auf RF2000-X44. Sie lässt elf Takte bei nomineller Baudrate. Das ist eine rechnerische Reserve für genau diesen Fall. Die Eingangsbedingungen der früheren Phasensuche bleiben unverändert.

**Bedingungen für den Folgeaufruf.** Nach der Rückkehr in den Vordergrund muss innerhalb von fünf Takten wieder ein Interrupt zugelassen sein. Der Timer läuft weiter. Bei der Abtastung gilt TCNT1 ≤ 65.375 im kurzen und ≤ 65.407 im langen Pfad. Die Addition für den frühesten Vergleich und die Restzeit müssen darstellbar sein. Ein altes Flag ist bei der Prüfung nach dem Schreiben sichtbar, die Restzeit bleibt bis zum Folgeaufruf erhalten. Vom Zählerlesen bis RETI vergehen höchstens 115 Takte bei mindestens 128 Takten Vorlauf. Für einen sofortigen Folgeaufruf ohne weiteren Dienst im Vordergrund ist damit ein altes Flag nötig. Dann folgt zunächst eine CMP-Fortsetzung. Nach der Freigabe eines Eintrags kommt auch die Leerlaufkorrektur infrage. Läuft ein Dienst im Vordergrund, kann inzwischen ein regulärer Vergleich fällig werden. Der Prüfer berücksichtigt auch dessen Eintritt.

**Schrittwiederholung und E-Rest bei freiem oder gesetztem Vergleichsflag.** Für beide Kombinationen darf der zusätzliche Dienst im ersten Timer1, im Vordergrund oder im Folgeaufruf liegen. Ein schon laufender Dienst zählt vollständig mit. Alle Werte sind CPU-Takte. Die Grenzen gelten im regulären Druckbetrieb mit stabilem Queue-Eintrag im ersten Timer1, ohne Pause, Bremsvorgang, Wechsel des Besitzers oder Verwerfen der Restzeit.

| Board | Schritt abgelehnt und ein E-Dienst | E-Rest und ein PWM-Dienst mit möglicher Tastenabfrage | Reserve im zweiten Fall |
|---|---:|---:|---:|
| RF1000 | 1.214 | 1.252 | 28 |
| RF2000 | 1.232 | 1.266 | 14 |
| RF2000v2 | 1.232 | 1.266 | 14 |
| RF2000-X44 | 1.211 | 1.274 | 6 |

- **Schritt abgelehnt.** Fehlt Platz für die E-Pulse, liefert der Aufruf 512 und nimmt den kurzen Vergleichspfad. Nur ein zurückgestellter Z-Schritt kann hier die längere Fristberechnung erreichen. Deren Prüfung liest denselben aktiven Eintrag. Das Z-Bit sperrt die vorgezogene Korrektur bereits vor der Abfrage von `motorWake`. Der [Prüfer für die Wartepfade](https://github.com/Nibbels/Repetier-Firmware/blob/43c6022705dab19d05115a5e326857d01ff269e7/tools/task0032-timer-waits.py) kontrolliert den Zeiger, Bit 6 und den Sprung im AVR-Code.
- **Aktiver E-Rest.** Der letzte logische Schritt ist verbraucht, die zugehörigen E-Pulse stehen noch aus. Dieser Aufruf gibt 1.000 zurück. Mit positiver Restzeit am Eintritt wäre stattdessen eine CMP-Fortsetzung fällig. Die erste bedingte Bremsprüfung entfällt daher. Die [Pfadrechnung](https://github.com/Nibbels/Repetier-Firmware/blob/43c6022705dab19d05115a5e326857d01ff269e7/tools/task0032-wait-edges.py) bewertet Sprünge und übersprungene Instruktionen nach dem jeweiligen Nachfolger bis zum echten RETI. Der vollständige Timer1-Pfad kostet höchstens 473 eigene Takte ohne Eintritt.
- **PWM mit Tasten.** Während des gesamten PWM-Dienstes muss die Direktbewegung inaktiv sein (`DIRECT_IDLE`) und die Heizfreigabe darf keinen Fehler auslösen. Tastenwechsel und die Abfrage, ob eine Direktbewegung gestoppt werden kann, bleiben enthalten. Die PWM kostet mit Eintritt höchstens 509 Takte auf RF1000, 523 auf RF2000 und v2 sowie 531 auf X44.
- **Engster Fall.** Liegt PWM im ersten Timer1, sind für die Folge bis zum ersten Freigabepunkt des nächsten Timer1 höchstens 10 + 473 + 5 + 10 + 202 = 700 Takte anzusetzen. Hinzu kommen auf X44 531 für PWM, zwei Zuschläge zu je fünf Takten und 33 bis zur UDR-Lesung. Läuft PWM erst im Vordergrund oder im folgenden Timer1, genügt für den ersten Aufruf das Endstück ohne weiteren verschachtelten Dienst. Der [UART-Prüfer](https://github.com/Nibbels/Repetier-Firmware/blob/43c6022705dab19d05115a5e326857d01ff269e7/tools/task0032-wait-rx.py) nimmt das Maximum aller drei Lagen.

Die gröberen Rechnungen mit 1.478 bzw. 1.462 Takten bleiben als Gegenproben erhalten. Aus ihnen lässt sich kein Byteverlust ableiten. Die engeren Grenzen entstehen allein aus der Analyse des unveränderten Codes.

**Bei Ankunft zwischen der Timer1-Auswahl und der ersten Freigabe** reichen für Leerlauf oder CMP mit E und PWM einschließlich Tasten höchstens 1.252 Takte. Für die regulären Pfade ohne E-Rest-Wartezweig mit einem PWM-Dienst einschließlich Tasten sind es höchstens 1.115. Die jeweilige Zahl der Öffnungen reicht bis zur RX-Auswahl innerhalb von Timer1.

**Anschlussprüfung.** Die folgenden [Empfangsketten](#empfangsketten-und-belegter-fifo) behandeln zusätzliche Kombinationen. Beliebige Überlagerungen und der dauerhafte Hostbetrieb bleiben offen.

[Beide Kombinationen auf vier Boards](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50562201276) · [Schrittwiederholung mit E](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50561561504) · [Erste UART-Prüfung](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50560004079) · [Gemeinsamer Wiederholungslauf](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50560114566) · [Warmup und alle vorherigen Prüfungen](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50560464509). Diagnosezweig `task/Task0032-joint-closeout`, unverändertes AVR-Archiv #2943. Dauerhafte E-Bedienung, Rückstandsalter, P0 und unabhängige Prüfung bleiben offen. Keine Hardwarefreigabe.

## Empfangsketten und belegter FIFO

Der [Ereignisprüfer](https://github.com/Nibbels/Repetier-Firmware/blob/645f2f64590b0d50f06bfb53c39e7df62edfbc28/tools/task0032-wait-events.py) und der [UART-Prüfer](https://github.com/Nibbels/Repetier-Firmware/blob/645f2f64590b0d50f06bfb53c39e7df62edfbc28/tools/task0032-wait-rx.py) liefen auf [allen vier Boards](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50563422737) mit dem unveränderten Archiv #2943. Es gelten die obigen Bedingungen für den ungestörten Druck. Die Direktbewegung bleibt inaktiv. Der Empfangspuffer im USART und der Softwarering sind getrennte Größen.

**Ein bereits ungelesenes Byte.** Das zweite Zeichen wird während eines PWM-Dienstes einschließlich seines Eintritts fertig. Heizrahmen, Kompensationswechsel und Tasten sind in den zulässigen Kombinationen enthalten. Die ADC-Veröffentlichung ist hier ausgeschlossen. PWM und RX kehren direkt in den Vordergrund zurück. Bis zur jeweils nächsten Freigabe vergehen höchstens fünf Takte. Kein anderer Dienst greift ein.

| Board | Erstes Lesen ab zweitem Zeichen | Zweites Lesen ab zweitem Zeichen |
|---|---:|---:|
| RF1000 | 615 | 706 |
| RF2000 und v2 | 629 | 720 |
| RF2000-X44 | 637 | 728 |

Auf X44 ergeben 599 Takte PWM, fünf Takte bis zur Auswahl und 33 Takte bis UDR zusammen 637. Bis zum dritten Zeichen bleiben **drei Takte** bei nominell 640 Takten je Zeichen. Das zweite Lesen liegt vor dem vierten Zeichen. Mit zusätzlicher ADC-Veröffentlichung reicht diese Abschätzung nicht.

**Zunächst leerer FIFO.** Eine Kette beginnt ohne älteren RX-Dienst. Ein Folgebyte gehört dazu, wenn es bis einschließlich RETI des vorigen RX-Dienstes vollständig ankommt. Die genannten Dienste dürfen im gesamten betrachteten Abschnitt bis zur Rückkehr oder Frist jeweils höchstens einmal eingreifen, einschließlich eines Überhangs. Angegeben sind die Maxima je Spalte über alle Boards in CPU-Takten.

| Eintritt und Konkurrenz | Höchstens so viele TOV3-Behandlungen in PWM | Erste UDR-Lesung | Letztes RX-RETI | Max. Zeichen je Kette |
|---|---:|---:|---:|---:|
| Vordergrund mit den nichtterminalen Sperren aus A73, nur RX | – | 1.228 | 1.457 | 3 |
| Vordergrund und PWM | 2 | 1.242 | 1.477 | 3 |
| Vordergrund, PWM, Timer0-Überlauf und TX | 1 | 1.248 | 1.483 | 3 |
| Timer1 vor Leerlauf oder CMP, PWM | 0 | 1.172 | 2.171 | 4 |
| Wie zuvor, ohne Heizrahmen und Tasten | 1 | 1.159 | 2.166 | 4 |
| CMP und PWM ohne Tasten | 1 | 1.247 | 1.484 | 3 |
| CMP und PWM ohne Kompensationswechsel | 1 | 1.224 | 1.461 | 3 |
| CMP, ein E-Dienst und PWM ohne ADC-Veröffentlichung | 2 | 1.154 | 1.391 | 3 |

Die Vordergrundfälle mit PWM erlauben je Freigabe höchstens fünf Takte im Vordergrund. Bei Timer1 muss das erste Byte spätestens zur ersten nutzbaren Freigabe anstehen. Der jeweilige Pfad kann bei der verfügbaren Zahl offener Instruktionen vor der letzten Lesung nicht enden. Jede abgeschlossene RX-ISR kostet einschließlich Eintritt höchstens 86 Takte. Für Zeichen i ab eins prüft der Lauf die Lesung vor (i+1) × 640 ab Kettenbeginn. Nach spätestens vier Zeichen liegt das letzte RETI vor i × 640. Ein späterer Empfang muss die Eintrittsbedingungen erneut erfüllen.

Das alte TOV3-Flag kann schon bei Eintritt stehen. Jede Behandlung löscht es. Der nicht verschachtelte PWM-Dienst dauert bereits ohne diese Einschränkung weniger als eine Timer3-Periode. Höchstens ein neuer Überlauf ist möglich. Der Prüfer behält den längsten zulässigen Pfad je Ereigniskombination und Anzahl der Behandlungen. Grenzen von null oder eins sind zusätzliche Annahmen. Bei zwei sind einschließlich ADC-Veröffentlichung bis zu 1.199 Takte PWM nötig. Heizrahmen und Tastenabfrage schließen sich im geprüften Raster aus.

**Weitere erste Lesungen.** Bei beliebiger Ankunft im Freigabepfad eines blockierten oder unterfüllten Eintrags, bei kurzem Wiederholungsweg und bei aktivem E-Rest gelten mit einem PWM-Dienst samt Heizrahmen höchstens 1.268, 1.248 und 1.221 Takte. Mit einem Kompensationswechsel anstelle des Heizrahmens sind es 1.203, 1.183 und 1.156. Die übrigen PWM-Zusatzereignisse sind in diesen sechs Fällen ausgeschlossen.
