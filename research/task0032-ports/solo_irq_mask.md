# Solo X44 · Timer1 kann sich nicht selbst unterbrechen

**Bei jedem möglichen offenen Interruptfenster des Timer1 ist OCIE1A gelöscht.** Der [Prüfer](solo_irq_mask.py) ermittelt dies auf beiden Bauwegen aus dem jeweiligen HEX. Er übernimmt dafür keinen Zustand aus dem Arduino-Bericht.

Für die Wiederholung sind Python 3.10 oder neuer, die benachbarten Dateien `solo_irq_preserve.py` und `solo_irq_objects.py` sowie die [beiden vollständigen ZIPs](solo_irq_preserve.md) von `22defc3618ba3445c4eafe324529fe8e9aa73f17` erforderlich.

```sh
python3 -IB solo_irq_mask.py 2997.zip 1433.zip
```

Der Durchlauf startet am Vektor 17 mit gesperrten Interrupts und gesetztem OCIE1A. Er prüft sämtliche 22.101 Knoten mit ihrem Rückkehrkontext. Die zusätzliche Unterscheidung nach möglicher Öffnung, OCIE1A und dem zuletzt erzwungenen Bit in r24 ergibt 24.665 Zustände pro Bauweg.

- SEI gilt sofort als Öffnung, CLI als Sperre. Jedes Schreiben nach SREG darf die Interrupts öffnen, ausgenommen die geprüfte letzte Wiederherstellung bei 0xe69c. Das dort geladene dritte Sicherungsbyte stammt aus dem Eintritt mit I gleich null. Bis zum POP bei 0xe69a erreichen die Entnahmen dieses Byte auf keinem Weg.
- Nur zwei STS schreiben TIMSK1. Bei 0xe786 ist Bit 1 durch ANDI gelöscht. Auf den beiden Wegen nach 0xe618 erzwingt ANDI bei 0xe616 null oder ORI bei 0xe942 eins. Der zweite Weg führt über einen direkten Sprung. Beim Wiedereinschalten bleibt die globale Sperre bis RETI erhalten.
- Die Nebenvektoren öffnen keine Interrupts und schreiben TIMSK1 an keiner direkten Stelle. Der Prüfer wiederholt auch die [Prüfung der indirekten Zugriffe](solo_irq_objects.md). Unter deren Eingangsbedingungen trifft kein solcher Zugriff TIMSK1, SREG oder die gesicherten Bytes.

Fünf Gegenproben verändern die drei Maskenbefehle oder setzen frühzeitig SEI oder OUT nach SREG ein. Die Registerprüfung allein akzeptiert die Änderungen. Die zusätzliche Prüfung verwirft alle fünf.

Damit ergeben sich in Arduino #2997 und Native #1433 höchstens 103 Byte für Timer1 und einmal 41 Byte für den größten Nebenvektor, zusammen **144 Byte**. Es gelten weiterhin die genannten Objektbedingungen, die erfasste Vektormenge und der [Registererhalt beim Rücksprung](solo_irq_preserve.md). Über die Zahl nacheinander eintreffender Interrupts und die gesamte Antwortzeit trifft diese Rechnung keine Aussage. `releaseProof=False`.
