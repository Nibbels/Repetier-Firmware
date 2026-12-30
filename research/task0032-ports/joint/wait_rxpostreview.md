# X44 · Gegenprüfung der 330 weiteren V2-Bytes ab N66

**Alle vier Pausenläufe erreichen unter den geprüften Bedingungen
Ende N80.** Die 15 neuen Pakete bringen den Stand auf 1.452
V2-Bytes ab N15 je Fahrt. Bei N67 und N75 ist die erste Lesung
mit höchstens 1.250 von 1.279 Takten am engsten. Die einzige
beobachtete Folge von zwei wartenden Bytes liegt in N70.
Die Referenzläufe haben hier dieselbe Vorgeschichte. Sie liefern
keine vier unabhängigen Phasenlagen.

| Eingabe | Pakete | V2-Bytes insgesamt | Letztes Byteende ab C |
|---|---|---:|---:|
| [Temperaturdienst](wait_rxpostspan.md) | N66–70 | 1232 | 5740950 |
| [Beschleunigung](wait_rxfastspan.md) | N71–72 | 1276 | 6027140 |
| [Rundung des Vorhalts](wait_rxlevelspan.md) | N73–76 | 1364 | 6638804 |
| [Nach B28543](wait_rxnextjoint.md) | N77–80 | 1452 | 7217547 |

## Eintrittszustände

Der [Prüfer](wait_rxpostreview.py) vergleicht vor jedem Paket die
8.704 Speicherbytes und 32 Register des Simulators mit dem
hinterlegten SHA-256. Zusätzlich liest er die für die isolierten
Maschinenproben eingesetzten Bewegungswerte direkt aus. Dazu
gehören aktive Queue, Schrittzahl, Fehlerphase, Skalierung der
Geschwindigkeit über Energie und Höchstrate, die vier E- und
Timer0-Felder sowie der nominale und tatsächliche X-Stand.

Bei X1829 beträgt die im Speicher bei `0x0796` aktive Höchstrate
10.142. Die Austrittsenergie bei `0x0792` ist dagegen 9.390².
Eine Verwechslung dieser Werte würde in der isolierten Probe
unmittelbar die falsche Rampe wählen. Der [Regressionstest](wait_rxpostreview_test.py)
verwirft diesen Zustand, einen abweichenden Registerwert und
unvollständige Lesefristen.

Für jedes der 330 Bytes werden Wert, Empfangszeit, Auswahl,
UDR0-Lesung und RETI verglichen. An jeder Paketgrenze müssen
das letzte Ende plus 1.919 Takte vor dem nächsten Schnitt liegen,
die FIFO leer sein und die beiden Bytezähler stimmen. Alle
einzelnen Eingangsbedingungen bleiben erforderlich. Die Rechnung
beweist keine beliebigen Abläufe während der Lücken zwischen
den Paketen. Sie gilt für Arduino #2995 mit C = 120.474.342 und
erteilt keine Hardwarefreigabe.

## Wiederholung

Auf das Verzeichnis der vier Pausenläufe folgen acht einzelne
Ergebniszeilen in der Reihenfolge von `PINS` sowie entweder die
sechs [Simulationseingaben](wait_rxphase.md) oder das lokale
Verzeichnis mit den vollständigen Zuständen. Jeder Dateiname
ist die dezimale Taktzahl ab C. Dateiinhalt ist der unveränderte
Speicher gefolgt von den Registern. SHA-256 der Ergebniszeile
`WAIT_RXPOSTREVIEW` mit LF
`be3727a8ad4004c43f09f34f84839fb09d345688c78b697f3544b0f2a951521c`.
