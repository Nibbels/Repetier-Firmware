# Solo X44 · ADC zwischen PWM, Bewegung und UART

**Bei laufender Queue kann jede COMPB-Ausführung einen fertigen Messwert vorfinden, auch wenn ein bereits begonnener RX- oder TX-Dienst den Eintritt verzögert.** Für das [unveränderte Programm #2995](solo_m400_timing.md) beträgt die garantierte Reserve unter den folgenden Bedingungen 48 CPU-Takte. Die Rechnung umfasst beliebig viele aufeinanderfolgende Ereignisse im betrachteten Betrieb.

## Bedingungen und Ergebnis

Es gelten das [laufende Timer0-Raster](solo_timer_carry.md), die dortigen Zugriffs- und Besitzbedingungen, E-Intervall 36 ohne geerbten Rest, Richtungswartezeit 40 und reguläre Timer1-Eintritte. Keine Sperre, Abschaltung oder neue E-Freigabe im Vordergrund während der Wartezeit von COMPB. Eine E-Freigabe **in Timer1** ist zugelassen. Bei den [geprüften Entscheidungen](solo_tx_phase.md#zwei-fälle-mit-nachschub) in einem bereits laufenden Timer1 sind Direktfahrt und Stoppbremsung aus, die Queue freigegeben und am Test bei 0xebf0 gefüllt. Es gibt keine Annahme zur Zahl eingehender UART-Bytes für die ADC-Rechnung.

Der Abschnitt beginnt mit freiem COMPB, warmem ADC, fertiger erster Probe und bekanntem Zählerstand. Seit dem normalen PWM-Start muss die Zahl der erfolgreichen Proben modulo 32 der Zahl der B-Dienste modulo 32 entsprechen. Die [Bedingungen für PWM und Timer3](solo_tx_grid.md) gelten einschließlich freier Tasten, X24 aus und höchstens einer Synchronisierung beim ersten Test ohne Wiederholung. Die COMPB-Frist allein garantiert diese Startbedingungen nicht.

Die Tabelle begrenzt die **gesamte Vordergrundarbeit nach Rückkehr eines alten Timer1** bis zur Auswahl von B. Ohne einen solchen Rückweg darf sie 1.006 Takte betragen. Alle Zeitangaben sind CPU-Takte.

| Nominales Z | Vordergrund nach Timer1 | Abgedeckte Rückkehradressen | Ab B-Flag bis Ende B | Reserve bis zur nächsten ADC-Abfrage |
|---|---:|---:|---:|---:|
| beliebig | 129 | 84.428 | 2.481 | 48 |
| beliebig | 176 | 84.449 | 2.528 | 1 |
| kein nominaler Z-Schritt | 325 | 84.468 | 2.481 | 48 |
| kein nominaler Z-Schritt | 372 | 84.479 | 2.528 | 1 |

Bei ausgeschlossenen nominalen Z-Schritten bleiben Mesh-Korrekturen möglich. Ein weiterer Takt über 176 bzw. 372 lässt die untere Reserve auf null sinken. Das ist die Grenze dieser Abschätzung.

## Warum der nächste Wert bereit ist

Der [Prüfer](solo_adc_grid.py) berechnet für jeden Anschnitt ab der ersten Timer1-Öffnung die Eigenzeit bis zur nächsten garantierten Auswahl oder bis RETI. Wie in der [TX-Rechnung](solo_tx_phase.md) werden nur die geprüften Pfadabhängigkeiten verwendet. Der beim Anschnitt laufende oder nach RETI fortgesetzte Befehl zählt vollständig. Die folgenden Grenzen gelten bei null, einer und zwei weiteren verdrängten Öffnungen.

- Bleibt Timer1 aktiv, sind es 1.127, 1.138 und 1.140 Takte.
- Bis RETI sind es 676, 877 und 878 Takte. Ohne nominalen Z-Schritt sind es 676, 681 und 683. **Kein solcher Rückweg erreicht den Freigabeschreibzugriff bei 0x2ee72.**

Bei wartendem B kann nur COMPA als weiterer Dienst innerhalb von Timer1 gewinnen. Bis zum ersten möglichen dritten A müssten zwei neue Freigaben mit einem A dazwischen erfolgt sein. Der Prüfer verfolgt alle 19 Kontexte der Freigabe über bis zu zwei garantierte Öffnungen. Eine zweite Schreibstelle kann nur ohne zwischenzeitlich gesetztes I erreicht werden. Damit kann keine dieser Folgen drei A ermöglichen. Bei einer Rückkehr bis RETI reicht sogar ein A. Ein neuer Timer1 erreicht die drei ersten Öffnungen in höchstens 404 Takten und kann sie bei wartendem B nicht vollständig passieren. Das gilt auch bei einem am Schnitt noch vor der ersten Öffnung laufenden Timer1. Zwischen den Öffnungen gibt es keine Freigabe.

In allen Fällen wird ein laufender niedriger priorisierter Dienst mit 111 Takten belastet. Für A zählen je 236 Takte einschließlich eines möglichen Anschnitts. Bleibt der alte Timer1 aktiv, genügen 111 + 1.140 + 472 = 1.723 Takte. Bei seiner Rückkehr genügen 111 + 877 + 236 + Vordergrund + 404, ohne nominalen Z-Schritt mit 681 statt 877. Ohne alten Timer1 reichen 111 + 236 + 1.006 + 404 = 1.757. Somit wird B spätestens nach 1.804 Takten ausgewählt. Auch mit einem um 236 Takte früher angeschnittenen A liegt die Summe unter dem Mindestabstand 2.470 für ein weiteres autonomes A. Die Rechnung gilt bis zum ersten denkbaren Verstoß gegen diese Schranke.

Der [Vordergrundprüfer](solo_adc_foreground.py) rechnet auf 107.545 Zuständen einschließlich der EEPROM-Zuschläge und aller gesperrten Aufrufe. Ab Rückkehr zählen der fortgesetzte Befehl und höchstens ein weiterer nach A. Die gesperrten Abschnitte dazwischen und danach zählen vollständig. Ein Zuschlag von 65.536 pro E-Freigabe schließt auch einen ersten solchen Besuch auf dem Weg aus. Für jede der 84.515 Adressen mit gesetztem I gilt der teuerste zugehörige Kontext. Die Ausgabe nennt sämtliche Restadressen. Der Zähler ist kein Maß für die Häufigkeit im Druck. Ohne alten Timer1 ergeben zwei offene Befehle höchstens 998 Takte ohne den Zuschlag für E. Die 1.006 decken zusätzlich einen angeschnittenen Befehl ab. Auch hier setzt die Rechnung voraus, dass der Vordergrund A in dieser Zeit nicht einschaltet.

Unter den 36 Restadressen bei 372 Takten sind fünf aus der DMS-Bedienung (0x92a8, 0x92aa, 0x93a8, 0x93aa, 0x9dde), zwei aus der Heizfreigabe (0xe436, 0xe438) und zwei aus der Temperaturmessung (0x1f412, 0x1f414). Diese neun sind auch bei regulärem Druck gesondert zu prüfen. Aus den Symbolnamen allein lassen sich die anderen 27 ebenfalls nicht ausschließen.

Eine Veröffentlichung ist nur bei B-Nummer null modulo 32 fällig. Damit entfällt im teuersten B sowohl der Heizrahmenbeginn als auch der Tastenscan. Der volle Preis beträgt höchstens 724 Takte. Für die anderen B gelten je nach PWM-Phase 356, 467 oder 425. Bis RETI genügen also 2.528 Takte, deutlich vor dem nächsten B-Flag. Vom ADC-Neustart bis RETI vergehen [mindestens 72 Takte](solo_steady_timer0.md), die nächste Abfrage liegt frühestens 153 Takte nach dem nächsten Flag. Alle 128 Phasen des warmen Wandlers sind mit 14 × 128 Takten abgedeckt. Im Grenzfall bleiben 4.096 + 153 + 72 − 1.792 − 2.528 = 1 Takt. Damit stimmt die Zuordnung auch beim nächsten B. Eine Veröffentlichung an beliebiger Stelle mit bis zu 835 Takten würde diesen Schluss verhindern.

## Auswirkung auf TX in Timer1

Unter den zusätzlichen [TX/RX-Bedingungen](solo_tx_grid.md) werden pro Rückkehradresse alle 131.072 Phasen des ADC-Zyklus geprüft. Zu jeder der 16.384 Überlaufphasen gehören acht mögliche Stellungen des ADC-Zählers im ausgerichteten Raster. Allenfalls eine davon trägt die Veröffentlichung. Die beiden bisherigen Reihenfolgenrechnungen werden mit dem jeweiligen B-Preis erneut verglichen. Bei den 197 gesondert untersuchten Adressen ergeben sich gegenüber der achtfach wiederholten bisherigen Phasenmenge **596.397 zusätzliche abgedeckte Kombinationen** im Fall Z bereit und **559.658** im Fall X-Schritt. Diese Fälle können sich überschneiden. Die Zahl der für alle Phasen bestandenen Adressen bleibt bei 105 bzw. 96 aus 197. Die übrigen 2.464 Adressen je Fall waren schon abgesichert.

Die beiden Prüfungen mit Python ab 3.11, aktiven Assertions und NetworkX 3.4.2 nach den Prüfungen für Timer0, M400 und die Timer0-Kosten der Langfahrt ausführen. Für solo_adc_grid.py gelten die drei Argumente von [solo_tx_grid.py](solo_tx_grid.py). Für solo_adc_foreground.py sind es der saubere Checkout 1b16d032 und das Arduino-Archiv #2995. Keine zusätzliche Simulation oder neue Firmware nötig. Die Belegung aller tatsächlichen Rückkehradressen, andere Startphasen und eine allgemeine RX-Garantie bleiben offen. `releaseProof=False`.
