# X44 · Erste E-Buchung und Entleerung am stehenden Übergang

**Ein neu aktivierter Frontplatz übernimmt auch bei positivem
`vStart` keinen Vorhalt. Erst der nächste produktive Aufruf bucht E.**
Die [Quellrechnung](wait_writers.md) unterscheidet den ersten Aufruf
von einer Verkettung im noch laufenden Timer1. Der
[Prüfer](wait_activation.py) führt jetzt auch die beiden
aufeinanderfolgenden Aufrufe von `performQueueMove` auf allen
vier X44-Programmen aus. Es sind vorbereitete Aufrufe ohne
verstrichene Peripheriezeit zwischen den Aufrufen.

## Was die Freigabe überdauert

Die Queue enthält einen vorbereiteten Platz für X und E ohne aktiven
Vorgänger. Beide Motoren sind bereit. Die 288 Fälle je Programm
kombinieren 1 oder 30 X-Schritte, vier Beschleunigungen, `vStart`
von 0, 1.000 oder 14.939, Vorhaltfaktor 0 oder 152, den E-Saldo
−3, 0 oder +1 und eine Grundbuchung ohne oder mit ECMP-Übertrag.
Die Extremwerte sind absichtlich vorgegeben. Die Prüfung verlangt
keine Zulässigkeit jeder Kombination durch den Planer.

| Primäre Beschleunigung | Sollperiode für einen X-Schritt von Ruhe zu Ruhe | Erste Sollperiode bei 30 X-Schritten |
|---:|---:|---:|
| 228.570 | 66.946 | 47.338 |
| 914.280 | 33.473 | 23.669 |
| 1.580.641 | 25.458 | 18.008 |
| 1.580.642 | 25.458 | 17.998 |

Der erste Aufruf lässt Restweg, E-Saldo, Vorhalt null, Uhr und
ECMP-Rest unverändert. Der einzige beobachtete Schreibzugriff auf
das E-Objekt erlaubt den schon wachen Motor. Die neu berechnete
Endrate ist in `clock.peak` gespeichert, `queuedRate` bleibt null.
Der nächste produktive Aufruf bucht zuerst die Grundmenge und
gegebenenfalls einen ECMP-Schritt. Erst danach wird bei der langen
Linie der Vorhalt auf die erreichte Rate gesetzt.

Eine einzelne X-Flanke mit einer E-Buchung ist eine Gegenprobe zur
Fortsetzung der [früheren X-Rechnung](wait_forward.md) über eine
neue Linie hinweg. Der alte vorwärts gerichtete Einzelschritt bei
rückwärtigem DIR bleibt durch die Aktivierung gehalten. Nach dem
produktiven Schritt ist die Queue wieder leer. Jetzt sind zwei oder
mit ECMP drei Vorwärtsschritte offen. COMPA ändert die Richtung und
liefert diese Pulse auch ohne Entleerung. Die kurze Linie erfüllt
weder die frühere Mindestlänge noch die geforderte E-Dichte.
Eine leere Queue allein begrenzt daher den E-Saldo nicht.

## Wann ein Aufruf von drain die Pulsfolge ändern kann

Für Advance bei Vorhalt null, unverändertem Besitzer, intakter
E-Uhr und ohne weitere Buchungen sind zwei Fälle zu trennen.

* Bei zwei oder drei offenen Schritten und bereits scharfem COMPA
  bleibt der Timer unverändert. Die Entleerung schreibt nur das
  Kennzeichen `draining_`. Ein nötiger Richtungswechsel ist ohnehin
  zulässig. Nach dem ersten Puls passt DIR bereits zur verbleibenden
  Richtung, auch beim letzten Einzelpuls. Bei jedem weiteren Dienst
  gilt dieselbe Alternative. Das gilt auch beim Löschen des
  Kennzeichens durch `cancelDrain`.
* Bei einem einzigen Schritt und anderer oder unbekannter Richtung
  kann die Entleerung eine Richtungswahl freigeben. Solange keine
  Buchung folgt, entsteht daraus höchstens ein Puls.

Der Prüfer vergleicht pro Programm 196 Paare von COMPA-Aufrufen mit
und ohne vorherige Entleerung. Er vergleicht Befehlsfolge mit
Takten, gespeicherte Werte, Ausrichtung, Timer und Puls. Das
Entleerungskennzeichen bleibt jeweils auf seinem eigenen Wert.
Die Paare umfassen beide Richtungen, alle drei DIR-Zustände für
zwei und drei offene Schritte sowie den passenden DIR-Zustand für
einen Schritt. Geprüft sind die [Intervalle 36 bis 40](../advance/interval.md)
mit den zugehörigen Restwörtern. In 56 Gegenproben mit gesperrtem
COMPA und einem gehaltenen Schritt folgt auf die Entleerung genau
ein Richtungswechsel und ein Puls.

Damit kann eine solche Entleerung **nach** Vorhaltfreigabe die
untersuchte Folge aus zwei Pulsen nicht erst ermöglichen. Der
Zeitbedarf eines zusätzlichen Vordergrundaufrufs kann die
Auswahlzeitpunkte weiterhin ändern. Für den
[Zeitnachweis](wait_closure.md) müssen die dortigen Grenzen
weiter gelten. Alte Entleerungen vor der Freigabe, nicht
abgearbeiteter Vorhalt, neue produktive Linien oder ein
Besitzerwechsel benötigen eigene Nachweise.

## Wiederholung

Mit aktiven Assertions und den [gebundenen Eingaben](../solo_auto.md#wiederholen)
ab `research/task0032-ports` ausführen.

```sh
python3 -B joint/wait_activation.py "$W/source" "$W/2995.zip" "$W/1431.zip" "$W/3000.zip" "$W/1436.zip"
python3 -B -m unittest joint.wait_activation_test joint.wait_writers_test
```

Die vier Programme stimmen an den 2.177 abgerufenen Befehlsadressen
und in den Prüfergebnissen überein. Die [Tests](wait_activation_test.py)
vergleichen unter anderem die Richtungsfreigabe im ganzen zulässigen
Saldo-Bereich bei Vorhalt null. SHA-256 der sortierten JSON-Zeile mit LF
ist `82599dcb3a16d3e957ae4d2605109d92ccc6a10fe6ec30d91c7326c8165f5fd0`.

`conditional=True`, `prepared=True`, `runHistory=False`,
`physicalAcceptance=False`, `releaseProof=False`.
