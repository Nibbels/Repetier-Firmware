# Solo #2995 · Wann der Sender einen TX in Timer1 überhaupt treffen kann

**An 116 Zeitpunkten in den sechs untersuchten Fahrten reicht die [statische Phasenschranke](solo_tx_grid.md) allein nicht aus. An keiner davon kann der Sender unter den geprüften Regeln sein nächstes Byte im laufenden TX beenden.** Das gilt auch bei sofortiger Reaktion auf die letzte vollständige Bestätigung. Für andere Vorgeschichten bleiben die 225 phasenabhängigen Adressen offen.

[solo_tx_credit.py](solo_tx_credit.py) verwendet die vier [Pausenfahrten und die beiden vollständigen N238-Gegenproben](solo_rx_windows.md). Er rekonstruiert aus den Zeitintervallen von Timer1 und TX die Verschachtelung und ordnet die Rückkehradressen den neu berechneten Phasenmengen zu. Die Eingangsbytes, Lesungen, Befehlszeiten und Bestätigungen vor dem Schnitt müssen beim Zusammenlegen übereinstimmen.

| Verschachtelter TX | Alle sechs Fahrten | Gleiche Anfänge einmal |
|---|---:|---:|
| Adresse in jeder Phase abgedeckt | 3.399 | 893 |
| Phase ausreichend | 1.210 | 338 |
| Phase außerhalb der Schranke | 271 | 71 |
| Zusätzlicher COMPA-Abstand erforderlich | 160 | 45 |
| Vor erstem COMPB und vor dem ersten Hostauftrag | 12 | 2 |
| Gesamt | 5.052 | 1.349 |

Von den 225 Adressen kommen 22 vor. Die 71 + 45 offenen Zeitpunkte verteilen sich auf elf Adressen. Auf die sechs besonders engen Stellen entfallen hier nur `0xe7a6`, `0xe7a8` und `0x2d32c`. Das N von N14 endet in jeder Fahrt bei TX mit Rückkehr nach `0xec12`. Die Phase mit Überlauf in 2.950 und COMPB in 3.014 Takten genügt. Das Lesen erfolgt 55 Takte nach Byteabschluss. Nur bei 275 ms überschneiden sich zusätzlich zwei Bytes von N240 mit TX. Für `0x2ed9a` und `0x2d290` genügen alle Phasen. Die Lesungen erfolgen nach 106 und 107 Takten.

## Ausschluss allein aus der bisherigen Folge

Es bleibt jeweils die gesamte Vorgeschichte bis zur Auswahl des Senders erhalten. Erst der Zeitpunkt des nächsten Byteabschlusses darf sich ändern. Die Leitung benötigt 640 CPU-Takte pro Byte. Ein bereits fertiges Byte hätte Vorrang vor TX. Der TX dauert höchstens 84 Takte.

- **96-mal** sind vor dem nächsten Paket genau fünf Plätze belegt. Das betrifft 89 Zeitpunkte bei G1 und sieben Stellen im abschließenden Befehlsstrom. Selbst eine Bestätigung genau bei TX-Auswahl ließe das erste Byte erst nach 640 Takten zu.
- **Viermal** liegt der früheste Abschluss aus dem vorigen Byte und dem Leitungsabstand mindestens 183 Takte hinter dem spätesten TX-Ende.
- **Dreimal** steht noch der siebte Befehl des ASCII-Vorlaufs aus. Erst danach gibt das Hostmodell N15 frei.
- **13-mal** sind alle 5.734 Bytes bereits empfangen. Die geprüfte Folge hat kein weiteres Byte.

Der Prüfer rekonstruiert jede der 259 Bestätigungen je Fahrt unabhängig von den Zeitangaben des Senders. Der verknüpfte 61-Takt-Pfad schreibt kein Byte. Bei 74 Takten wird UDR nach 42 Takten beschrieben. Zum späteren Zeitpunkt von Schreibzugriff und Ende des vorherigen Zeichens kommen 640 Takte. Für jede vollständige Bestätigungszeile muss das so bestimmte Ende des LF mit dem protokollierten Zeitpunkt übereinstimmen. Eine um einen Takt verschobene Bestätigung und ein fälschlich als leer markierter TX fallen bei der Gegenprüfung durch.

Ein **sechster Platz** würde bei denselben Vorgeschichten alle 96 Ausschlüsse wegen fehlenden Kredits aufheben. Selbst einschließlich 640 Takten Reaktionszeit bleiben dann 6.870 mögliche Zeitlagen bis zur jeweils beobachteten TX-Rückkehr. Diese Gegenrechnung prüft die Eintrittsbedingung. Sie simuliert keinen neuen Dauerlauf mit sechs Plätzen und belegt keinen Verlust.

## Wiederholung

Nach [der Phasenprüfung](solo_tx_grid.md) und [der Fensterprüfung](solo_rx_windows.md) mit denselben Eingaben und aktiven Assertions ausführen.

```sh
python3 -B "$R/solo_tx_credit.py" "$CURRENT" "$ARDUINO" "$rx" "$rx/admission" "$rx/peaks"
```

Die Zuordnung ersetzt keine Prüfung anderer Ankünfte oder der übrigen Voraussetzungen zu COMPB, COMPA, Vordergrund und Folgeinterrupts. `releaseProof=False`.
