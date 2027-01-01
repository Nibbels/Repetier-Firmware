# Erste neue E-Freigabe im laufenden X-Schritt

**Eine frische E-Freigabe mit Rest null im selben inneren Schritt
schließt den ersten COMPA zwischen TX an `0xe802` und der Heizfreigabe
bei `0xe438` aus.** Der Dienst muss schon vor TX beendet sein. Mit
TCNT1 bis 1.803 und Z-Zeitbasis plus TCNT1 bis 4.805 reicht auch
für seinen Nachfolger der Abstand. Die erste UDR0-Lesung liegt dann
bis 1.141, die zweite RX-Rückkehr bis 1.274 CPU-Takte nach TX-Auswahl.
Die Z-Korrektur darf offen sein. Eine frühe COMPA-Vorgabe von außen
ist hier entbehrlich.

## Geltungsbereich

Arduino #3000 und Native #1436 auf `c48c392c`. Der
[Übernahmeaufruf](first_e.md) mit Eintritt null liegt davor.
Untersucht wird der [produktive innere X-Schritt](../../joint/wait_activepath.md)
mit wirklicher X-Flanke, noch laufender Bewegung, ohne Abbruch,
Pause, Direktfahrt oder Bremsanforderung. `D` beträgt mindestens
3.000, der nächste Auftrag ist gültig. Letzte **neue** Aktivierung
von OCIE0A im betrachteten Timer1 durch Grundbuchung, ECMP oder
Advance, Schrittintervall 36, Restwartezeit null vor dem Abzug an der TCNT0-Probe.
Kein Eingriff in die Uhren, keine fremden E-Schreiber, keine
Heizstörung oder andere Schutzabschaltung. Timer1 sperrt sich
selbst, die übrigen Vektoren laufen bis RETI. Register, Speicher,
Stapel und die normale Flagreihenfolge bleiben intakt.

Ab TX gelten die [10.196 gemeinsamen Phasen](../../joint/progress.md),
B und Überlauf frühestens bei 1.532, keine älteren RX-Bytes,
erstes Ende während TX ab eins, weitere Enden frühestens alle 640,
durchgehender Empfang. Gültige Heizfreigabe mit dem
[breiten Zeitprofil](../../solo_auto_ticket.md), ohne Fehlerpfad oder
zweite Timer3-Synchronisierung. Die Voraussetzungen zu Heizvergleichen
und ADC-Reservierungen bleiben bestehen. Die Ergebnisse reichen bis
zur ersten RX-Lücke. Belegung des Softwarepuffers und Verarbeitung
bleiben separat.

## Auswahllagen ab der neuen Buchung

Der [Prüfer](first_e_arm.py) bildet aus jedem Originalarchiv den
IRQ-Graphen des zugehörigen Programms. Er nutzt die fünf
Aufrufkontexte der TCNT0-Probe bei `0x2ee12` und schneidet die Wege
bei der Auswahl von TX. Die Minimalzeiten benutzen bei einer
zusammenfallenden Sprungkante jeweils den kürzeren Ausgang.
`0x2d98a` und `0x2d99e` bestätigen den inneren Schritt, `0x2d9b6`
verwirft eine Bremsanforderung und `0x2d9d0` einen ungültigen
Auftrag. Beim erneuten Lesen an `0x2ccb2` ist weiterhin eine
positive Schrittzahl vorhanden. Auch die Wiederverwendung einer
Periode bleibt im Graphen.

| Aktivierung | Ab Vektorziel bis Ende STS mindestens | Ab Beginn IN bis TX mindestens |
|---|---:|---:|
| Grundbuchung | 458 | 352 |
| ECMP | 527 | 363 |
| Vorhalt, drei Kontexte | 529 | 235 |

Die linken Werte enthalten keine Eintrittskosten oder fremden
Dienste. Sie begrenzen die erste A-Auswahl von unten. Die rechten
Werte sind ebenfalls reine Eigenzeiten. Sie bleiben Untergrenzen
bei eingeschobenen Diensten. Bei [Rest null](../../joint/wait_rxfirste.md)
bleibt ein altes Ziel mit Abstand null oder eins erhalten, sonst wird
Abstand zwei programmiert. Ein Takt bis zum Ende von IN und höchstens
drei Timer0-Ticks ergeben 193 Takte bis zum sichtbaren Flag.
Dasselbe Flag kann nicht bis TX warten. Ein freigegebener COMPA hat
Vorrang vor TX. Auch bei den beiden früheren Öffnungen `0xe8f4`
und `0xe8f6` reichen 235 − 3 > 193. Der Rückweg ab TX wird
hier nur für `0xe802` berechnet.

## Zeitachse mit verschachtelten Diensten

C ist TCNT1 bei TX. Es gelten die [CTC- und Korrekturbedingungen](../../joint/wait_activereturn.md)
seit dem Vergleich des laufenden Timer1 einschließlich freier Endtests,
durchgehendem Zähler, erhaltener Phase, intakter Z-Zeitbasis B und
rechtzeitigem TOP. Vom Vergleich bis TX sind höchstens C + 4
verstrichen. Jede Unterbrechung und jede Wiederaufnahme zählt in
diesem Wert mit. Die Auswahl des ersten A liegt daher höchstens
C + 4 − 458 Takte zurück. Nach einem Puls vergehen [mindestens
2.544 Takte](../../advance/spacing.md) von Auswahl zu Auswahl,
nach Richtungswahl 2.744. Ein abschaltender A hat keine Fortsetzung.
Mit C ≤ 1.803 folgt für den nächsten A mindestens
2.544 − (1.803 + 4 − 458) = **1.195**. Das gilt auch bei weiterem
Saldo und mehreren Buchungen, sofern die letzte neue Aktivierung
den beschriebenen Weg nimmt und keine Neuprogrammierung dazwischenliegt.

Für einen benötigten Timer1-Abstand T genügen C ≤ 3.000 − T − 4 und
B + C ≤ 6.002 − T − 4. Der alte Rest kostet dann höchstens 487 Takte.
TX bis 84, der Rest und die Heizsperre G ergeben die erste Auswahl,
bis zur zweiten kommen 82 für RX und zwei für POP hinzu.
G = 537 ergibt T = 1.193 und damit 1.803 und 4.805.
Die beiden kürzeren [Heizprofile](../../joint/grant_clock.md)
haben zusätzliche Voraussetzungen. G = 392 verlangt insbesondere
freie Timer3-Proben.

| G | C bis | B + C bis | A ab | T ab | RX1 gelesen bis | RX2-RETI bis |
|---|---:|---:|---:|---:|---:|---:|
| 537 | 1.803 | 4.805 | 1.195 | 1.193 | 1.141 | 1.274 |
| 516 | 1.817 | 4.819 | 1.181 | 1.179 | 1.120 | 1.253 |
| 392 | 1.817 | 4.819 | 1.181 | 1.179 | 996 | 1.129 |

Ist ein einzelner Gegenschritt gehalten und COMPA durchgehend aus,
gelten dieselben RX-Zeiten ohne A-Nachweis. Wurde ein früheres A
übernommen, reicht bei G = 392 alternativ die volle Rechnung mit
einem autonomen A zu 231, C ≤ 1.631 und B + C ≤ 4.633. Damit liegt
die erste Lesung bis 1.229, RX3-RETI bei fortdauerndem Rückstand
bis 1.446. Für G = 516 ergibt diese Rechnung bei einem A zu 231
nur 1.353 bis RX1, streng erst ab x = 74. Das ist kein Verlustbeweis.


## Vom Leerlauf bis zur produktiven Buchung

Es genügt, dass Saldo, Vorhalt und Restwartezeit null spätestens t
Takte nach dem Vergleich der erfolgreichen Aktivierung gelten und
bis zur ersten neuen Anforderung null bleiben. OCIE0A darf dann noch
gesetzt sein. Selbst bei beliebigem OCR0A wird das Flag in höchstens
256 × 64 = 16.384 Takten sichtbar, sofern der durchlaufende Timer0
und sein Ziel erhalten bleiben. Ein früheres A mit leerem Saldo
schaltet bereits ab. Andernfalls gewinnt das anstehende A spätestens
bei der ersten Öffnung im produktiven Timer1. Es hat Vorrang vor B,
Überlauf und UART. Keine neue Buchung kann vor dieser Öffnung
stattfinden. Insbesondere muss ein alter A niemals als frisch
programmiertes A umgedeutet werden.

Dazu muss der produktive Vergleich nach t + 16.384 liegen.
Mit vier Takten zeitlicher Unsicherheit und der [ersten Periode
aus Ruhe](../../joint/wait_writers.md) genügt
t ≤ ⌈32.000.000 / min(31.250, ⌊√(2a)⌋)⌉ − 16.389.
Zwischenvergleiche dürfen die Restzeit nicht verkürzen, siehe die
[CTC-Voraussetzungen](../../solo_booking_scope.md). Zeiteinheit ist
der CPU-Takt. Die Variable a ist die primäre Beschleunigung in
Schritten/s² und muss für die jeweilige Bewegung belegt sein.

| a bis | Periode mindestens | t spätestens |
|---|---:|---:|
| 228.570 | 47.338 | 30.949 |
| 914.280 | 23.669 | 7.280 |
| 1.580.641 | 18.008 | 1.619 |
| 1.907.104 | 16.394 | 5 |

Die Aussage gilt auch für eine spätere erste Buchung nach
unproduktiven E-Zeitpunkten. Bei gehaltenem Einzelauftrag mit
deaktiviertem A wird diese Leerlaufrechnung nicht benötigt.
Wird der Timer nie neu eingeschaltet, bleibt die aktive RX-Rechnung
ohne A zulässig. Beim ersten Einschalten gilt die Tabelle oben.

## Alternative mit altem Rest von 36 oder 40

Bei festem I = 36 decken die [zulässigen Restwerte](../../advance/interval.md)
auch einen Start nach einem früheren Reset ab. Für G = 537
bleiben die Grenzen der zweiten RX-Rückkehr und von B + C erhalten,
wenn C auf 1.622 bei Rest 36 bzw. 1.731 bei Rest 40 begrenzt ist.
Für diese Alternative muss A vor der neuen Aktivierung bereits
ausgeschaltet sein.

* Bei bisherigem Abstand null oder eins bleibt das alte Ziel gültig.
  Das Flag ist bis Takt 129 sichtbar. Der erste Dienst wartet den
  Rest ab. Der Abstand zur nächsten Auswahl beträgt mindestens
  2.470. Es genügen C ≤ 458 + 2.470 − 1.193 − 4 = 1.731.
* Sonst programmiert die Firmware Abstand 37 oder 41. Die
  TCNT0-Probe beginnt frühestens 449 eigene Takte nach Eintritt
  am Vektorziel. Die neue Gleichheit erzeugt ihr Flag frühestens
  2 + 64 × 37 = 2.370 Takte ab Beginn der Probe.
  Für den Abstand 37 folgt C ≤ 449 + 2.370 − 1.193 − 4 = 1.622.
  Der Abstand 41 erlaubt 256 weitere Takte. Das alte Flag kann
  dabei nicht in den neuen Termin gelangen, siehe die
  [Schreibgrenze](../../joint/wait_rxfirste.md).

Die kürzeren Heizprofile liefern weitere Alternativen im Prüfer.
Die konservative 1.622 genügt somit für **alle drei** zulässigen
Restwerte bei G bis 537 auf diesem Weg.

## Sofortiger weiterer Timer1 wegen Z

Bei freier Heizprobe G = 392 kann die Voraussetzung an B + C
ganz entfallen. Der alte Rückweg darf dann die vollen
[501 Takte](../../joint/wait_activegap.md) benötigen und ein
neuer regulärer Timer1 mit weiterhin aktivem Platz schon an der
ersten Öffnung folgen. Bis zu seinen drei ersten Öffnungen benötigt
er höchstens 204, 205 und 206 Takte. Dort sind noch keine neuen
E-Buchungen möglich. Der Prüfer erlaubt den Eintritt auch nach
RX1 oder RX2. Ohne A liegen die drei Auswahlen spätestens bei
1.181, 1.265 und 1.349. Damit liegt RX1 bis **1.214** gelesen,
RX3 bis **1.431** beendet. COMPB und Überlauf warten im gemeinsamen
Raster mindestens bis 1.532.

Es genügt, wenn A bis einschließlich 1.349 fernbleibt. Bei
frischem Start wie oben und gleicher durchlaufender Zeitbasis bis
TX reicht C ≤ 1.648 bei Rest null, C ≤ 1.465 bei Rest 36 bzw.
C ≤ 1.574 bei Rest 40. Ein nach TX vorgezogener Timer1 braucht
für diese Rechnung keine Mindestfrist. Die freien Heizproben,
die normalen Eintrittsbedingungen und das Ausbleiben bereits
vor TX verdeckter Vergleiche bleiben Voraussetzungen.

## Gegenproben und Nachprüfung

Mit Rest 36 und neu programmiertem Abstand 37 kann das Flag erst nach
den hier verwendeten unteren Eigenzeitgrenzen kommen. Die Rechnung
mit 193 gilt dann nicht. Ein bereits beim Eintritt laufendes A
und ein Übergang am letzten Schritt benötigen eine eigene Vorgeschichte.
C und B sind tatsächlich bei TX zu belegen. Andere Timer1-Wege, weitere
Phasen, die Folge nach der Lücke und die Erreichbarkeit von TX im
gesamten Druck bleiben offen.

Ab `research/task0032-ports` erhält `parallel.d.first_e_arm` den
Quellordner `c48c392c`, Arduino #3000 und Native #1436 in dieser
Reihenfolge. Aktive Assertions und NetworkX 3.4.2.
Die [Tests](first_e_arm_test.py) prüfen alle Zählerabstände und
Vorteilerphasen, die beiden angrenzenden Zeitgrenzen und die
Positionen eines verbleibenden A. Die übernommenen Einzelgrenzen
stammen aus `da1be9862c0d32691a700fae8f18ca82482cea24`.
Beide Graphen stimmen überein. SHA-256 der sortierten JSON-Zeile mit LF
`237d54821c591e6ef296e2f59402ffa08be5b3436ae1d705eae4f9182cffff60`.
