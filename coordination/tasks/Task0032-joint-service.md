# Task0032 · Extrusion, Heizbetrieb und Empfang unter Bewegung

**Referenz vor PR #277.** Die folgenden 88 Läufe gehören zu Canonical 2880. Der [Vergleich mit der neuen Timer1-Berechnung](Task0032-timer1-service.md) ergänzt 20 Lastfälle und acht erzwungene Stillstände je Version.

**Die gemeinsame Abnahme bleibt gesperrt.** In den verknüpften AVR-Läufen des RF2000 treten zwei unterschiedliche Grenzen auf. Bei hoher Schrittlast kann die Temperaturregelung ihre Frist verpassen. Bei ungebremstem Empfang kann die Hauptschleife den Softwarepuffer zu langsam leeren. Die Heizung schaltet im ersten Fall wie vorgesehen ab. Schutzfristen, Firmware, Geometrie und Nachschubmessung bleiben unverändert.

Von 88 Läufen enden 75 regulär, zwei am beobachteten Abschaltpfad und elf am ersten RX-Verlust. Die beiden Wiederholungen bei 30 mm/s gehören zur Zählung. Der unabhängige Auswerter verwirft 569 gezielte Veränderungen der Aufzeichnungen. Er prüft unter anderem die Richtung der STEP-Flanken, Advance, ACK-Zeitpunkte, Heizfreigaben, Watchdog und die Unterscheidung der beiden Fehlerarten.

## 1. Reine E-Bewegungen und Wechsel zurück zu XY/E

Alle vier Boards absolvieren mit 0 und 20 ms Advance dieselben 18 binären G1 bei 10 mm/s. Zehn Zeilen bewegen ausschließlich E, darunter Rückzug und Wiederzufuhr um je einen Schritt. An den zwölf Wechseln zwischen E und räumlicher Bewegung oder zwischen entgegengesetzten E-Richtungen stehen Austritts- und Eintrittsrate auf null. Bei reinen E-Zeilen bleibt die Vorsteuerung null. Innerhalb gleichgerichteter Folgen sind Übergänge mit Fahrt möglich.

| Advance | X | Y | E vor | E zurück | E netto | Offene E-Schritte am Ende |
|---|---:|---:|---:|---:|---:|---:|
| aus | 120 | 32 | 74 | 46 | 28 | 0 |
| 20 ms | 120 | 32 | 98 | 70 | 28 | 0 |

Gezählt sind physische Flanken nach dem vorbereiteten Vorlauf. Die 24 zusätzlichen Schritte in beiden Richtungen gleichen sich aus. Auch die verbleibende Vorsteuerung ist null. Während 120 ms kommen zusätzlich 2.400 Kommentarbytes an. Diese acht Versuche ergänzen die [gemischten E-Folgen und den Wiederanlauf](Task0032-xe-ratios.md).

Bei sechs reinen E-Zeilen zu je 256 Schritten mit 30 mm/s Solltempo kommen auf allen Boards genau 1.536 positive E-Flanken an. Die mittlere Hälfte der Flankenfolge erreicht auf RF2000v2 **4.631 bis 4.667 Schritte/s**, auf den drei anderen Boards **4.985 bis 5.006 Schritte/s**. Die geplanten Spitzen liegen bei 6.250 bzw. 6.944. Über die gesamte Bewegung einschließlich der Rampen bleiben 4.581 bis 4.945 Schritte/s.

## 2. Empfang mit eingeschalteter Heizung

Sechs bestätigte G1 mit jeweils 512 X- und 64 E-Schritten ergeben 3.072 X und 384 E. Die G1-Übertragung beginnt nach 65.536 Takten. Die Kreditgrenze beträgt 127 Byte. Erst nach dem letzten echten ACK beginnt der getrennte Empfangsversuch. Von 122 bis 622 ms starten je vier Bytes in 3.200 Takten mit 640 Takten Abstand. Das ergibt 10.000 zusätzliche Bytes in 500 ms. Die wiederholten acht Byte langen Kommentarzeilen beanspruchen keinen weiteren G1-Platz. Ihre Ankunft wird absichtlich nicht durch ACKs begrenzt.

Bei **30 mm/s Solltempo** verbrauchen alle acht Kombinationen jedes Byte in Reihenfolge. In jedem der fünf 100-ms-Fenster laufen X, E und der warme Heizausgang gleichzeitig. Die Vergleichsläufe halten die G1-Bytes und den Bewegungsbeginn fest.

| Im selben 500-ms-Fenster | X-Schritte/s | E-Flanken/s | Höchste IRQ-Belegung in 10 ms über den gesamten Lauf |
|---|---:|---:|---:|
| Ohne zusätzliche Bytes | 3.836–3.856 | 480–482 | 56,53 % |
| Mit 20.000 RX-Byte/s | 3.762–3.774 | 470–472 | 65,74 % |

Auf dem RF2000 ergibt sich für dieselben G1 und dieselbe Ankunftsphase die folgende Grenze. Eine Zeitangabe misst vom Beginn der Kommentare bis zum ersten Verlust im Softwarepuffer. Zahlen in erfolgreichen Feldern nennen die tatsächlichen X-Schritte/s in diesen 500 ms.

| Solltempo in mm/s | Advance aus | Advance 20 ms |
|---:|---:|---:|
| 30 | 3.774 | 3.762 |
| 32 | 3.906 | 3.906 |
| 34 | 3.908 | 3.908 |
| 36 | 4.230 | Verlust nach 87,122 ms |
| 38 | Verlust nach 87,842 ms | Verlust nach 85,522 ms |
| 40 | Verlust nach 87,493 ms | Verlust nach 86,945 ms |
| 50 | Verlust nach 73,872 ms | Verlust nach 65,331 ms |
| 60 | Verlust nach 12,722 ms | Verlust nach 11,490 ms |
| 75 | Verlust nach 12,722 ms | Verlust nach 11,162 ms |

In allen elf Gegenfällen liest der USART jedes bis dahin eingetroffene Byte ohne FE, DOR oder UPE. Beim nächsten Eintrag erreicht der Kopf den Lesezeiger. Die Firmware setzt [das Verlustbit im Empfangsinterrupt](https://github.com/Nibbels/Repetier-Firmware/blob/33548cc5aaf08be3882e8217510e077a3ce61707/Repetier/UsbSerial.cpp#L213) bei PC `0x11c90`. Beim ersten Gegenfall mit Advance sind 1.743 Kommentarbytes aus UDR gelesen, 1.615 von der Hauptschleife verbraucht, 127 im Ring und eines verworfen. Die Aufzeichnung endet bei diesem Schreibzugriff. Die anschließende Wiederherstellung ist hier offen.

**G1-Durchsatz.** Der eigene Versuch mit 64 kurzen G1 zu je 8 X und 2 E bei 40 mm/s enthält 1.152 binäre Bytes. Vom ersten Sendebeginn bis zum letzten vom Host empfangenen ACK erreicht er 3.515 bis 3.808 Byte/s, bis zum Ende der letzten Befehlsausführung 3.491 bis 3.782 Byte/s. Für 20.000 Byte/s stünden insgesamt 921.600 CPU-Takte zur Verfügung. Schon die G1-Ausführung innerhalb des ACK-Fensters beansprucht exklusiv 1.843.096 bis 1.882.948 Takte. Das erklärt, warum die erfolgreiche Kommentarübertragung keine Zusage für 20.000 Byte/s kurzer G1 erlaubt.

## 3. Schrittfrequenz und Zeitreserve

Auf dem RF2000 mit Advance beginnt die erste G1-Übertragung nach 65.536 Takten zuzüglich 0, 640, 4.096 oder 16.000 Takten. Die Strecke bleibt bei sechs Mal 512 X und 64 E. Die zusätzliche Kommentarlast entfällt. Raten und Restzeiten in dieser Tabelle beziehen sich ausschließlich auf die regulär beendeten Läufe. Die X-Rate in der Mitte ergibt sich aus der Zeit zwischen dem ersten und dritten Quartil der X-Flanken. Die Gesamtrate reicht von der ersten Aktivierung bis zum späteren Zeitpunkt aus letzter Freigabe des Segments und letzter fallender E-Flanke.

| Solltempo in mm/s | Regulär beendet | X geplant, Spitze | X-Schritte/s Mitte | X-Schritte/s gesamt | Kleinster Timer5-Abstand |
|---:|---:|---:|---:|---:|---:|
| 75 | 4/4 | 11.428 | 7.682–7.685 | 6.804–6.812 | 91,136 ms |
| 100 | 4/4 | 15.238 | 8.150–8.152 | 6.982–6.987 | 12,592 ms |
| 125 | 4/4 | 19.047 | 8.109 | 6.851–6.852 | 5,332 ms |
| 150 | 2/4 | 22.857 | 7.700 | 6.698 | 1,444 ms |

Gemessen wird bis zum Schreiben der neuen Timer5-Frist relativ zur vorherigen Frist abzüglich vier Timer-Ticks. Mehr Solltempo oberhalb von 100 mm/s bringt hier weniger X-Schritte/s. Bei 75 mm/s enden auch die übrigen sieben Board- und Advance-Kombinationen in der Grundphase regulär. Die höchste Interruptbelegung eines gleitenden 10-ms-Fensters liegt dort einschließlich RF2000 bei 95,78 %. Bei 150 mm/s steigt sie in den abgeschlossenen Läufen auf 98,45 %. Das sind beobachtete Lastspitzen. Aus der freien Zeit folgt keine garantierte Ausführungszeit für einen weiteren Dienst.

### Der Abschaltpfad auf dem RF2000

Bei 0 und 640 Takten Versatz zeigt sich derselbe Ablauf. Bei 4.096 und 16.000 Takten Versatz beendet die Firmware die Strecke. Der Lauf ohne Advance in der Grundphase endet ebenfalls regulär, hat aber nur 8,13 ms Timer5-Abstand.

| Zeitpunkt ab Messbeginn | Beobachtung |
|---:|---|
| 103,598 ms | Letzte vollständige Watchdog-Bedienung. Timer5 hat die Vergleichsmarke 18.974. |
| 252,822 ms | Zweite Heizfreigabe auf 255. Die laufende Temperaturbearbeitung ist noch nicht abgeschlossen. |
| 303,584 ms | Timer5 erreicht die Fortschrittsfrist. Das Vergleichsflag bleibt gesetzt. |
| 334,608 ms | Vektor 22, Heizerausgang X4 fällt bei Takt 5.353.721. Fehlerbit gesetzt und Anforderung null. Die eigenständige Timer3-Frist hat noch 7.387 Ticks bzw. 118,192 ms. |

In dem 200-ms-Intervall vor der Timer5-Marke entfallen von 3.200.000 Takten 2.991.409 auf Timer1 einschließlich verschachtelter Interrupts. Für die Hauptschleife bleiben 182.319 Takte oder 5,70 %. Beim Abschalten ist `Extruder::manageTemperatures()` noch aktiv. Von den sechs G1 sind drei beendet, 1.695 X-Flanken ausgegeben. Die [vollständige Temperaturbearbeitung](https://github.com/Nibbels/Repetier-Firmware/blob/33548cc5aaf08be3882e8217510e077a3ce61707/Repetier/HAL.cpp#L975) ist Voraussetzung für die nächste Watchdog-Bedienung. Die [PWM-Prüfung](https://github.com/Nibbels/Repetier-Firmware/blob/33548cc5aaf08be3882e8217510e077a3ce61707/Repetier/HAL.cpp#L1166) löst den [Abschaltpfad](https://github.com/Nibbels/Repetier-Firmware/blob/33548cc5aaf08be3882e8217510e077a3ce61707/Repetier/HAL.cpp#L888) aus. Die Aufzeichnung endet bei Takt 5.353.740 unmittelbar vor dem vom Modell nicht unterstützten Schreiben von null nach TIMSK3 bei PC `0x23860`. Neustart und weiteres Bewegungsverhalten nach dieser Stelle bleiben offen.

### Ressourcen in den 75 abgeschlossenen Läufen

Die Zeiten sind CPU-Takte bei 16 MHz. Die Maxima und Minima können aus verschiedenen Läufen stammen. Bei UART zählt die kleinste Zeit zwischen dem UDR-Leseende eines Bytes und der Fertigstellung des übernächsten Bytes. Die Stackwerte umfassen den 16-Byte-Rahmen der Hauptschleife ab RAMEND und berücksichtigen abgeschlossene SP-Schreibvorgänge.

| Board | Läufe | Stack in Byte | I-Bit aus | Überlauf bis Quittung | PWM bis Neuprogrammierung | UART-Reserve |
|---|---:|---:|---:|---:|---:|---:|
| RF1000 | 14 | 419 | 627 | 1.185 | 755 | 190 |
| RF2000 | 33 | 439 | 627 | 1.194 | 978 | 241 |
| RF2000v2 | 14 | 448 | 627 | 1.192 | 951 | 331 |
| RF2000-X44 | 14 | 429 | 631 | 1.286 | 908 | 304 |

## Nachweis und nächster Arbeitsschritt

Die Firmware stammt aus [33548cc5](https://github.com/Nibbels/Repetier-Firmware/commit/33548cc5aaf08be3882e8217510e077a3ce61707), [Canonical 2880](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49153438908), [Artefakt 16694282269](https://github.com/Nibbels/Repetier-Firmware/actions/runs/49153438908/artifacts/16694282269). ZIP-SHA-256 `1b727d499c909e92a7405ba52eb4e2361d20a32eddf8520e45b6a10d044b1153`. Die [vier ELF-Prüfsummen](Task0032-xe-ratios.md) gelten weiter. Der [isolierte Prüfstand](https://github.com/Nibbels/Repetier-Firmware/tree/6148f4f235775a319fc33d11f32451efaa70db97/tools/task0032) enthält die Quellen und keine Nutzdaten. Der Einstieg `g1_combined_matrix.py` erwartet POSIX, Python ab 3.10 mit aktiven Assertions, das unveränderte ZIP als `--archive` und ein Verzeichnis außerhalb des Checkouts als `--work`. Mit `--verify-only` liest er vorhandene Läufe erneut. Der Prüfer erwartet die dokumentierten Fehler auf genau diesen Images. Ein erfolgreicher Prüfprozess bedeutet, dass auch die Gegenfälle reproduziert wurden.

Die Simulation beginnt warm und referenziert mit drei vorbereiteten X-Fahrten zu je 48 Schritten, 2.000 Schritten/s Spitze, vier offenen LCD-Zeilen, DMS über TWI und festgelegten Timerphasen. Nur Hotend 0 fordert Heizleistung an. Das Modell liefert einen festen ADC-Eingang, einen gültigen Abgleich und ein Ziel von 200 °C. Es gibt keine physische Erwärmung. Die 75 regulären Läufe umfassen 559 abgeschlossene Temperaturdurchläufe. Bei kurzen G1 und reinem E liegt die Beobachtungsgrenze bei 644 ms, damit der bei 640 ms anstehende Kompensationstakt abgearbeitet werden kann. Die 14 vorhandenen G1- und USART-Testprogramme bestehen. Sieben Wiederholungen aus frisch entpacktem ZIP stimmen in allen Messwerten überein. Bei einem Vergleich unterscheidet sich ausschließlich die JSON-Darstellung von 30 und 30,0.

**Folgeprüfung.** Die [Timer1-Untersuchung](Task0032-timer1-service.md) wiederholt die vier Startphasen bei 75 bis 150 mm/s und erweitert den Vergleich um acht Phasen, engere RX-Stufen und erzwungene Stillstände. Die Schutzfristen und die Bedingungen für die Watchdog-Bedienung bleiben erhalten. Der [offene Teil von 0032](Task0032.md) umfasst weiterhin längere Last, weitere Phasen, mehrere gleichzeitig beheizte Kanäle, reale Hostlast und globale Zeit- und Stackgrenzen. Keine Hardware- oder Releasefreigabe.

