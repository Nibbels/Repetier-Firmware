# Solo X44 · E-Saldo nach der letzten Advance-Änderung

**Bei ausgeglichenem E-Saldo und abgelaufener Wartezeit reichen 147 Takte für den ersten Extruderdienst.** Damit bestehen alle drei nach der [zweiten Heizprüfung](solo_tx_revoke.md) verbleibenden Paare ohne zusätzlichen Abstand bis zur ersten COMPA-Auswahl. Das gilt auch bei eingeschaltetem Bett und belegtem TX-Marker. Die späteste erste Lesung liegt bei 1.268 Takten. Die Grenze gilt für 10.380 Timerphasen bis zur ersten Empfangslücke.

## Was aus der letzten Buchung folgt

Der [stationäre Abschluss](solo_adc_idle.md) übergibt bei aktivem Advance und regulärer Freigabe den Vorhalt null an `setLeadSteps`. Ab 0x2ee80 bildet der Code die Differenz zum bisherigen Vorhalt. Ist sie null, bleibt der Saldo stehen. Andernfalls addieren 0x2ee98 und 0x2ee9a die Differenz zum bisherigen Saldo und schreiben ihn bei 0x2ee9c und 0x2eea0 zurück. Unter der bisherigen Bedingung gültiger Salden gilt daher unmittelbar nach der Buchung

**neuer E-Saldo = bisheriger E-Saldo − bisheriger Vorhalt.**

Bei Gleichheit ist der neue Saldo null. COMPA selbst kann daraus keinen neuen ausstehenden Schritt erzeugen. Das genügt für den Saldo am nächsten Dienst, solange keine weitere Buchung erfolgt. Die Rückgabe des letzten Eintrags allein garantiert keine Gleichheit. Bei einem Richtungswechsel sind der Saldo und die gespeicherte Richtung am betrachteten Dienst maßgeblich. Eine frühere Beobachtung genügt dafür nur bei unveränderten Werten bis zu diesem Dienst.

## Hinreichende Zustände beim ersten COMPA

Die [bisherigen Bedingungen](solo_tx_drain.md) gelten weiter. Insbesondere gibt es für diese drei Paare keine neue E-Freigabe in der ersten Folge. Beim ersten COMPA darf kein Heizvergleich abgelaufen sein, keine E-Sperre und kein Maschinenfehler vorliegen. Das E-Intervall beträgt 36. Maßgeblich ist der gespeicherte Rest der E-Wartezeit bei 0xd948, unabhängig vom Abstand zum nächsten Hardwarevergleich. Außer in der zweiten Zeile wird Rest null angesetzt.

| E-Zustand | Weitere Bedingungen | TX bis | F1 ab 0xe438 | COMPA bis | Erste Lesung bis |
|---|---|---:|---:|---:|---:|
| Saldo null | reguläre Heizprüfung | 84 | 520 | 147 | 1.268 |
| Rest 1 bis 254, Saldo beliebig | reguläre Heizprüfung | 84 | 520 | 158 | 1.279 |
| Ein Gegenschritt | Heizprüfung für Hotend, einzelne Reservierung | 84 | 505 | 170 | 1.276 |
| Ein Gegenschritt | einzelne Reservierung, freier TX-Marker | 74 | 516 | 170 | 1.277 |
| Abweichende Richtung, `draining_` aus | Bett bisher aus, einzelne Reservierung | 84 | 492 | 185 | 1.278 |
| Abweichende Richtung | Bett bisher aus, einzelne Reservierung, freier TX-Marker | 74 | 492 | 188 | 1.271 |

„Ein Gegenschritt“ verlangt Saldo +1 oder −1 mit abweichender Richtung, aktivem Advance und gelöschtem `draining_`. Dann geht der Test bei 0xdac4 über 0xdac6 zum Abschalten bei 0xdaf8. Bei größerem Gegensaldo ist ein Schreiben der Richtung zulässig. Solange 0xda34 eine abweichende Richtung sieht, scheidet der Puls bei 0xda44 aus. Die [Heizwerte](solo_tx_grants.md) enthalten den zweiten Timer3-Versuch.

[solo_tx_final_e.py](solo_tx_final_e.py) wiederholt den vorigen Prüfer mit denselben drei Eingaben und aktiven Assertions. Er berechnet die verzweigten COMPA-Wege am verknüpften Programm und prüft je Zustand 0x28454 mit 0xe436 oder 0xe438 sowie 0x2ca4e mit 0xe438. Für drei RX und einen COMPA reichen vier Öffnungen. Selbst bei voller Vorwegnahme des COMPA bleiben alle drei Auswahlen vor den ersten B- und Überlaufflags bei frühestens 1.486. Der dritte RX endet vor Takt 1.920. Bei gleichgerichteter Restschuld und möglichem Puls oder anderen nicht erfassten Zuständen bleiben die bisherigen Eintrittsbedingungen maßgeblich. `releaseProof=False`.
