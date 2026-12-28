# Solo X44 · Arduino und Native durch denselben Druck

**Die neun Dateien mit Ereignissen und Zeitpunkten sind paarweise bytegleich.** [Arduino #2997](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52161912577) und Native #1433 von `22defc3618ba3445c4eafe324529fe8e9aa73f17` laufen getrennt vom Bootloader bis zur Abfrage nach M400. Pro Programm teilt der [Beobachter](solo_tx_arrivals.md) den Lauf unmittelbar vor N238 in vier Fortsetzungen. Alle neun Dateien stimmen auch mit dem früheren Arduino-Lauf auf #2995 überein.

Die zwei realen Anwendungen unterscheiden sich in 530 von 247.996 Flashbytes. Der [Start](solo_build_print.py) prüft den Task0039-Vergleich, Archive, ELF, HEX, Symbole, Befehle und die fünf Stellen der Interruptprüfung. Das Konstruktorwort an 0x5092 führt bei Arduino über 0x39e und bei Native über 0x282 zum selben Programmteil bei 0x3b2ec. Jedes Programm verwendet seine eigene Sprungtabelle. Die [unabhängige IRQ-Prüfung](solo_irq_preserve.md) vergleicht auch die Erhaltung der Register.

## Zeitanteile

Der [Abgleich](solo_build_check.py) misst von der Bearbeitung von N15 bis zum Beginn von M114. Die 256 G1 fordern 98 mm/s an. Der Host sendet Binary V2 mit 250.000 Baud und höchstens fünf offenen Paketen. Die Wartezeit vor N238 verändert auch die Brems- und Wiederanfahrphase. Jede Spalte enthält CPU-Takte bei 16 MHz. Die letzte Spalte gehört bereits zu den Diensten neben Timer1.

| Pause | Gesamt | Timer1 eigen | COMPA | COMPB | Überlauf | RX | TX | Außerhalb IRQ | In Timer1 verschachtelt |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 ms | 31.468.030 | 14.001.279 | 341.676 | 2.362.526 | 153.830 | 461.168 | 162.898 | 13.984.653 | 1.868.329 |
| 200 ms | 32.228.507 | 14.009.263 | 341.531 | 2.419.639 | 157.595 | 461.168 | 163.046 | 14.676.265 | 1.800.439 |
| 275 ms | 32.998.603 | 14.107.874 | 351.331 | 2.477.532 | 161.360 | 461.168 | 162.972 | 15.276.366 | 1.841.213 |
| 500 ms | 36.246.611 | 14.780.410 | 347.498 | 2.721.370 | 177.225 | 461.168 | 163.046 | 17.595.894 | 1.875.384 |

Der Prüfer schneidet die sechs Vektoren am Messfenster ab und zählt nach Eintritt und Rückkehr jeweils nur den innersten Dienst. Eine zweite Rechnung bildet die Vereinigung aller Intervalle. Die Differenz zur Summe der vollen Vektorzeiten entspricht genau der Korrektur von Timer1. Die Zeit außerhalb der IRQ umfasst auch Planung, Bedienung und Warten. Daraus lässt sich keine freie CPU-Reserve ableiten.

## Bewegung und Empfang

Die beiden X-Abstände messen von der letzten steigenden Flanke einer Linie zur ersten der nächsten. Bei 275 ms wird die Queue noch nicht leer. Trotzdem dauern **beide** Übergänge bereits je 49.214 Takte. Erst bei 500 ms läuft die Queue vor N238 leer. Die Ausführung beginnt bei den vier Varianten mit derselben Anfahrt und liefert jeweils 9.174 X-Flanken sowie netto 896 E-Schritte. Die letzten zwei E-Gegenschritte sind vor M114 abgeschlossen.

| Pause | N237 auf N238 | N238 auf N239 | E-Pulse | Davon rückwärts | Einzelne RX | Zweierfolgen |
|---:|---:|---:|---:|---:|---:|---:|
| 0 ms | 4.170 | 4.154 | 910 | 7 | 5.686 | 24 |
| 200 ms | 4.093 | 5.057 | 910 | 7 | 5.690 | 22 |
| 275 ms | 49.214 | 49.214 | 936 | 20 | 5.694 | 20 |
| 500 ms | 3.618.019 | 6.445 | 926 | 15 | 5.694 | 20 |

Für den Empfang zählt der gesamte Lauf einschließlich der Einrichtung mit 5.734 Bytes je Variante. Endet das nächste Byte bis einschließlich RETI des letzten RX, gehört es zur laufenden Folge. Alle übrigen beginnen eine neue. Die längste Zeit vom Byteende zur UDR-Lesung beträgt bei einem Neubeginn 948, beim Folgebyte 391 Takte. Längere Folgen fehlen in diesen Spuren. Die bestehende Überlaufprüfung ergibt höchstens 1.013 Takte. Kein registrierter ADC-Verlust. Alle 1.128 verschiedenen TX-Eintritte in Timer1 und alle 14 [möglichen Sendefenster](solo_tx_sender.py) bestehen den bisherigen Abgleich. Zusätzlich zu sechs Senderkontrollen scheitern vier Änderungen an Lesezeit, Byteende, Dienstlänge und Schachtelung.

## Wiederholung

Wie bei der [vollständigen Druckfahrt](solo_endpoint_print.md) stammen Quellreferenz und Eingabearchiv aus `35798809` und #2992. Die Bootloader-Datei, GNU-AVR-Werkzeuge und Beobachter bleiben gleich. Für den unabhängigen Bezug dient die frühere Datei aus [solo_endpoint_binary.py](solo_endpoint_binary.py) mit #2995. R bezeichnet dieses Verzeichnis, BUILD den sauberen Stand `22defc36`. Die beiden Ausgabeverzeichnisse müssen neu sein.

```sh
for program in arduino native
do
    python3 -B "$R/solo_build_print.py" "$program" "$BUILD" "$REF" "$ZIP2992" "$BOOT" "$OBJDUMP" 2997.zip 1433.zip "$program"
done
python3 -B "$R/solo_build_check.py" binary.json arduino native
```

Der gemeinsame SHA-256 über die neun Dateinamen mit Nullbyte und jeweils 32 Digestbytes lautet `c3802e651c00bd9a13bff24d5ceb38a110106d12191879c4884f2a3630031fef`. Das Ergebnis gilt für den geprüften Simulator, die festen Eingaben und die protokollierten Größen. Andere Empfangsphasen, beliebige Druckfolgen und ein physischer Druck bleiben gesondert zu prüfen. `releaseProof=False`.
