# X44 · Fortschritt des Senders bei frühem Timer1

**98 offene Vordergrundstellen erzwingen bei sichtbarem UDRE eine
Entnahme.** Das gilt auch bei ausstehender Z-Korrektur, mit erneuten
COMPA-Freigaben aus Timer1 und ohne Vorgabe für den Abstand oder
die Eigenzeit einzelner Timer1-Aufrufe. Die vier
[Referenzfahrten](wait_activebudget.md) erlauben die bisherige
1.570-Takte-Annahme nicht pauschal.

## Wo das gilt

Verknüpftes RF2000-X44-Bild #2995, normaler Druckpfad, gültige Objekte,
Register, Stack, Queue und Uhren wie im [V2-Profil](wait_activedirect.md).
Terminal null, keine direkte Bewegung, Pause, Abschaltung oder fällige
Heizabschaltung. Auch die Bremsphasen 7 und 8 bei `0x0a9d` sind
ausgeschlossen. Terminal null allein würde den Vergleich bei
`0x2eda4` nicht festlegen. Bei aktiver Linie ist die Queue belegt und der aktive
Zeiger bleibt bis zum erneuten Laden gültig. Die geprüften Timer1-Aufrufe
kehren über RETI zurück. Eine abgebrochene oder nie zurückkehrende
Ausführung zählt nicht als bestanden.

Es gelten die [Bedingungen für den Sender](wait_activeblock.md) mit
folgendem Ersatz für das gemischte Zeitbudget. Der Vordergrund hat
Rückstand, UDRIE0 und globales I gesetzt. UDR ist bereits sichtbar
frei. Es zählt nur eine lückenlose Folge zulässiger Auswahlen ohne
laufenden Dienst am Anfang, mit höchstens fünf Takten je Befehl.
Nach RETI läuft genau der wieder aufgenommene Befehl vor der nächsten
Auswahl. Nur Timer1 lässt andere Dienste ein und sperrt sich selbst.

Für jedes Präfix der Dauer t seien die Anzahlen von A, B, Überlauf
und RX durch `b + ⌊t/P⌋` begrenzt, mit b = (2, 2, 2, 4) und
P = (2.470, 4.096, 16.384, 640). H ist die Summe dieser vier Obergrenzen.
Q ist die mit 262, 850, 87 und 82 multiplizierte Summe. Es reicht
eine Schranke für die gesamte Eigenzeit jeder Gruppe. Zusätzlich
darf jede Timer1-Freigabe bei `0x2ee72` einmal A und 262 Takte
hinzufügen. Die zweite Rechnung mit 231, 740, 85 und 82 setzt
entsprechend engere Summenschranken voraus.

## Was ein weiterer Timer1 kostet

Der [Prüfer](wait_activecharge.py) zählt in einem Timer1-Aufruf m
zulässige Auswahlen und r Ausführungen von `0x2ee72`. Mit s = m − r
gelten **s ≥ 4 und Eigenzeit + 262r ≤ 226s**. Gezählt werden acht
Takte für Eintritt und Sprung, die tatsächlichen Kantenpreise und
fünf Takte für RETI. Der erste Befehl nach SEI oder einer möglichen
Freigabe über SREG zählt nie als Öffnung.

| Übermenge der Wege | Zustände | s mindestens | Maximaler Wert von Eigenzeit + 262r − 226s |
|---|---:|---:|---:|
| Nullzeiger bei der Verzweigung oder kein Besuch | 30.556 | 9 | −1 |
| Aktive Linie ohne die drei Rückstellungen | 29.033 | 10 | −857 |
| E-Rückstellung | 28.745 | 4 | −240 |
| Z-Rückstellung | 28.704 | 4 | −78 |

Die vier Rechnungen dürfen Wege gemeinsam enthalten. Bei E liefert
`0x2dcd4` genau 512 und damit den kurzen Rückweg. Bei beiden
[Z-Rückstellungen](../solo_adc_z.py) bleibt das Z-Bit der Linie
gesetzt. Auch bei offener Korrektur liefert die Prüfung dann null
für die zusätzliche Frist. Die [Rückgabekontrolle](../solo_tx_retry.py)
beschränkt jeweils nur die betroffene Klasse. Außerhalb dieser Fälle
bleiben die langen Rückwege zugelassen.

Für jeden Zustand wird eine obere Schranke bis zum Eintritt in diesen
Zustand berechnet. Der Prüfer zerlegt den Graphen in stark verbundene
Komponenten und prüft nach der Berechnung die Ungleichung für jede
Kante erneut. Ein Zyklus mit positiver Gewichtssumme oder ein fehlender
Zustand lässt die Prüfung scheitern. Für Präfixe bis zu einer Auswahl
reicht ein Zuschlag von 314 statt der Schranke null am Ende.

## Warum der Sender gewinnen muss

Angenommen, alle N Vordergrundstellen bis zur Ausführung des letzten
Befehls wären durch andere Dienste besetzt. Jeder von q Timer1-Aufrufen
verdeckt nur eine solche Stelle. Auch jede seiner m Öffnungen muss
einen eigenen vorrangigen Dienst haben. Andernfalls gewinnt TX dort.
Mit den aufsummierten m, r und s folgt

* `N ≤ H + r − m + q ≤ H − 3s/4` und `s ≤ H`.
* `t ≤ 5N + Q + 226s`. Die möglichen Zusatzdienste für r sind schon
  im Preis des Timer1 enthalten.

Ersetzt man s durch H und rundet die Quotienten vorübergehend nicht
ab, bleibt die Steigung unter eins. Für N = 98 folgen zunächst
139.055 Takte. Jetzt mit ganzzahligen Anzahlen und
`s ≤ min(H, ⌊4(H−N)/3⌋)` wiederholt einsetzen. Bei höchstens 38.807
Takten bleiben **96 statt der erforderlichen 98** vorrangigen Dienste.
Damit muss TX spätestens an der letzten Stelle gewinnen, einschließlich
eines dort verschachtelten TX. Für die Zeit bis zur Entnahme wird
getrennt mit 314 Zuschlag und 46 Takten bis zum Schreiben gerechnet.
Es folgen höchstens 147.075 Takte, bei den engeren Summen 69.798.
Dies sind keine Fristen für die komplette UART-Übertragung.

Damit greifen die [zwei Fenster vor der Watchdog-Prüfung](wait_activegap_tx.md)
und die beiden [blockierenden Warteschleifen](wait_activeblock.md)
auch unter den hier genannten Bedingungen für die Anzahl der
Entnahmen. Die frühere 56.695-Takte-Frist setzt weiterhin das alte
Budget voraus. Für 700 und 1.800 Stellen
reichen schon die ersten oberen Anzahlen 498 und 814 zum Widerspruch.
Die Aussage setzt sichtbare Bereitschaft voraus. Sie begrenzt weder
die Zeit bis zum Eintritt in eine Funktion noch die gesamte
[Zeitprobe vor dem Einlesen](wait_activestamp.md).

```sh
python3 -B -m unittest joint.wait_activecharge_test
python3 -B joint/wait_activecharge.py "$SOURCE" "$W/2995.zip" | tail -1 | sha256sum
```

SHA-256 der letzten Zeile einschließlich LF
`269788d5c4dcade2373f2db19077d3c12067c458ca6eb8c5a9e0dfa5cf1f0b68`.
