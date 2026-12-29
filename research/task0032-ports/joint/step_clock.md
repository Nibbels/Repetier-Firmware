# X44 · Timer1-Zähler beim ersten TX vor dem Schritt

Bei `0x2d216 × 0xe438` liegt TCNT1 bei der TX-Auswahl unter den
folgenden Bedingungen **höchstens bei 1.612**. Der Wert dient der
Prüfung der weiteren Z-Frist. Er ist keine RX-Lesezeit.

Es gelten die [beiden zulässigen Rückstände](ready_age.md) des ersten
schon wartenden TX in Arduino #2995, hier ohne COMPA (A) zwischen dem
ersten NOP und TX. Der reguläre Schritt setzt die gespeicherte Restzeit
null voraus. Bis zum ersten NOP des betrachteten Timer1 gelten höchstens
198 Takte ab Auswahl. Der normale Druckzustand mit Terminalbyte null
gilt auch für Timer1-Aufrufe während der letzten Vordergrundbefehle ab
`0xe430`. Wir verwenden die gleichen Bedienprioritäten und
[autonomen E-Abstände](../advance/spacing.md), das durchgehende warme
[PWM-Raster](pwmprice.md) einschließlich der unmittelbar vorangehenden
Dienste, erhaltene Flags und die [Bedingungen zur Restzeit](zpath_retry.md).

## Die Auswahl vor IN

Vor `0xe438` steht IN bei `0xe436`. Bereits vor IN war eine Auswahl
möglich. Einen alten Timer1-Treffer hätte diese Auswahl quittiert.
Kam der neue Treffer während eines vorangehenden Timer1, kann er beim
zweiten Flagtest dieses Aufrufs noch nicht sichtbar gewesen sein. Sonst
wäre der gespeicherte Rest beim Schritt positiv. Der [Prüfer](step_clock.py)
verfolgt alle regulären Rückwege bis RETI. Ab dem zweiten Test bleiben
höchstens 96 bzw. 87 gesperrte Takte.

## Warum der PWM-Preis nur einmal anfällt

Ein vor IN ausgewählter COMPB (B) kann nicht nochmals vor TX gewinnen.
Dazu betrachtet der Prüfer die letzten beiden Pflichtöffnungen vor IN.
Ohne intervenierenden Timer1 gibt es sie in den drei Takten ab
`0xe430`. Andernfalls zählen die letzten beiden Pflichtöffnungen im
letzten solchen Timer1. Bis zu dessen RETI bleiben ab der vorletzten
Öffnung auf allen geprüften Wegen höchstens 1.292 eigene Takte.

Wäre B durchgehend an beiden Öffnungen bereit gewesen, hätte nur A ihn
zweimal verdrängen können. Bereits nach einem A reicht die Zeit dafür
nicht aus. Der ältere B muss also spätestens bei der zweiten Gelegenheit
bedient sein oder sein Flag erst nach Beginn dieses Abschnitts setzen.
Für das an IN bediente Flag zählen wir die gesamten 1.292 + 3 Takte,
einen beim Setzen schon laufenden Dienst bis 837 und einen verdrängenden
A bis 231. Damit ist das Flag bei der Auswahl höchstens 2.363 Takte alt.

Im alten Timer1 muss B spätestens beim dritten NOP gewinnen. Bis dahin
sind zwei weitere Dienste ohne A oder B mit jeweils höchstens 85 Takten
möglich. Die zusätzliche Öffnung bei `0xe7ba` würde A erfordern.
Mit vier Takten Unsicherheit sind es insgesamt höchstens
`2.363 + 837 + 1 + 198 + 2 + 170 + 4 = 3.575` Takte. Der nächste B
liegt 4.096 Takte nach dem ersten Flag.

| Dienst vor IN | Sein Beitrag bis RETI | Erster NOP bis TX | TCNT1 einschließlich IN, Eintritt und 4 Takten Reserve |
|---|---:|---:|---:|
| Timer1 ab letztem Test | 96 | 1.178 | 1.477 |
| B | 837 | 426 | 1.466 |
| Andere oder frei | 231 | 1.178 | 1.612 |

Zwischen NOP und TX kosten B und zwei RX zusätzlich zur Eigenzeit von
177 höchstens 837 + 164. Zusammen mit einem Überlauf sinkt der B-Preis
auf 728. Ohne B reichen 85 + 164. Drei RX und das Zielbyte passen
selbst bei 968 Takten RX-Rückstand nicht in diesen Abschnitt.
Eine spätere Zählerrücksetzung kann die obere Schranke nur verkleinern.

Die [Gegenprobe](step_clock_test.py) zählt die Dienstfolgen getrennt
nach PWM-Zeile und verwirft einen zusätzlichen Rückweg ohne zwei
Pflichtöffnungen. Im Verzeichnis `research/task0032-ports` ausführen.

```sh
python3 -B joint/step_clock.py "$W/source" "$W/2995.zip"
python3 -B -m unittest joint.step_clock_test
```

Der Einzelaufruf prüft die Vorgängerkette. Die 198 Takte beim aktuellen
Eintritt und die bisherigen Phasenvoraussetzungen sind Eingangsgrößen.
`releaseProof=False`.
