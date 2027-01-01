# RF2000-X44 · Rückzug und Wiedervorschub bei laufender Bewegung

Die [Planerprobe](reloc_debt.py) nutzt die Eingaben und Aufrufweise
von [reloc_ewait](reloc_ewait.md) mit B auf d9390045.
Sie wiederholt die Planerübergaben für 39 Geraden und beide
Siebenerblöcke jeweils mit und ohne Vorhalt im Schichtpiloten
9c95d83b. Die Saldenrechnung mit Vorhalt setzt die
[Arbeitsgrenzen](reloc_credit.md) und, wo Zeitanker verwendet werden,
die [COMPA-Frist](reloc_timer.md) voraus. q ist die offene Menge
abzüglich des Vorhalts. Positive XY-Ablage erhält höchstens
419.431 / 2²³ zusätzlich. Die Aussagen beginnen ausgeglichen.

| Profil | q während der Bewegung | Größter Vorhalt | q am Ende | Takte ab Beginn der Entleerung bis zum letzten Puls, höchstens |
|---|---:|---:|---:|---:|
| Sieben G1 mit Rückzug | −44 bis +47 | 20 | −10 bis +2 | 80.828 |
| Sieben G1 mit dichtem Schluss | −78 bis +74 | 78 | −29 bis +71 | 503.070 |

Die [Rampenrechnung von B](https://github.com/Nibbels/Repetier-Firmware/blob/d9390045f541f077a711130020d97b95c3238bcf/research/task0032-ports/parallel/b/revised_ramp.md) verlangt insbesondere
höchstens 987 Schritte/s am Übergang von X zu Y, alle übrigen
Übergaben aus Ruhe, die geprüften Beschleunigungen, intakte Zeitanker
und ein festes I von 36 bis 40. Für den geschlossenen Umlauf
prüft sie beide Richtungen auch über die Blockgrenze hinweg.
Die direkte Gegenrechnung über drei Blöcke bestätigt bei I = 40
jede Teilgrenze des letzten Blocks.

Vor dem Rückzug bleiben höchstens drei positive Schritte. Nach
der letzten der 70 Rückbuchungen liegen höchstens 44 Rückschritte
in der Ausgabe. Mindestens 23 Rückpulse sind bereits erfolgt.
Bei rückwärtiger Richtung bleiben dafür samt leerer Folgebedienung
höchstens 317.231 Takte. Das Bewegungsprofil lässt mindestens
430.162 bis zum nächsten E-Eintrag. Der Abstand von 112.931 Takten
entspricht rund 7,06 ms. Das gilt auch bei Wiederholung des dichten
Blocks. Am allgemeinen Ende beginnt die Frist erst mit `drain()`.
Zum Ende des Befehls M400 gehören weitere Prüfungen und Rückwege.

Die [Geraden](https://github.com/Nibbels/Repetier-Firmware/blob/d9390045f541f077a711130020d97b95c3238bcf/research/task0032-ports/parallel/b/lines.md) tragen mit gekürzter Arbeit höchstens
acht zusätzliche Schritte im Saldo und höchstens 235 Vorhalt.
Zwischen zwei positiven Buchungen können beim Wechsel der
Linienfamilie 1.572 Slots liegen. Für [wechselnden Fluss in V1](https://github.com/Nibbels/Repetier-Firmware/blob/d9390045f541f077a711130020d97b95c3238bcf/research/task0032-ports/parallel/b/held.md)
bleibt die positive Grenze sechs. Die [diskrete Prüfung](https://github.com/Nibbels/Repetier-Firmware/blob/d9390045f541f077a711130020d97b95c3238bcf/research/task0032-ports/parallel/b/mixed_prefix.md)
vergleicht 4.096 vierteilige Bewegungen mit direktem Zählen.
Ein einzelner gehaltener Schritt hat bei beliebigen Pausen keine
feste Frist ab Buchung. Bei den geprüften Mischfolgen ergibt sich
eine Frist aus der nächsten ausführbaren Anforderung oder aus der
Entleerung. Einschränkungen bei Stopp, Fehler, Rücknahme, fehlender
Energie und abweichenden Übergaben bleiben bestehen.
