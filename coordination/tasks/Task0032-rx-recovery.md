# Task0032 · RX-Recovery

**Aktualisierung, 16.12.2026.** Die nachstehenden 298 Fälle sind in der regulären Empfangsprüfung enthalten. [Weitere 30 Fälle und Korrektur der Sendefrist](Task0032-handoff-panel.md#zwei-verschiedene-fristen). Frische der Hostantwort und Hardwareabnahme bleiben offen.

**Ausgangslage, 15.12.2026.** [Auftrag](https://github.com/Nibbels/Repetier-Firmware/pull/283#issuecomment-7734058291) und [Empfangsvertrag](../../docs/communication.md). Die verlustfreien Lastprüfungen für #283 und der getrennte DMS-Versuch #284 bleiben unverändert. Die −38 Takte in #2899 waren eine verfehlte FIFO2-Frist bei vollständigen Daten ohne DOR.

## Lokaler Nachweis

[Prüfstand 401026a5](https://github.com/Nibbels/Repetier-Firmware/tree/401026a5201bef1aec7faf905f1e31f83cf4bce2/tests) mit unveränderter Firmware 7cf81d9e. Der vorhandene Treiber `tests/serial-protocol.py` führt 298 zusätzliche Fälle aus `serial-recovery.inc` in getrennten Prozessen aus. Er benutzt die echten RX-/TX-Ringe, Parser, Wiederholungslogik, Befehls-FIFO und äußere Dispatch-Schleife. Register, Uhr, Host und Aktorwirkung sind simuliert. Die Zählung belegt Dispatch, keine physische Bewegung. Der Modellhost besitzt die unveränderte Originalantwort und sendet sie nach der Anforderung frisch. Diese Voraussetzung ist am realen Host offen.

Nach angenommenem N1 und veröffentlichtem ACK 1 folgt N2 als geprüftes ASCII, Binary V1 oder V2 mit 12, 7 oder 10 Bytes. Die 26 nichtleeren echten Präfixe ergeben sich aus 11 + 6 + 9 Schnitten. Für die Wiederholungsfälle startet eine falsche Prüfsumme des vollständigen erwarteten Rahmens die erste Anforderung. Vor einer binären Antwort sendet der Modellhost 31 Nullbytes.

| Fälle | Beobachtung und Einordnung |
|---:|---|
| 26 | **Sicher abgebrochen.** Bei 200 ms Leerlauf bleibt der normale Teilrahmen erhalten, bei 201 ms ohne Rest folgt der terminale Stopp ohne Resend. N1 bleibt letzter angenommener Befehl. |
| 26 | **Regulär vollständig.** Liegt der Rest beim Besuch nach 201 ms vor, wird N2 einmal angenommen und ausgeführt. |
| 26 | **Korrigiert unter der Hostannahme.** Auf eine Teilantwort folgen nach 2.000 ms erneut Resend für N2, dann die vollständige Originalantwort, genau ein ACK 2 und ein Dispatch. |
| 26 | **Sicher abgebrochen.** Wiederholte Teilantworten verlängern die Fristen nicht. Nach drei Anfragen und drei Antwortfenstern endet der Versuch bei N1. |
| 174 + 6 | **Sicher abgebrochen.** FE, DOR, UPE an jeder Byteposition, je 87 im Normalempfang und während der Wiederholung, dazu sechs Ringüberläufe. Keine Annahme von N2, keine Freigabe durch weitere Bytes. |
| 6 | **Sicher abgebrochen.** DOR unmittelbar vor bzw. nach Veröffentlichung des wiederholten N2. Der Stand ist N1 bzw. N2, beide ohne ACK 2 oder Ausführung von N2. |
| 3 | **Korrigiert unter der Hostannahme.** Bei vollem TX-Ring wartet der beschädigte N2 auf ACK 1. Nach Entlastung folgen ACK 1, bei Binary die Prüfsummendiagnose, Resend 2 und Steuer-ok. Erst nach gültiger Annahme folgt ACK 2. |
| 3 | **Korrigiert unter der Hostannahme.** Nach N65535 lautet die Anforderung in allen Formaten 65536. Antwort und ACK tragen bei Binary 0, bei geprüftem ASCII 65536. |
| 2 | **Fortschritt belegt.** Beim vollen Befehls-FIFO bzw. geborgten M117-Text bleibt der fehlerhafte nächste ASCII-Rahmen im RX-Ring. Erst der reguläre Dispatch gibt Platz für die Wiederholung frei. |

In allen 58 erfolgreichen Fällen mit N2 bzw. Sequenzgrenze simuliert der Host zusätzlich ein verlorenes ACK durch identische Wiederholung. Die Antwort ist Skip und ok ohne zweiten Dispatch. Zwei lokal kompilierte Gegenproben scheitern gezielt. Abbruch schon bei 200 ms verletzt den Präfixerhalt. Lesen trotz offener Quittung verletzt bei V2 den Aufschub unter TX-Stau.

## Nächste Entscheidung

**Unentscheidbar am Empfänger allein.** Die gleiche Zeilennummer und XOR-Summe erlauben etwa X10 und X01. Auch Nullfolge, Stille oder TX-Marker belegen keine frische Antwort. Ein unvollständiger Rahmen oder ein physischer Verlust kann zudem Fremd- oder Notfallbefehle verdecken. [Hostanalyse](../../tools/task0032/resend-host-contract.py).

**Ungeprüft.** Zuerst für genau einen offenen Auftrag mit Repetier-Server 1.4.18 die unveränderte Historie, eine frische Übertragungsgrenze und den Ausschluss verlorener anderer Befehle nachweisen. Danach erst Streaming und alte Antworten über einen Zählerumlauf prüfen. Ein früherer Recovery-Einstieg darf den Dispatch, der den Empfangsspeicher freigibt, nicht dauerhaft sperren. Fortschritt oder unabhängige Abbruchfrist unter TX-Stau nachweisen. Stop, M110/M112, Heizung und Watchdog behalten Vorrang. Bis dahin bleiben die bestehenden terminalen Pfade erhalten.
