# Solo X44 · Neuer Timer1 mit früher Rückkehr

**Bei der Rückkehr in den Vordergrund darf der nächste Timer1 auch eine Restwartezeit oder nominales Z haben.** Auch seine Rückkehr vor der letzten benötigten Auswahl ist jetzt enthalten. Bei mindestens 1.900 Takten Abstand zum nächsten B- und Überlaufflag bleiben für diese Rechnung 1.012 Adresspaare zeitlich offen. Bei 1.532 Takten sind es 255.052. Der Abstand beschreibt die Timerphase bei Beginn von TX. Er ist keine Empfehlung für eine geänderte Timerperiode.

Der [Prüfer](solo_tx_fresh.py) wiederholt die [Rechnung mit getrennten Aufrufkontexten](solo_tx_retire.md). Die letzte dortige Zeile mit der Schrittbedingung auch beim NOP bleibt die Ausgangslage. Es gilt zunächst höchstens ein neuer Timer1 pro ununterbrochener RX-Folge. Jeder Eintritt muss die geprüften Queue- und Betriebsbedingungen erfüllen. Im neuen Timer1 sind beide Zweige des Tests bei 0xe716 möglich, der Fehlerzweig bei 0xe610 bleibt ausgeschlossen. Die [Z-Wiederholung](solo_adc_z.md) wird getrennt gerechnet. Die [früheste erneute E-Freigabe](solo_tx_rearm.md) im neuen Timer1 liegt außerhalb der ersten sieben Auswahlen.

## Ab der Rückkehr des alten Timer1

Die Pfadsuche ab Vektoreintritt endet beim Erreichen der benötigten Auswahl oder am Ende von RETI. Sie unterscheidet die tatsächlich garantierte Zahl der Öffnungen auf diesem Pfad. Alle Zeiten enthalten den Eintritt.

| Garantierte Auswahlen j | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Bis zur Auswahl j im neuen Timer1 | 204 | 205 | 206 | 407 | 1.220 | 1.231 | 1.233 |
| Bis RETI nach j Auswahlen, falls eine weitere nötig ist | – | – | 647 | 774 | 776 | – | – |

Für n verbleibende Auswahlen sei F(n) der [Vordergrundpreis](solo_tx_foreground.md) an der jeweiligen Adresse. Ohne Eintritt gilt F(n). Endet die Betrachtung im neuen Timer1 nach j Auswahlen, kommen zu seinem Preis höchstens F(n−j+1) Takte hinzu. Kehrt er nach j < n Auswahlen zurück, gilt derselbe Vordergrundpreis zusätzlich zu den Kosten bis RETI. Der Befehl nach RETI darf vor der nächsten Auswahl ausgeführt werden. Beide Teile des Vordergrunds bilden zusammen einen einzigen Weg im Vordergrundgraphen.

Der Prüfer nimmt für jede Restlänge das Maximum und bildet wie bisher den laufenden größten positiven Zuschlag zur alten Fortsetzung. Es gibt 431 verschiedene Folgen. Die höchsten Zuschläge für eine bis sieben restliche Auswahlen betragen 888, 888, 888, 1.156, 1.644, 1.644 und 1.644 Takte. Für die [56 Stellen mit möglicher Rückkehr](solo_tx_foreground.md) liegt keine erneute Freigabe durch den alten Timer1 innerhalb der sieben Auswahlen. Für die übrigen 2.605 gelten die bisherigen Ergebnisse einschließlich Doppel-A.

## Zeitlich offene Paare und mögliche Freigaben

Jede Zeile verwendet dieselben 2.661 × 84.515 Adresspaare. Eine einzige unbewiesene Phase in der jeweiligen Menge genügt für einen Eintrag. In den letzten beiden Spalten zählt zusätzlich jede mögliche E-Freigabe im Vordergrund, soweit sie noch nicht gezählt wurde.

| B und Überlauf frühestens ab Takt | Phasen von 16.384 | Queue beim geschützten Test belegt | Mit möglichem Warten auf Ausgänge | Mit allen sechs Aufrufstellen |
|---:|---:|---:|---:|---:|
| 1.532 | 10.196 | 255.052 | 255.273 | 256.185 |
| 1.600 | 9.924 | 170.863 | 171.092 | 172.029 |
| 1.720 | 9.444 | 85.746 | 85.988 | 86.974 |
| 1.800 | 9.124 | 1.359 | 1.615 | 2.633 |
| 1.900 | 8.724 | 1.012 | 1.272 | 2.295 |
| 2.200 | 7.524 | 1.002 | 1.262 | 2.286 |
| 2.531 | 6.200 | 911 | 1.172 | 2.212 |

Das sind hinreichende Zeitbedingungen ab TX ohne vorherigen Rückstand bei 640 Takten je Byte. Die Prüfung endet vor Takt 2.531, sobald RX vor dem nächsten möglichen Byteabschluss zurückkehrt. Sie sagt nichts über die Häufigkeit der Paare, den Beginn nach einer Lücke oder einen tatsächlich verlorenen Empfang aus. Mit denselben drei Argumenten wie [solo_tx_grid.py](solo_tx_grid.py) und aktiven Assertions ausführen. Die Ausgabe nennt nach dem Abstand und der Phasenzahl die Zeitfälle, dann alle sechs Aufrufstellen, dann nur das Warten auf Ausgänge. `releaseProof=False`.
