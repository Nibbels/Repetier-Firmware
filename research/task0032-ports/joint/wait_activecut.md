# X44 · Die drei Abschaltwege beim langen inneren X-Schritt

**Vor der direkten Sperre bei `0x27810` besteht der Empfang auch
bei vollständiger HeatWait-Abschaltung.** Von den drei
[offenen Fällen im breiten Modell](wait_activeall.md) bei `0xe802`
bleiben damit unter den dortigen Fristen zwei direkte Einstiege mit
zusätzlichen Bedingungen. Alle drei bestehen, wenn der alte Timer1
die Z-Probe bei `0x31008` auslässt.

## Geltungsbereich

Arduino #2995, [innerer X-Schritt](wait_activepath.md), Auftrag D ab
3.000, aktive Linie, warme Dienste, intakte Register, Speicher und
Stack. Das erste Byte endet während TX ohne vorigen Rückstand.
Abstand der Byteenden mindestens 640 Takte. Für die 10.196 gemeinsamen
Phasen sind COMPB und Überlauf erst ab 1.532 möglich. Zeiten ab
TX-Auswahl bis zur ersten Empfangslücke. I = 36, höchstens ein COMPA
mit 231 Takten, keine Neufreigabe, kein Timer3-Fehlerdienst und kein
weiterer Zustandswechsel außer dem jeweils untersuchten Widerruf.
TX bis 74 statt 84 muss getrennt belegt werden, bei HeatWait etwa mit
[belegter Queue und den Dispatcher- und Markerbedingungen](heatwait_marker.md).

T ist die früheste zugelassene Auswahl des nächsten Timer1. Die
gemeinsame Frist für T und COMPA aus der bisherigen Rechnung genügt.
Nur für die hier untersuchten Fälle darf COMPA bei `0x27810` auch
schon ab 587 bzw. 577 eintreten. An den beiden direkten CLI ist
keine zusätzliche COMPA-Frist nötig. Die folgenden Grenzen sind
hinreichend, eine frühere Auswahl ist kein Beleg für einen Verlust.

| TX bis | T ab | TCNT1 bei TX bis | Z-Zeitbasis + TCNT1 bis |
|---:|---:|---:|---:|
| 84 | 1.465 | 1.531 | 4.533 |
| 74 | 1.455 | 1.541 | 4.543 |

Die letzten beiden Spalten ergeben zusammen eine Möglichkeit, T
unter den [CTC- und Flagbedingungen](wait_resume.md) zu belegen.
Die vorzeichenbehaftete Z-Zeitbasis liegt im dortigen zulässigen
Bereich. Der Zähler läuft durch, der abschließende TOP wird rechtzeitig
wirksam, beide Flagtests bleiben frei. Die Addition von 128 läuft
nicht über. COMPA benötigt seinen eigenen Nachweis.

## Ein Befehl vor CLI macht den Unterschied

Bei kurzem Ausgang ohne volle Abschaltung benötigen die drei
Stellen für zwei RX bis zur Rückkehr höchstens 858 Takte. Selbst
mit einem COMPA unter den ersten drei Auswahlen genügen
84 + 501 + 114 + 231 + 164 = 1.094 Takte. Damit endet die Rechnung
vor dem frühesten dritten Byteende bei 1.280.

Bei voller Abschaltung kann nach dem IN bei `0x27810` zunächst RX
gewinnen. Mit 84 + 501 + 1 = 586 und 82 Takten für RX bleibt
trotz der anschließenden Sperre von bis zu 795 Takten die zweite
Auswahl bei höchstens 1.463. Zu diesem Zeitpunkt sind beide
Heizkanäle und COMPA gesperrt. Der [tatsächliche Folge-Timer1](wait_terminal.md)
zu Terminalwert 3, 5 oder 6 löscht OCIE1A in bis zu 149 Takten.
COMPB und Überlauf kosten zusammen höchstens 740. Für die 336
Dienstfolgen und den getrennten Vergleich der Präfixe ergibt sich
unter den gemeinsamen Phasen dieselbe Grenze.

| TX bis | RX-Auswahlen bis | Dritte Lesung bis | Letzte Rückkehr bis | Offene Phasen bei T − 2 |
|---:|---|---:|---:|---:|
| 84 | 586, 1.463, 2.442, 2.526, 2.609 | 2.475 | 2.691 | 328 |
| 74 | 576, 1.453, 2.432, 2.516, 2.599 | 2.465 | 2.681 | 288 |

Bei T − 1 bestehen noch alle Phasen. Der Vergleich benutzt
konservative Obergrenzen. Er erzeugt keine Fahrt ab Programmstart.

## Direkter Einstieg in CLI

An `0x1168a` und `0x27812` muss der erste RX bis nach der Sperre
warten. Die [Aufrufer und Sperrzeiten](wait_direct.md) bleiben
getrennt. F1 reicht bis einschließlich des ersten Befehls nach der
Wiederherstellung von SREG. Es genügt

`TX + alter Timer1-Rest + F1 ≤ 1.246`.

Dann erfolgt die erste Lesung nach weiteren 33 Takten vor 1.280.
Bis zur dritten Auswahl kommen höchstens 2 × 82 + 4 Takte hinzu.
Sie liegt damit vor T, die dritte Rückkehr vor 1.920. Hier wird
insbesondere für [Einstellungsfehler mit Terminalwert 7](wait_settings.md)
kein 149-Takte-Dienst unterstellt.

| Voraussetzung | Rest bis | Einstellungen | Transport | Diagnose | HeatWait |
|---|---:|---:|---:|---:|---:|
| Volle Sperrzeit | 501 | 712 | 718 | 719 | 795 |
| Keine Probe bei `0x31008` | 359 | 712 | 718 | 719 | 795 |
| Z-Zählerbedingungen der Tabelle, D unter 65.280, Bettanforderung null | 483 | 671 | 677 | 678 | 754 |
| Bettanforderung null, gültige Fristen und ruhende Messung | 501 | 653 | 659 | 660 | 736 |
| Z-Zählerbedingungen, D unter 65.280, beide Anforderungen null, E-Richtung null und ruhende Messung | 483 | 606 | 612 | 613 | 689 |

Die vier letzten Spalten zeigen F1 in Takten. Die
[Heiz-, Richtungs- und Messbedingungen](wait_stop.md) gelten an den
tatsächlich erreichten Tests. Ohne Z-Probe liegt selbst die späteste
erste Lesung bei 1.271. Eine Nullrückgabe nach der Probe genügt
dafür nicht. In Zeile drei und vier bestehen die ersten drei Gründe
mit TX bis 84. Bei HeatWait reicht in der letzten Zeile TX bis 74
mit **einem Takt Reserve**. Die uneingeschränkte erste Zeile bleibt
für beide direkten Einstiege offen.

Der [Prüfer](wait_activecut.py) misst die Rückwege im verknüpften
Graphen. Bei bereits ausgeglichener Korrektur ergeben sich 224 Takte.
Die Z-Zählerbedingungen begrenzen die Summe aus Zeitbasis und Probe
auf 4.533 + 84 + 501 + 4 = 5.122 bzw. 4.543 + 74 + 501 + 4.
Das liegt unter 6.002 und der Leerlaufgrenze 102.034. Damit entfallen
die positive Sättigung, der bereits fällige Termin und der späte
Leerlaufneustart. Der Richtungswechsel bleibt zulässig. Zusammen
mit freien Flagtests bleiben 487 Takte, bei ungeteiltem D 483.

## Nachprüfung

Ab `research/task0032-ports` mit aktiven Assertions und NetworkX 3.4.2,
dem Quellstand `1b16d032` und dem unveränderten Arduino-Archiv #2995.

```sh
python3 -B -m unittest joint.wait_activecut_test
python3 -B joint/wait_activecut.py "$SOURCE" "$W/2995.zip" > "$W/activecut.log"
tail -1 "$W/activecut.log" | sha256sum
```

SHA-256 der letzten Zeile einschließlich `WAIT_ACTIVECUT` und LF
`d792ad802bed9b969fff1e9d1dba4b3ef53325f6a28c1b4f61308d82ae0ddede`.
Keine bedingungslose Kürzung der Paarlisten, keine Hardwarefreigabe.
