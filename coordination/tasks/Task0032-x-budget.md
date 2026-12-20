# Task0032 · V1-Nachschub und Zeit bis zur X-Flanke

## Entscheidung

Bei der geprüften V1-Geometrie würde auch eine bis zum Anschlag gefüllte Queue allein die 20.000 B/s nicht ermöglichen. Daraus folgt keine neue Geschwindigkeitsgrenze für den Drucker. Nötig sind eine kürzere Arbeit je Wegstrecke und eine andere zeitliche Aufteilung von Sollintervall und Schritt, bevor H2 geschlossen werden kann. Die [bestehende Phasenregel](Task0032-queue-phase-overhead.md) bleibt aktiv. Dieser Versuch zieht keine Zeit ab.

[Prüfer](../../tools/task0032-x-budget.py) · [Ablauf](../../.github/workflows/task0032-ew-x.yml) · [bisherige Zeitanteile](https://github.com/Nibbels/Repetier-Firmware/blob/2776ff9fa2173a129adfd73756faa02ba337a3c4/coordination/tasks/Task0032-point5.md)

## Kontrollierte Befüllung auf dem Host

Start bei 1.432 X-Schritten, RF2000, Extruder 0, absolute Ziele, normale Standardeinstellungen der Prüfumgebung, keine bewegte Y- oder Z-Achse. Das Skript rekonstruiert die 256 geprüften V1-Rahmen N15 bis N270 mit 19 Bytes je G1. Der Host erhält die dekodierten Zahlen. Bei Erreichen der jeweiligen Grenze wird genau ein Queueplatz freigegeben, dann sofort weiter geplant. Der Grundversuch arbeitet ohne verstrichene Wandzeit. Die reale Nachschubmessung, Timerlatenz, Baudrate und Freigabe über ACK werden dabei nicht simuliert. Der E-Dienst wird zwischen Aufrufen vollständig bedient.

Die mittleren 128 Aufträge N79 bis N206 umfassen 1.219 X-Schritte und 140 nominale E-Schritte. Sechs Wiederholungen teilen sich einen Eintrag mit ihrem Vorgänger. Im Versuch mit voller Queue steht X bei 152,38 Schritten/mm, die Strecke je Befehl beträgt 1/16 mm und der Auftrag F4500 entspricht 75 mm/s. 2.432 Bytes hätten 1.945.600 Takte. Das Skript zählt die jeweils **vor** einer Flanke angeforderten Intervalle einschließlich des Wechsels zum Folgesegment.

| Grenze beim Nachfüllen | Summe der Solltakte | Rechnerische B/s allein aus dem Soll | X in mm/s |
|---:|---:|---:|---:|
| 5 | 19.991.398 | 1.946,44 | 6,403 |
| 10 | 10.869.158 | 3.580,04 | 11,776 |
| 11 | 3.193.082 | 12.186,35 | 40,085 |
| 20 | 2.214.522 | 17.571,29 | 57,798 |
| 24 | 1.990.002 | 19.553,75 | 64,319 |
| 25 | 1.946.272 | 19.993,09 | 65,765 |
| 26 | 1.901.240 | 20.466,64 | 67,322 |
| 32 bis 40 | 1.707.819 | 22.784,62 | 74,947 |

Alle 36 Grenzen von 5 bis 40 werden geprüft. Die Grenze beim Nachfüllen ist um eins größer als der Bestand unmittelbar nach einer Entnahme. Bei 11 erreicht der Bestand damit die Schwelle 10 der Kurzstreckenregel. Ab 26 reicht die Summe allein. Ab 32 ist in diesem Fenster jeder Sollabstand 1.401 Takte.

## Welche Zeit kommt mindestens hinzu?

Auf allen vier gelinkten Programmen von #2947 ergibt der kürzeste Weg ab der ersten ISR-Instruktion im Timer1-Graphen bis vor das Setzen von PF0 im Queue-Zweig mindestens 228 Befehle. Mit einem Takt je Befehl und einem zusätzlichen Takt nur für PUSH, LDS und STS sind es mindestens **318 Takte**. Beide Minima werden unabhängig berechnet. Die direkten und die bewachten Fahrten gehören nicht zu dieser Aussage. Die Prüfung bindet den X-Anschluss 54, den typisierten Queue-Zweig, die tatsächliche Maschineninstruktion, das Archiv und die Bewegungsquellen. Eine künstliche Abkürzung sowie die Unterbewertung von LDS müssen scheitern.

Vorausgesetzt sind die erfolgreiche Verarbeitung sämtlicher G1 ohne Verwerfen, der geprüfte Kontrollfluss, konsistente Register und Zeiger, ein X-Schritt je nominellem Aufruf, die betrachtete ununterbrochene X-Kette und korrekt erhaltene Timerfristen. Der Schrittausführer liest TCNT1 nach der steigenden Flanke und gibt für die Queue das neue Intervall mit dem Anker zurück. Der nächste Aufruf muss die Eintrittsarbeit erneut ausführen. Die Rechnung setzt voraus, dass Weiterführung und Klemmen des Compare-Werts die Sollzeit erhalten oder verlängern. Sie ignoriert die Zeit von der Flanke bis zur Abtastung, den inklusiven CTC-Takt, Interruptaufnahme, konkurrierende Arbeit und die Dauer des eigentlichen SBI. Sie addiert keine vollständige ISR zur Sollzeit.

In der Mitte kosten allein die 1.218 Abstände von der ersten bis zur letzten X-Flanke bei dieser Projektion mindestens 2.093.742 Takte. Ein kurzer Empfang kann der Bewegung vorauseilen. Deshalb ist ein längeres Beispiel nötig.

## Synthetische Verlängerung und Puffer

Dieselben X- und E-Inkremente bis 160 bzw. 10 mm ergeben 2.560 Aufträge. Nur die ersten 256 Rahmen entsprechen dem Serverbeispiel. Die Mittelstrecke der kurzen Spur muss in beiden Durchläufen je Grenze identisch sein. Nach den ersten 64 Aufträgen prüft der Host jede angeforderte Periode gegen 1.401 Takte und jede Obergrenze gegen 11.428 Schritte/s.

Beim Empfang des letzten Bytes lassen wir bei 127 Bytes Gesamtkredit sieben ganze Befehle offen, dazu zwei im FIFO, einen in Bearbeitung und zweimal 40 in der Bewegungsqueue. Auch ohne den Bewegungsanteil der ersten 64 und letzten 90 Aufträge bleiben 2.406 zusammenhängende Bewegungen mit 22.914 X-Schritten. Unter den genannten Annahmen brauchen deren 22.913 Abstände mindestens 39.387.447 Takte. Für alle 48.640 Bytes stehen bei 20.000 B/s nur 38.912.000 Takte zur Verfügung. Selbst mit diesem Puffervorsprung ergibt sich eine Obergrenze von 19.758,58 B/s. Ohne die Eintrittszeit muss diese Rechnung ergebnislos bleiben.

Diese Grenze gilt bei denselben angeforderten Perioden und bei Einhaltung des Kreditmodells. Der Hostlauf liefert keine Garantie für jede dynamische Nachschubgeschichte. Andere Bewegungen, mehr Schritte pro Aufruf, andere Kalibrierung, andere Protokolle oder ein geänderter Anker brauchen eine neue Rechnung. Für die beobachtete viel niedrigere Ist-Rate sind auch die separat gemessenen Vordergrund- und IRQ-Kosten relevant. Weder eine generelle Freigabe zum Vorziehen der nächsten Flanke noch ein Hardwarebefund folgt daraus.

## Zusätzliche Nachschubversuche

Die [Kontrolle auf #2947](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50581852255) verwendet eine stehende Millisekundenuhr. Zwei weitere Reihen verschieben nur die Zeit, die der Planer bei der Veröffentlichung eines Befehls sieht. Der k-te Befehl erhält 1.000 + floor((k−1) · 19.000 / R) Millisekunden. Damit werden auch die Rundung auf ganze Millisekunden und der Filter für die letzten acht Intervalle geprüft. Befüllgrenze und Zeit sind unabhängig vorgegeben. Ein hoher Bestand bei niedriger Rate wird hier künstlich gehalten.

| Grenze beim Nachfüllen | R = 4.000 B/s, Soll in B/s | R = 20.000 B/s, Soll in B/s |
|---:|---:|---:|
| 7 | 3.876,34 | 8.716,12 |
| 15 | 3.999,75 | 14.868,84 |
| 26 | 3.999,75 | 20.017,63 |
| 28 | 4.123,66 | 20.646,00 |
| 33 und 40 | 4.499,04 | 22.502,66 |

Bei langsamem Nachschub reicht die Abweichung in diesen Beispielen von −3,09 bis +12,48 Prozent gegenüber R. Die Beschleunigung bei hoher Füllung baut den Vorrat ab. Alle 72 Zusatzfälle benötigen weiterhin mindestens 1.401 Solltakte je Schritt ab N79. Sämtliche 2.560 X- und E-Segmentsummen stimmen je Grenze mit dem Grundversuch überein. Kurze Abschnitte mit positivem Abweichen von R erteilen keine Erlaubnis, eine physische Grenze zu überschreiten.

## Beobachtung auf dem gelinkten Programm

Die [vier vollständigen V1-Spuren](https://github.com/Nibbels/Repetier-Firmware/actions/runs/50582001803) prüfen zusätzlich die real im Simulator verbrauchten Perioden. Jeweils 1.219 X-Flanken von N79 bis N206. Die Periode gehört zur neuen Flanke und kann vor dem Wechsel der Befehlsnummer vorbereitet worden sein. Das Messfenster reicht von der ersten bis zur letzten steigenden X-Flanke. Die Zahlen sind keine Empfangs- oder ACK-Fenster.

| Board #2947 | Summe der 1.218 Sollabstände | Modellierte Takte zwischen den Flanken | Kleinster und größter Zusatz je Abstand |
|---|---:|---:|---:|
| RF1000 | 8.318.859 | 9.243.529 | 617 bis 2.379 |
| RF2000 | 8.642.685 | 9.576.076 | 617 bis 2.034 |
| RF2000v2 | 8.619.156 | 9.563.619 | 617 bis 2.329 |
| RF2000-X44 | 8.565.338 | 9.490.840 | 617 bis 2.043 |

Schon die angeforderten Abstände entsprechen 90,0 bis 90,3 Prozent der jeweiligen Flankenzeit. Die beobachteten 617 Takte umfassen mehr als den strukturellen Eintritt und dürfen nicht als allgemeines Minimum von der Timeranforderung abgezogen werden.
## Was bedeutet das Beispiel mit 40 Bytes?

Das [historische Rechenbeispiel](https://github.com/Nibbels/Repetier-Firmware/blob/2776ff9fa2173a129adfd73756faa02ba337a3c4/docs/motion-timing.md) setzt für 0,2 mm Sehnen bei 100 mm/s je 40 Bytes an. Dann entsprechen 500 Bewegungen/s rechnerisch 20.000 B/s. Das ist keine Angabe zur Größe eines konkreten binären G1. Der [Zusatzversuch](../../tools/task0032-x-history.py) erzeugt für X, E und F jeweils 800 nummerierte V1- und V2-Rahmen. BinaryFrame prüft Länge und Prüfsumme, auch mit je einem verfälschten Byte. Die tatsächlichen Längen sind 19 und 22 Bytes. Keine Übertragung an einen Drucker.

RF2000, X = i/5, E = i/80, F6000 bei voller Queue. Im Host-Planer benötigen N79 bis N206 genau 3.901 X-Schritte mit je 1.051 angeforderten Takten. Die anfängliche Strecke zum ersten absoluten Ziel liegt außerhalb dieses Fensters. Bei sofortigem Nachschub sowie mit modellierten Abständen für 19, 22 und 40 Bytes bei 20.000 B/s stimmt die Rechnung überein.

| Rahmen | Bytes je Zeile | Sollrate bei 499,518 G1/s | Budget für 800 G1 bei 20.000 B/s |
|---|---:|---:|---:|
| V1 | 19 | 9.490,85 B/s | 12.160.000 Takte |
| V2 | 22 | 10.989,40 B/s | 14.080.000 Takte |
| Früheres Zahlenbeispiel | 40 | 19.980,73 B/s | 25.600.000 Takte |

Die längere Folge endet bei X160. Selbst wenn die ersten 64 und die letzten 90 G1 unberechnet bleiben, enthalten die verbleibenden 646 Bewegungen 19.688 X-Flanken. Die letzten 90 erlauben zwei Befehle im FIFO, einen in Ausführung, 40 doppelt belegte Queueplätze sowie sieben weitere Zeilen für 127 Byte Kredit. Ohne einen einzigen Segmentübergang bleiben 19.042 Innenabstände. Die geforderten 20.013.142 Takte überschreiten bereits beide binären Budgets. Mit unverändertem Anker und der getrennt hergeleiteten Untergrenze von 318 Takten ergeben sich mindestens 26.068.498 Takte, auch über dem hypothetischen 40-Byte-Budget. Dies gilt für diese Befüllung und diesen Weg. Der Vergleich begrenzt die benötigte Datenrate der konkreten Bewegung. Er liefert keine allgemeine Kapazitätsgrenze des Empfängers.
