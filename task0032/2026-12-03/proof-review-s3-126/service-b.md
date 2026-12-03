# Task0032 — B: gemeinsame Bedienung, Antwortzeiten und Rückstände

Stand: 2026-12-03. Ausschließlich qualifizierte Referenz `7c4f5c6064f1130f30f4ba297d42db8ba93c0558`, Baum `63418c2d9c588787136836ba95deae896c4419d0`; Canonical #1836, Native #272 Versuch 2, Supplemental #792. Das qualifizierte S3.125-Archiv liegt unter Commit `10ba11b04485bff6089f9d6142f5b575414e5687`. Keine Produktionsänderung, kein Push, keine Auswahl von Rate, Gruppengröße oder mechanischer Toleranz.

## Abgeschlossenes Teilresultat

Die bereits im selben A73-Befund enthaltene, bedingte Timer3-Verfeinerung lässt sich in den bestehenden E-Antwortzeit- und Servicebeweis einsetzen. Dazu wird ausschließlich der durchgängig gesperrte Vordergrundabschnitt verkürzt. Die Kosten des laufenden Timer1-Abschnitts, des folgenden Timer1-Zulassungspunkts, eines mitgebrachten anderen Interrupts und der wiederaufgenommenen Befehle bleiben addiert. Die ursprünglichen CI-Objekte, P0-Felder und Board-Ergebnisse bleiben unverändert in den Rohdaten erhalten.

| Board | bisheriger FG-Abschnitt | bedingt verfeinerter FG-Abschnitt | bisher pending → Auswahl | verfeinert pending → Auswahl | Gewinn |
|---|---:|---:|---:|---:|---:|
| RF1000 | 924 | 778 | 5.243 | 5.097 | 146 |
| RF2000 | 1.197 | 974 | 5.804 | 5.581 | 223 |
| RF2000v2 | 1.197 | 974 | 5.804 | 5.581 | 223 |
| RF2000-X44 | 998 | 826 | 5.380 | 5.208 | 172 |

Alle Tabellenwerte sind nominale 16-MHz-CPU-Takte. Die Antwort beginnt beim bereits sichtbaren, durchgängig freigegebenen E-Compare-Flag und endet bei der Auswahl des Interrupts. Dessen eigener Eintritt und Rumpf gehören zur anschließenden Ausführung, nicht nochmals zur Antwortzeit.

Dies schließt eine Kompositionslücke im vorhandenen bedingten Nachweis. Es qualifiziert keine allgemeine Arbeitslast. Insbesondere entsteht dadurch weder eine Untergrenze der Vordergrundfertigstellungen noch ein UART-Deadlinebeweis.

## Warum die Verfeinerung gilt

`tools/task0034/foreground-irq-masks.py::snapshot_wrap_cover` untersucht den vollständig gesperrten Timer3-Snapshot. Das anfängliche Sticky-Flag darf beliebig gesetzt sein. Während eines einzelnen Snapshots tritt höchstens ein neuer Timerüberlauf auf: Schon dessen unverfeinerte Laufzeit beträgt lediglich 479/710/710/557 CPU-Takte und bleibt damit unter einer vollständigen 16-Bit-Periode selbst bei Taktteilung 1. Der tatsächlich laufende Timer3 und die bereits geprüfte Registereigentümerschaft sind ausdrückliche Voraussetzungen.

Die Analyse verifiziert den einzigen maßgeblichen W1C-Zugriff, dessen Bitwert und Dominanz, die Flagtests sowie das Fehlen anderer Timer3-Uhr-/Zählerzugriffe innerhalb des gesperrten Kontexts. Sie berücksichtigt den möglichen neuen Überlauf auf beiden Seiten des Löschens. Danach werden sämtliche geschlossenen Aufrufer von unten nach oben neu bewertet und das Maximum aller Vordergrundmasken neu gebildet. Es wird also kein zufällig günstiger Helferpfad von einer unzusammenhängenden Gesamtzahl abgezogen.

Der geprüfte Quellspanne-Hash ist `b52e502385bd078633a270fb62397a404c5ca4587df3106f516372cdb6271683`, von `synchronizeHeaterSamples` bis vor `heaterAgeLive` in `Repetier/HAL.cpp`. Der neue B-Schritt übernimmt genau `conditionalContinuousForegroundCycles` aus diesem bereits qualifizierten Ergebnis. Er ergänzt dessen Voraussetzung „gültige Objekte, nichtterminaler Betrieb mit laufendem Timer3“ ausdrücklich zum bisherigen E-Nachweis.

Der Reproducer ruft die bestehenden Funktionen `advance_service.pending_admission_upper`, `joint-chain-window.eligible_epoch_window` und `e-service-admission.affine_busy_contract` auf. Er führt kein zweites CPU- oder Timer-Modell ein. Alle verwendeten Quellbytes, sechs Originalberichte und vier ELF-Bindungen werden vorher gegen das qualifizierte Material geprüft.

## E-Service: konkrete Untergrenze und genaue Reichweite

Für ein stabil kalibriertes Intervall `i` mit `k = ceil(i/254)`, E-Eigenkosten `C` und verfeinerter Antwortgrenze `R` bleibt im bestehenden gemeinsamen Fensterdiagnostikum zusätzlich die konservative Reserve von 64 Takten je Auswahl erhalten. Sie wird hier nicht entfernt, obwohl die Timerchronologie den Übergang von Gleichheit zu sichtbarem Flag bereits separat bezahlt.

Damit gelten:

```
effective = C + R + 64
block     = k * effective + 64 * (i + 2*k)
alignment = effective + 64 * 42
```

Ein ausdrücklich möglicher Richtungsabgleich plus der anfängliche Randabgleich werden bezahlt. Für jedes positive ganzzahlige Fenster `W` innerhalb eines durchgängig bewaffneten, bedienbaren Intervalls mit festem Vorzeichen liefert die bestehende Inversion:

```
completed_pulses >= max(0, ceil((W - 2*alignment) / block) - 2)
```

Die beiden vollständigen zusätzlichen Pulsblöcke decken beide angeschnittenen Fensterränder. Eine schwächere, leicht komponierbare reelle Kurve lautet `beta(W) = max(0, (W-L)/block)` mit `L = 2*alignment + 2*block`.

| Board | explizites Intervall `i` | Eigenkosten `C` | `block` | `L` | bisherige Untergrenze in 160.000 Takten | neue Untergrenze |
|---|---:|---:|---:|---:|---:|---:|
| RF1000 | 36 | 265 | 7.858 | 31.944 | 16 | 17 |
| RF2000 | 36 | 283 | 8.360 | 33.952 | 15 | 16 |
| RF2000v2 | 40 | 283 | 8.616 | 34.464 | 15 | 15 |
| RF2000-X44 | 36 | 262 | 7.966 | 32.376 | 16 | 17 |

160.000 Takte entsprechen 10 ms. Die Intervalle 36/40 sind dieselben ausdrücklich angegebenen Kalibrierungsbeispiele wie im ursprünglichen Bericht. Sie begrenzen weder alle zulässigen Laufzeiteinstellungen noch alle kalibrierten Geräte. Für andere stabile, gültige Intervalle ist dieselbe allgemeine Formel mit deren tatsächlichem `i` anzuwenden. Aus einem EEPROM-Grenzwert wird hier kein universeller Laufzeitgrenzwert abgeleitet.

In den gemeinsamen kurzen Beispielfenstern 640, 4.096, 16.383 und 16.384 bleibt die konservative vollständige Pulsuntergrenze bei null. Das bedeutet fehlende positive Garantie dieser Kurve in einem so kurzen Fenster; es behauptet keinen tatsächlich ausgefallenen Puls. Die separate `advance-service`-Tabelle mit lediglich einem anfänglichen Abgleich ist in den Rohdaten ebenfalls exakt reproduziert und wird nicht mit der obigen Tabelle vermischt.

Die Fensteranalyse begrenzt nur Maskierung **während E sichtbar pending ist**. Ihr Feld `foregroundAllWindowMaskUpperCycles` bleibt unbekannt; `foregroundDemandUpperCycles` ebenso. Auch mit der Verfeinerung erreicht die allgemeine verfügbarkeitsbasierte Konkurrenzsumme im 10-ms-Beispiel weiterhin das gesamte Fenster. Der positive Dienst kommt hier aus dem unabhängigen Antwortzeitbeweis. Es wurde keine unbekannte Konkurrenz zu freier Rechenzeit erklärt.

Die Voraussetzungen bleiben wesentlich: nur geprüfte IRQ-Eigentümer; Timer1 als einziger höherpriorer und selbstgesperrter Handler; normaler Timer1-Zulassungspfad; gültige Objekte und laufende Uhren; kontinuierlich sichtbares/freigegebenes E-Flag; durchgängig bedienbare Schuld; stabiles Intervall; keine Abschaltung, Zurücksetzung oder hemmende Lebenszyklusänderung. Bei wechselnden Richtungen sind deren Abgleichereignisse zusätzlich unabhängig zu begrenzen. Ein absichtlich gehaltenes Advance-Einzelereignis mit falscher Richtung kann außerhalb Drain unendlich lange unbedienbar bleiben. Dafür gibt diese Kurve keine endliche Wandzeitgarantie.

## Verbindung zu A ohne Zirkelschluss

A bestätigt die getrennte Eingabe: geometrische nominale Publikationen, pro Vorzeichenlauf berechnete ECMP-Beiträge, Änderungen des Advance-Leads, atomare Publikationszahlen, Richtungswechsel, Randstores und Lebenszyklusereignisse. Globale Zeitraten werden weiterhin nicht geliefert, sofern keine unabhängigen Planner-/Profilvoraussetzungen vorliegen. Der neue A-Kapazitätsbeweis für `Q=P-L` verwendet überhaupt keine E-Serviceannahme. Er kann deshalb eine unabhängige Carry-in-Grenze liefern, ohne diesen B-Beweis als versteckte Voraussetzung zu benutzen.

Falls für **alle** passenden Fenster tatsächlich unabhängig bewiesen ist:

```
absolute_additions(W) <= b + ceil(a*W)
carry <= c
```

und derselbe kontinuierlich bedienbare Bereich die obige Kurve mit `mu=1/block` besitzt, dann ist `a <= mu` eine hinreichende stationäre Bedingung. Mit `sigma=b+c+1` für positive Rate, sonst `sigma=b+c`, folgt aus den vorhandenen exakten rationalen Formeln:

```
eligible_backlog <= floor(sigma + a*L)
service_equivalent_delay <= ceil(L + sigma/mu)
```

Bei veränderlichen Richtungen müssen zusätzlich unabhängige Burst-/Ratenhüllen der Abgleiche in die vorhandene `affine_busy_contract`-Funktion eingehen. Bei Unterbrechungen der Bedienbarkeit muss auch deren Dauer begrenzt sein; andernfalls lässt sich eine solche Verzögerung nicht in tatsächliches Anfragealter übersetzen. Gegensinnige Auslöschung und eine Zuordnung der überlebenden Anfragen müssen ausdrücklich festgelegt werden. `P`, `Q`, absolute Arbeitsmenge und mechanischer Filamentfehler bleiben unterschiedliche Größen.

Kein Zahlenwert für `a`, `b`, `c`, zulässige Positionstoleranz oder zugelassene Gruppenrate wird aus beobachteten Pulsen, diesen Servicezahlen oder einer gerade passenden Ungleichung ausgewählt.

## Gemeinsame Interrupt- und Vordergrundbedienung

Die Trennung der notwendigen Verpflichtungen ist entscheidend:

| Verpflichtung | belastbare vorhandene Komponente | fehlender Abschluss |
|---|---|---|
| E pending → Auswahl | endliche, jetzt bedingt verfeinerte Einzelantwort | allgemeine Lebenszyklus-/Erreichbarkeitsdomäne |
| E-Pulse innerhalb bedienbarer Phase | obige untere Kurve; volle Cooldowns und Ränder | unabhängige allgemeine Ankunfts-/Richtungs-/Lead-Hüllen und tatsächliches Anfragealter |
| PWM-Rearm | vorhandener `pending_deadline_cover`, Zielgrenze 4.031 Takte ab sichtbarem Flag | vollständige passende Motion-/E- und FG-Hülle; unabhängige Startup-/Rearmprämissen |
| Timer0-Überlauf → Quittierung | vorhandener separater Deckungsansatz für höchstens 16.383 Takte | gemeinsamer vollständiger Busy-Window-Beweis; keine Gleichsetzung mit mittlerer CPU-Last |
| UART RX → Lesen des markierten Bytes | Hardware-FIFO-Modell und gelinkter tatsächlicher Leseprefix | Ereignisbrücke zum sichtbaren RXC, Anfangsbelegung, alle höheren IRQ-/Maskenfälle |
| Vordergrund-Ausführung | Summation ausschließlich eigener IRQ-Kosten möglich | vollständige unabhängige Invocation-/Arbeitsklassenhüllen aller IRQs |
| Parser, DMS, Thermal, Watchdog | reale kooperative Aufrufe und Fortschrittsregeln im Quellcode | obere Kosten der jeweils davor liegenden FG-Arbeit und untere Fertigstellungshülle jedes Dienstes |

Für eine untere Grenze **irgendeiner** Vordergrundausführung könnte man bei vollständig belegter exklusiver IRQ-Arbeit `I(W)` zunächst `max(0,W-I(W))` verwenden, sofern auch Eintritt, Randhandler, sämtliche IRQ-Eigentümer und sonstige Nicht-FG-Zeit enthalten sind. Das ist noch keine untere Grenze für Parser-, DMS- oder Thermal-Fertigstellungen: deren Reihenfolge, Datenabhängigkeiten und eigene Kosten fehlen darin. Insbesondere darf eine Obergrenze eines einzelnen FG-CLI-Abschnitts nicht als obere Zeit bis zum nächsten gesamten FG-Durchlauf verwendet werden.

`advance_arrival.window_service_budget` liefert bereits getrennte, quellseitig begründete **obere** E-Invocationhüllen aus Potential, Mutationen und frischer Timerarmierung. Diese können bei einer vollständigen unabhängig gelieferten Mutation-/Kalibrierungshülle in die IRQ-Eigenkostensumme eingehen. Die hier bewiesene **untere** Pulsbedienung darf diese Eingabehülle nicht ersetzen.

DMS/TWI ist in dieser Konfiguration Vordergrundarbeit. `StrainGauge::service` und `TwiTransfer` können deshalb trotz endlicher einzelner Schritte ohne zugesicherte Aufrufhäufigkeit keine abgeschlossene Wandzeitgarantie liefern. PWM betreut ADC und Periodikflags; deren Publikation garantiert noch keine Thermal-Verarbeitung. Die Watchdog-Fortschrittserlaubnis wird an einen abgeschlossenen echten Thermal-Schritt gebunden, nicht bloß an irgendeinen Schleifendurchlauf.

## UART-Rückstand und Sättigung

Die Hardware-Empfangspuffer und der Software-Ring benötigen getrennte Erhaltungsbedingungen. Bei Empfangsereignissen gewinnt in der konservativen Zählung ein gleichzeitig eintreffendes Byte vor einer später wirksam werdenden Entnahme.

Für den Hardware-Puffer mit zwei Plätzen muss die Belegung vor jedem neuen vollständigen Byte höchstens eins sein. Äquivalent dürfen Anfangsbelegung plus empfangene Bytes minus rechtzeitig gelesene Bytes nie die Kapazität überschreiten. Der bekannte Satz „jedes Byte vor dem übernächsten lesen“ gilt aus leerem Anfangszustand mit Mindestabstand 640 und ohne zusätzliche Ankunftsjitter nur unter einer strikten Antwort `<1280`. Er ersetzt weder die Anfangsbelegung noch die Ereignisbrücke. Der im vorhandenen Diagnostikum pauschal reservierte Timer-Tick ist kein eigenständiger Nachweis dieser UART-Hardwarebrücke.

Der Software-Ring hat 128 Speicherplätze, davon 127 nutzbar. Vor einem Verlust gilt separat:

```
q(t) = q(t0) + successful_RX_publications - foreground_tail_retirements
0 <= q(t) <= 127
```

Ohne FG-Entnahme löst die 128. RX-Publikation aus einem leeren Ring zwingend den vorhandenen Softwareverlustpfad aus. 128 volle Drahtframes umfassen vom ersten bis zum letzten Abschluss 81.280 Takte beziehungsweise 5,08 ms. Das ist ein Erhaltungs-/Kapazitätsbeispiel unter rechtzeitiger Hardwareentnahme, kein universeller zulässiger Abstand zwischen beliebigen FG-Besuchen: Hardware-Carry-in kann Ringpublikationen bündeln; anfängliche Ringbelegung verkleinert den Spielraum; und ein Besuch muss überhaupt passende Bytes entnehmen dürfen. Die Zielgröße 20.000 RX-Bytes/s schließt volle 25.000-Bytes/s-Bursts nicht aus.

`readFrame` verarbeitet höchstens 127 Bytes und höchstens einen fertigen Frame pro Besuch. Das ist eine Obergrenze der Arbeit, keine garantierte Entnahmemenge. ACK-Pending, Recovery, belegte Befehlsplätze, Command-Ausführung sowie Periodik/UI beeinflussen den nächsten erlaubten Besuch. Deshalb sind sowohl die FIFO- als auch die Ring-Verpflichtung bei allgemeiner gemeinsamer Last offen.

Der TX-Ring hat 63 nutzbare Plätze. `tryWriteSpan` veröffentlicht ein vollständiges vorbereitetes Stück atomar oder gar nicht; der einzige ISR-Verbraucher kann einen erfolgreichen Platzvorbehalt nur verbessern. Das belegt Integrität, jedoch keine Frist bis zur nächsten ausreichenden Freigabe. Die 16-Bit-Fortschrittskennung `transmitRetired` benötigt einen unabhängig garantierten Pollabstand unter dem dokumentierten konservativen Wrap-Horizont von 2,62 s. Die nominellen 2.000-ms-Regeln in `ResendPolicy` sind bei gesundem Zeitgeber und regelmäßigen Aufrufen sinnvoll; sie sind für sich allein keine Wandzeitgrenze bis zur terminalen Reaktion.

## Fehler- und Terminalfälle

`UsbSerial::receiveInterrupt` liest Status vor Daten. Hardwarefehler oder ein voller Ring setzen ein Sticky-Verlustmerkmal; nachfolgende Bytes bleiben unter Quarantäne. Die gesonderte Recovery-Übergabe und nachfolgende Parserprüfung bestimmen, wann Befehle erneut zugelassen werden. Der gesunde ACK-only-Kostenansatz gilt nicht automatisch für zusätzliche Fehlertexte, Statusmeldungen oder Wiederholungsverkehr.

Die gewöhnliche volle TX-Schreibschleife besitzt einen endlichen Zählvorrat und setzt bei Ausbleiben des Fortschritts `blockingTxFailed`; `flush` besitzt ebenfalls einen endlichen Zählvorrat. Diese Anzahl ist ohne gemeinsame IRQ-Verfügbarkeit keine eigenständige Wandzeitgrenze. `Commands::commandLoop` und `checkForPeriodicalActions` behandeln Transportfehler und Thermal-Notfall in eigenen Pfaden. Deren abgeschlossene Ausführung bleibt von rechtzeitigem FG-Fortschritt zu unterscheiden.

Die bestehende A73-Lease-Abschaltanalyse bleibt unverändert. Eine unverbrauchte Servicegarantie oder ein gehaltenes E-Einzelereignis wird nicht in eine Heater- oder Watchdog-Ausnahme umgewandelt. Die vorhandenen endlichen Durchläufe bei null angeforderter Heizleistung qualifizieren weder eingeschaltete Heizlast noch alle Fehler-, Sensor-, Versorgungs- und Hardwareereignisse.

## Gegenkontrolle der naheliegenden Abkürzung

C hat die Vermutung widerlegt, man dürfe den laufenden Timer1-Abschnitt und die FG-Maske grundsätzlich durch ihr Maximum ersetzen. Der originale RF2000-Timer1 kehrt nach einem spät im letzten gesperrten Suffix sichtbaren E-Flag zu einem tatsächlichen FG-CLI zurück. Das nach RETI verpflichtend fortgesetzte CLI öffnet eine weitere Maske. Im gerichteten, ausdrücklich initialisierten Modellzustand folgen daher 28 Timer1-Takte und 10 FG-Takte bis zur Auswahl aufeinander.

Referenz: `../counter-c/probe_suffix_cli.py` und `../counter-c/suffix-cli-results.json`. Dieses Zeugenpaar belegt die Nichtausschließlichkeit der beiden Ursachen, nicht die gleichzeitige Erreichbarkeit beider vollständigen Einzelmaxima oder den Startweg des gewählten Zustands. B erhält deshalb die Addition. Cs Phase-1-Zeugen mit höherem Stack-/Antwortmaximum bleiben ebenfalls als endliche Negativkontrollen erhalten; eine endliche beobachtete Höchstzahl wird hier nicht zur globalen Grenze erhoben.

## Reproduktion und Kontrollen

`compose_service.py` benötigt nur Python-Standardbibliothek und ruft die im qualifizierten Quellpaket enthaltene bestehende Arithmetik auf. Zwei Eingabepfade sind möglich:

```
python compose_service.py --source CHECKOUT_7C4F5C60 \
  --package RETAINED_S3_125 --canonical ORIGINAL_CANONICAL_1836_ZIP \
  --out service-composition.json

python compose_service.py --package RETAINED_S3_125 \
  --reference-canonical DURABLE_CANONICAL_1825_SELECTED_ZIP \
  --out service-composition-retained.json
```

Der zweite Pfad verwendet ausschließlich die dauerhaft archivierten Quell-/Berichtsbytes und das bereits dauerhaft archivierte, nachweislich bytegleiche Referenzimage. Er benötigt weder einen aktiven Git-Checkout noch das kurzlebige originale GitHub-Artefakt. Der Manifest-Hash ist fest auf `de296b7bdfcaae6b73b3965d2968f8f2506a8977af1bef6bef04ff2593ecca64` gebunden; die Referenz-ZIP auf `220a47715571555ef60a739347d3573fd8a1635eff36f68c0180f777b52172c0`. Die Zuordnung zu den vier tatsächlichen 7c-ELFs wird geprüft.

Ergebnis beider Wege: 56 bisherige vollständige CI-Unterobjekte exakt reproduziert, 24 zusätzliche benachbarte ganzzahlige Fenster an Pulsuntergrenzen geprüft, drei negative Eingaben verworfen (falscher Quellspanne-Hash, zweite neue Timer3-Umdrehung, ungeschlossener FG-Kontext). Die gesamten Board-/Nachweisobjekte beider Wege stimmen überein. Das ist ein Reproduktions- und Algebraergebnis; es wird nicht als neue Vollsimulation oder Hardwarequalifikation ausgegeben.

## Fehlende Eingaben und kleinster nächster Schritt

Für die **allgemeine** Last fehlen weiterhin unabhängige Endpunktgeometrie und kalibrierte Faktoren; gültige Profil-/Energie- und Publikationsabstände; vollständige vorbereitete Queue samt Refills; Grenzen für Scale-/Ratio-/Gain-Änderungen; Direction-/Lead-Publikationen; Lebenszyklusereignisse sowie vollständiger Anfangszustand. Für die FG-/UART-Seite fehlen passende Kosten und Fertigstellungshüllen von Command-/Parser-/Periodik-/UI-/DMS-/Thermal-Arbeit einschließlich konkurrierender TX-Produzenten. Ereignisbrücken, Anfangsphasen und initiale Hardwarepuffer benötigen dieselbe ausdrückliche Behandlung.

Der kleinste nächste übertragbare Abschluss ist deshalb, dieses einzelne neue bedingte E-Diagnostikum samt Reproducer/Rohdaten zu integrieren und die Quell-/Imagegleichheit zum nächsten qualifizierten Stand zu dokumentieren. Eine weitere Nutzlastanalyse sollte anschließend genau **eine** vollständig aus unabhängigen Planner-Eingaben definierte Arbeitsklasse mit A festlegen und daran entweder die FIFO-/FG-Fertigstellungslücke schließen oder einen gerichteten Gegenfall erhalten. Eine neue Rate lediglich deshalb auszuwählen, weil sie numerisch passt, wäre kein Nachweisabschluss.

## Übertragung auf einen späteren Stand

1. Exakten neuen Quellcommit und seine vollständigen CI-Familien qualifizieren. Das aktuelle gemeinsame Referenzurteil bleibt bis dahin 7c4f5c60.
2. Alle in `sourceSha256` gebundenen Berechnungs- und Firmwarequellen sowie die Timer3-Quellspanne auf Identität oder erneut geprüfte Änderungen kontrollieren.
3. Vier tatsächliche ELF-Identitäten sowie die vollständigen relevanten A73-, IRQ-, Service-, Fenster- und Admission-Objekte vergleichen. Host-/Dokumentänderungen allein ersetzen diesen Imagevergleich nicht.
4. Bei Byte-/Objektgleichheit die Übertragungsbeziehung ausdrücklich festhalten. Bei Änderungen die betroffenen Herkunftsanalysen zuerst neu ausführen.
5. Den Zusatz als separate bedingte Diagnose integrieren; keine alten P0-Felder überschreiben, keine vorigen `releaseProof=false`- oder unbekannten Nachfragefelder zu Erfolg umdeuten.

Die rein lesende Vorprüfung für `54202ab990b8ed54ae1b440774de795df60168f3` zeigt sieben geänderte Host-/Dokumentdateien und keine Änderung der hier gebundenen Quellfiles. Die genaue neue CI-/Imagequalifikation bleibt Root zugeordnet.
