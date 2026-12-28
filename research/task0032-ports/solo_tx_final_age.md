# Solo X44 · Z-Alter bei der letzten Heizfreigabe

**Bei gesättigtem Z-Alter reichen für die drei verbleibenden Paare ein freier TX-Marker oder eine einzelne Probenreservierung.** Damit sind auch die Erneuerung einer aktiven Bettfreigabe, der zweite Timer3-Versuch und ein gleichgerichteter E-Puls ohne Wartezeit zulässig. Der Abstand zum ersten COMPA ist beliebig. Es gelten die [Bedingungen für den letzten Timer1](solo_tx_final_gap.md) mit beiden alten OCF1A-Tests frei und die [M400-Bedingungen](solo_tx_drain.md) einschließlich der 10.380 Timerphasen bis zur ersten Empfangslücke.

## Welches Alter zählt

Maßgeblich ist das gespeicherte Alter der letzten physischen Z-Flanke bei Auswahl von TX. Ab 0x2c976 gibt es im alten Timer1 keine direkten Schreibzugriffe auf 0x0208 bis 0x020b mehr. Die indirekten Zugriffe betreffen wie bisher den Queue-Eintrag und die Leerlaufplanung. Der Z-Zähler gehört ausschließlich Timer1. Eine letzte Z-Korrektur **vor** TX kann den Wert geändert haben.

`ComparePhaseClock` startet gesättigt bei 0xffffff. Nach einer Z-Flanke beginnt das Alter bei der negativen abgelesenen Phase. Zur erneuten Sättigung muss die Summe der tatsächlich angerechneten Perioden seit dieser Flanke mindestens 0xffffff plus diese Phase betragen. Übersprungene Perioden zählen dabei nicht. Die verstrichene Wandzeit genügt als Kriterium nicht.

Der [Prüfer](solo_tx_final_age.py) verwendet dieselben zwei Eingaben wie die [Timer1-Rechnung](solo_tx_final_gap.py) und wiederholt die [Prüfung der Z-Arithmetik](solo_tx_retry_age.md). Bei erreichtem Maximum überspringt der nächste Timer1 bei 0xe6be die ganze Addition. Seine erste Öffnung liegt spätestens nach 145 statt 172 Takten. Bleibt die Summe aus Alter, neu programmiertem TOP und eins höchstens 0xffffff, entfällt bei 0xe6d8 nur das Begrenzen. Dafür genügt bei TOP bis 60.160 schon Alter höchstens 0xffffff minus 60.161. Beide Rechnungen lassen auch das Überspringen einer Gutschrift zu.

| Alter | TX bis | F1 für 0x28454 mit 0xe436 | 0x28454 mit 0xe438 | 0x2ca4e mit 0xe438 |
|---|---:|---:|---:|---:|
| Gesättigt | 84 | 520 | 519 | 516 |
| Gesättigt | 74 | 530 | 529 | 526 |
| Summe passt | 84 | 496 | 495 | 492 |
| Summe passt | 74 | 506 | 505 | 502 |

F1 zählt wie in der [Kanaltabelle](solo_tx_grants.md) ab 0xe438. Auch ohne Sättigung genügen bei passender Summe, freiem Marker und einzelner Reservierung die 501 Takte für den ersten Timer3-Versuch mit beiden Heizungen. Die Rechnung belastet jede der drei RX-Auswahlen mit einem vollständigen COMPA von 233 Takten und einer zusätzlichen Öffnung. Alle Auswahlen liegen vor Takt 1.486. Der dritte RX endet vor 1.920. An jeder Tabellengrenze liegt die erste Lesung spätestens bei 1.279. Ein weiterer Takt ergibt in der Schranke 1.280. Eine tatsächliche Überschreitung ist damit nicht nachgewiesen. `releaseProof=False`.
