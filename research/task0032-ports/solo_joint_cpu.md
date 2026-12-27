# Solo · Gemeinsame Prozessorzeit während sechs vollständiger Druckfolgen

**Das knappste Fenster von 16.384 Takten lässt dem Hauptablauf nur 247 Takte.** Über 4.096 Takte kann er ganz aussetzen. Die längste zusammenhängende Zeit in Interrupts beträgt 6.412 Takte bei der Pause von 275 ms. Davon entfallen 2.063 auf verschachtelte Dienste. Währenddessen verarbeitet der Prozessor auch zehn Empfangsbytes. Die Dauer dieser Folge ist deshalb kein Maß für eine ununterbrochene Interruptsperre.

## Bereich und Verfahren

Grundlage sind die [sechs geprüften Empfangsverläufe](solo_rx_windows.md) auf RF2000-X44 aus #2995, nach Start, G28 und aktivem BedMesh. Die Bewegung läuft mit E, X44 Auto und synthetischer Temperatur. Das Messintervall beginnt mit dem Aufruf von N15 und endet unmittelbar vor dem Aufruf von M114 nach M400. Die Zeitanteile gelten für diese sechs konkreten Abläufe. Der bereits untersuchte Bereich aller ersten Bytes von N238 enthält weitere mögliche Verläufe. Er wird hier nicht zu einer vollständigen Abdeckung aller Folgebytes erweitert.

[Der Prüfer](solo_joint_cpu.py) bindet jede vollständige Eingabespur an ihren SHA-256-Wert. Er zerlegt die Zeit zwischen der Auswahl eines Interrupts und seiner Rückkehr an allen Ein- und Austritten. Ausführungen innerhalb von Timer1 zählen zum jeweiligen inneren Dienst. An beiden Fensterrändern werden angebrochene Ausführungen auf die Schnittmenge gekürzt. Die übrigen Takte umfassen sämtliche Arbeit außerhalb dieser Dienste, einschließlich des Hauptprogramms und seiner Sperrbereiche. Sie stehen nicht vollständig dem Parser zur Verfügung.

Für die kumulierte Zeit F außerhalb aller Interrupts ist F(t+w) − F(t) zwischen zwei Änderungen am linken oder rechten Fensterrand linear. Ein Minimum liegt daher an einer Grenze oder um die Fensterbreite davor. Eine zweite Berechnung weist jedem einzelnen Takt den aktiven Vektor zu und vergleicht alle ganzzahligen Fensterstarts. Beide Verfahren liefern dieselben Minima, ersten Fundstellen und Einzelanteile für 789.441.056 Fenster auf zusammen 197.631.938 Takten. Vier kurze, teilweise angeschnittene Beispiele werden gegen vollständige Aufzählung geprüft. Drei ungültige Fälle mit überlappenden Diensten oder falscher Zeitfolge müssen scheitern.

## Knappste Fenster

Alle sechs Fahrten enthalten die gleichen ersten Fundstellen im gemeinsamen Abschnitt vor der Sendepause. Zeiten sind Takte bei 16 MHz. Die sechs Spalten der Interrupts enthalten ausschließlich eigene Zeit. Timer0 B schließt die Arbeit für PWM und ADC ein.

| Breite | Beginn | Hauptablauf | Timer1 | Timer0 A | Timer0 B | Überlauf | RX | TX |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 640 | 120.512.481 | 0 | 484 | 0 | 0 | 0 | 82 | 74 |
| 4.096 | 124.863.407 | 0 | 3.521 | 231 | 264 | 80 | 0 | 0 |
| 16.384 | 126.695.183 | 247 | 12.662 | 376 | 1.194 | 80 | 1.394 | 431 |
| 160.000 | 122.616.869 | 6.775 | 140.526 | 0 | 11.899 | 800 | 0 | 0 |

Im Fenster mit 247 verbleibenden Takten enden 17 empfangene Bytes und es gibt eine steigende E-Flanke. Im längsten Fenster der Tabelle schließt der ADC eine 32er-Gruppe ab. Die einzelnen Maxima der Dienste dürfen für diese Aussage nicht aus verschiedenen Fenstern addiert werden.

## Unterschiede nach N238

Die ersten drei Zeitspalten nach der Pause beziehen sich auf das Messintervall der Bewegung. Die letzten beiden Spalten beziehen sich auf den vollständigen Ablauf vom Start bis zur Antwort. Der ADC zählt veröffentlichte Gruppen zu je 32 Messungen.

| Pause in Takten | Gesamt | Außerhalb der Interrupts | Längste Zeit in Interrupts | Größtes RX-Alter | ADC-Gruppen |
|---:|---:|---:|---:|---:|---:|
| 0 | 31.468.030 | 13.984.653 | 5.003 | 948 | 1.082 |
| 1.986.084 | 32.154.929 | 14.610.162 | 5.000 | 983 | 1.088 |
| 3.200.000 | 32.228.507 | 14.676.265 | 4.950 | 948 | 1.088 |
| 3.690.019 | 32.535.258 | 14.922.033 | 4.950 | 1.054 | 1.090 |
| 4.400.000 | 32.998.603 | 15.276.366 | 6.412 | 948 | 1.094 |
| 8.000.000 | 36.246.611 | 17.595.894 | 5.661 | 948 | 1.119 |

Die Folge von 6.412 Takten beginnt bei 148.098.069. Sie enthält 4.349 Takte Timer1, 414 COMPA, 749 COMPB, 80 Überlauf und 820 RX. Der Prüfer gleicht in jeder Fahrt alle 5.734 empfangenen Bytes mit den tatsächlichen Registerlesungen ab. Keine verlorene ADC-Wandlung. Die größte Zeit bis zum Schreiben von OCR0B beträgt jeweils 668 Takte, vom Überlauf bis zur Quittierung jeweils 1.013. Die längeren Folgen nach der Sendepause sind relevant für die Versorgung des Planers, auch wenn die gemessenen RX- und Überlauffristen eingehalten sind.

## Wiederholung

Zuerst die Eingaben und Gegenproben aus [Empfang bis zum nächsten freien Byte](solo_rx_windows.md) ausführen. `rx` verweist auf das Verzeichnis mit den vier `stop*.json` und dem Unterordner `peaks`. Der zweite Aufruf erfordert NumPy. Beide benötigen aktive Assertions.

```sh
python3 -B "$R/solo_joint_cpu.py" "$rx" "$rx/peaks"
python3 -B "$R/solo_joint_cpu.py" "$rx" "$rx/peaks" --dense
```

Die Analyse liefert eine Untergrenze der tatsächlich beobachteten Zeit außerhalb von Interrupts je Fensterbreite in genau diesen Spuren. Die Ableitung einer garantierten Mindestbedienung für beliebige Eingaben, die maximale zusammenhängende Sperrzeit und die Qualifikation der endgültigen Firmware bleiben offen. `releaseProof=False`.
