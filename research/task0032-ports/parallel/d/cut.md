# Auswertung einer Beobachtung für A

Der [Prüfer](cut.py) wertet **eine bereits belegte gemeinsame
Zeitlage** auf dem [inneren X-Weg](arm_current.md) aus.
Der Bezugspunkt ist die TX-Auswahl vor 0xe802 im Timer1, der zur
Heiz-CLI 0xe438 zurückkehrt. Alle Zeitangaben in CPU-Takten.
Eine unbekannte Lage bleibt offen. Der Prüfer erzeugt keine
Vorgeschichte und erkennt die Pfadbedingungen nicht von selbst.

## Vorbedingungen

RF2000-X44 auf 1f6acee1, I = 36. Regulärer innerer produktiver
X-Schritt mit laufendem Eintrag, Folgeauftrag D ≥ 3.000, offener
beweglicher Z-Korrektur, freien finalen Flagtests, gültiger Uhr
und den [CTC-Bedingungen](../../joint/wait_activereturn.md).
Letzte tatsächliche neue E-Freigabe in diesem Aufruf, keine
nachträgliche Umprogrammierung. Keine älteren RX-, B- oder
Überlaufflags. Das erste Byte endet während TX, danach mindestens
640 je Byte. Warmes [PWM-Profil](irq_current.md), kein weiterer
Interrupt außer den einbezogenen Diensten. Die normale Aufnahme
muss bis zum betrachteten Abschluss möglich bleiben.

| Eingabe | Bedeutung |
|---|---|
| wrap | Takte zum nächsten sichtbaren Timer0-Überlauf, 1 bis 16.384 |
| n | Nummer des nächsten COMPB ab eins, alle Vorgänger bedient |
| tc | TCNT1 bei der TX-Auswahl, ohne Überlauf oder Phasenverlust |
| z | Gespeicherte vorzeichenbehaftete Z-Zeitbasis am Schnitt |
| rest | Rest unmittelbar vor dem Abzug der letzten neuen Aktivierung, 0 / 36 / 40 |
| x | Erstes Byteende ab TX-Auswahl, mindestens eins |
| kind | Letzte Aktivierung durch Grundbuchung, ECMP oder Vorhalt als base, extra oder lead. any nimmt die frühesten Grenzen |
| tx | Obergrenze 84, nur mit [Markerbeleg](../../joint/txready.md) 74 |
| grant | G gemäß [Kanal- und Probenbedingungen](irq_current.md). Vorgabe 392 setzt die freie Probe und ihre Zusatzbedingungen voraus |
| no-publication | Nur setzen, wenn für diesen B keine ADC-Veröffentlichung möglich ist und die Initialzähler gelten |
| miss | 0 bis 2 nachgewiesene Ungleichheiten der gespeicherten Duty-Werte zur alten Heizphase, nur außerhalb des Rahmens |

Zusätzlich die [Zuordnung der COMPB-Ereignisse](pwm_short.md)
prüfen. Ein ausbleibender physischer Abfall alleine beweist
keine Ungleichheit. Unbekannte Veröffentlichung benutzt das
breite warme Profil. Die Nummer n muss zum Timer0-Raster passen.

## Grenze

Die erste mögliche neue Timer1-Auswahl liegt ab
min(3.000, 6.002 − z) − tc − 4. Für den nächsten A benutzt der
Prüfer die früheste Freigabe und je nach Rest die früheste
Zählerprobe des gewählten Zweigs. Die kleinere der beiden Grenzen
ist exklusiv. Sie muss zunächst den alten Rückweg abdecken und
anschließend jede benötigte Auswahl. Die Prüfung auf mehr als
tx + 487 schließt bereits die nötige Vorbedingung von mehr als
84 + 185 bis zum nächsten Timer1 ein. Bis zur Rückkehr des ersten
RX ohne Rest zählt der [Phasenprüfer](phase.md) alle möglichen
B- und Überlaufdienste einschließlich der folgenden Anweisung.
Seine Rechnung bricht nach höchstens drei RX-Diensten ab. Stehen
mehr Dienste an, wird kein Erfolg bescheinigt.

Das folgende **synthetische Grenzbeispiel** ist keine beobachtete
Fahrt. Ausführung ab `research/task0032-ports`.

```sh
python3 -B -m parallel.d.cut --wrap 4233 --n 33631 --tc 1529 --z 3002 --rest 0 --x 52 --no-publication --miss 2
python3 -B -m unittest parallel.d.cut_test
```

Der B ist bei +201 fällig und kostet bis 333. Die neue Timer1-
Auswahl ist ab 1.467 möglich, A ab 1.469. Die letzte benötigte
RX-Auswahl liegt bis 1.466. Lesung bis 1.331, nächste Lücke bis
1.548. Strenge Rechnung erfolgreich ab x = 52, Startmodell ab 20.
Bei x = 51 ist die strenge Frist offen. Eine zusätzliche Einheit
TCNT1 oder Z-Basis entfernt die Deckung der dritten Auswahl bei
x = 52. Die [Tests](cut_test.py) prüfen auch den Rasterwiderspruch,
beide positiven Reste und die vollständige breite Phasenzeile.

`strict` betrifft die Lesung vor dem dritten Abschluss. `model`
betrachtet den erkannten vierten Start im USART-Modell.
`false` bedeutet jeweils fehlende Deckung. Die tatsächliche
Ankunftsfolge, der nächste Rückstand, die Belegung im Softwarering,
eine Reparatur und der Planungszeitpunkt bleiben außerhalb.
