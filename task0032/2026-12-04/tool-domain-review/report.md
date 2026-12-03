# C1: kleinste belastbare Reparatur der E-Konfigurationsgrenze

Stand: 2026-12-03. Reine Analyse und private Gegenproben; keine Produktionsänderung, kein Push, keine neue Rate oder Gruppenwahl. Gemeinsame Referenz ist **7c4f5c6064f1130f30f4ba297d42db8ba93c0558**, Baum `63418c2d9c588787136836ba95deae896c4419d0`, Canonical #1836 / Native #272 Versuch 2 / Supplemental #792. Übertragung auf spätere Stände entscheidet Root.

## Entscheidungsvorschlag

**Nicht einfach die E-Jerk-Anhebung löschen oder auf den Feed begrenzen.** Beide Änderungen verlieren beim bereits akzeptierten C1-Tupel eine bisher mögliche normale E-Direct-Bewegung. Das ist auf allen vier qualifizierten, unveränderten AVR-Images nachgewiesen.

Die kleinste in sich geschlossene Reparatur, die zunächst die bestehende Bewegungsstrategie erhält, hat zwei Bestandteile:

1. `extruder[].maxEJerk` bleibt der **konfigurierte** Wert. Ein ausdrücklich benannter, nur für das aktuelle Tool geltender **abgeleiteter Bewegungs-Jerk** nimmt den bisherigen Mindestwert auf. Die Planner-Verbraucher lesen diesen abgeleiteten Wert; UI und Persistenz lesen/schreiben ausschließlich die Konfiguration. Ein aktiver `float` kostet 4 Byte, keine zusätzlichen 4 Byte je Extruder. Er wird beim vorhandenen `applyCurrentSettings()` berechnet, nicht im ISR oder bei jedem Queue-Junction-Aufruf. Die bisherige Formel und ihre Auswertungsreihenfolge zunächst erhalten; keine algebraische Vereinfachung als beiläufige Änderung.
2. Alle fünf ToolMotion-Menüpfade (Steps, Advance, Acceleration, Feed, Jerk) bilden einen lokalen Vorschlag, prüfen den vollständigen betroffenen gespeicherten Block und veröffentlichen erst nach verifiziertem Commit. Ungültige neue Eingaben werden ohne RAM-Publikation abgelehnt; beschädigte Speicherung, Transportfehler und fehlgeschlagene Publikation bleiben terminal. Die bestehenden Drain-, Reentranz- und Fehlergates bleiben erhalten.

Das ist eine **Konfigurationsreparatur mit ausdrücklich erhaltener Kompatibilitätspolitik**, kein neuer Nachweis dafür, dass die alte Jerk-Formel mechanisch notwendig ist. Eine spätere Änderung, welche die Queue unmittelbar dem konfigurierten Jerk unterstellt oder Direct wirklich aus Ruhe mit langen Perioden startet, ist fachlich sinnvoll prüfbar, aber ein eigener Bewegungsvertrag.

## 1. Was C1 tatsächlich zeigt

C hat mit tatsächlichem Quellcode, geprüftem `Session`-Speicher und tatsächlichem Fehlerowner gezeigt:

- `S=2`, `a=10000`, `f=1`, `j=1` ist ein gültiger gespeicherter Toolblock.
- `Extruder::applyCurrentSettings()` schreibt zunächst S, Feed und Beschleunigung in `Printer`, erhöht danach **das Konfigurationsfeld selbst** auf Jerk 141 und bereitet die physische E-Periode vor.
- Das Feed-Menü berechnet anschließend `constrain(1+1, 141, 60)`. Die untere Prüfung gewinnt; der vorgeschlagene/live Feed wird 141.
- Der vorgeschlagene persistente Block ist ungültig. `Session::patch` schreibt keine EEPROM-Bytes. `accept`/`failSettings` sperrt Bewegung und Ausgänge terminal. Der persistierte Feed bleibt 1.

**Keine Behauptung einer fortgesetzten Bewegung mit 141 mm/s.** Die terminale Abwehr funktioniert. Fehlerhaft sind der Bedeutungswechsel eines Konfigurationsfelds, die daraus folgende verkehrte Menügrenze und die Veröffentlichung vor der geprüften Speicherung.

Quelle: C `../counter-c/review.md`, `../counter-c/runtime-domain-results.json`; Firmware `Extruder.cpp::applyCurrentSettings`, `UiSettings.cpp::changeExtruderSetting`, `EepromZoneRuntime.cpp::{persist,accept,failSettings,storeToolMotion}`. Die neuen privaten Proben reproduzieren C1 ebenfalls.

## 2. Die Direct-Gegenprobe gegen den Ein-Zeilen-Fix

`probe_direct_jerk.py` führt auf den unveränderten tatsächlichen Images die echte Initialisierung, `PrintLine::prepareDirectMove` und anschließend das echte spezialisierte `StepExecutor::armDirectStep` aus. Ein expliziter warmer Zustand wird aus dem bestehenden Initialisierungshelfer erstellt; die vorbereitete Queue wird vor dieser unabhängigen Komponentengegenprobe geleert. Es wird keine physische Bewegung/Heaterfreigabe behauptet und keine STEP-Flanke ausgegeben. Ein Eingriff in das live Jerk-Feld simuliert ausschließlich die zwei vorgeschlagenen Änderungen; **kein Firmware-Byte wird verändert**.

Alle vier Boards liefern identisch:

| Gültiges Tupel / Variante | vMax | vStart / vEnd | Erste Arming-Rückgabe |
|---|---:|---:|---:|
| S2, a10000, f1, j1; aktuelle Anhebung → 141 | 1 | 1 / 1 | 16.000.000 Zyklen |
| Gleiches Tupel; konfigurierter Jerk 1 direkt verwendet | 1 | 0 / 0 | 0, abgelehnt |
| Gleiches Tupel; Anhebung auf Feed 1 gekappt | 1 | 0 / 0 | 0, abgelehnt |
| S2, a10000, f0,75, j0,1; aktuelle Anhebung | 1 | 1 / 1 | 16.000.000 Zyklen |
| Gleiches zweites Tupel; keine Anhebung / Feed-Cap | 1 | 0 / 0 | 0, abgelehnt |

Die physische Periode beim ersten Tupel ist 125001 Timer0-Ticks; der daraus abgeleitete E-Achsenfeed ist `0.9999920129776001`. Direct behält in `fullSpeed` diese kontinuierliche Größe, während `vMax` bereits auf 1 Schritt/s quantisiert ist. `prepareStepProfile` quantisiert den konfigurierten halben Jerk deshalb zu Null.

Mit altem Grenzwert sind beide Energieränder 1 und der Plateauzeitraum 16 Millionen Zyklen. Mit Nullstart ergibt sich der Nenner 1 und damit `ceil(32000000/1)`: **32 Millionen Zyklen**, mehr als die unveränderte `0xffffff`-Grenze in `armDirectStep`. Die Routine gibt Null zurück. Im echten Startup ruft `performDirectMove` bei Null `finishMove` auf; die Bewegung läuft nicht als zuvor vorbereiteter Direct-Pfad an.

Ein zusätzlicher höherer Feed (`f25,j12`, weiterhin S2/a10000) ist eine positive Kontrolle: alle drei Varianten werden angenommen, mit unterschiedlichen Eintrittsraten/Perioden. Insgesamt **36 tatsächliche Image-Komponentenfälle**, DWARF-geprüfte verwendete Feldgrößen/-offsets, erhaltene Initialisierungs- und ELF-Hashes in `direct-jerk-results.json`.

Die 24-Bit-Grenze darf daher nicht beiläufig entfernt werden. `HAL.cpp` besitzt zwar einen breiteren `stepperWait`, aber den besonderen Abbruch eines langen bereits armierten Wartens für den Queue-Energiezustand. Daraus folgt noch kein fertiger langer Direct-Warte-/Stop-Vertrag. `Task0032-motion-domain-working.md` hält diese Trennung ausdrücklich fest.

Quellen: `MotionPlanner.cpp::{safeSpeed,prepareCheckedMove,prepareStepProfile}`, `Motion.cpp::prepareDirectMove`, `StepExecutor.cpp::{performDirectMove,armDirectStep}` und Direct-Plateaupfad, `HAL.cpp` Timer1-Warteowner; konkrete Pins in den Ergebnisdateien.

## 3. Ist die alte Mindest-Jerk-Norm im Energieexecutor nötig?

### Normale Queue

Für numerische Integration **nein**: `prepareCheckedMove` setzt Queue-Eintritt/-Austritt zunächst auf Null. `safeSpeed` wird dort nicht zur Erzeugung eines positiven Mindeststarts verwendet. Die ausgewählte Queue-Energieplanung besitzt stationäre Grenzen und Rest-zu-Rest-Perioden. `limitJunction` verwendet Jerk als erlaubte E-Geschwindigkeitsänderung und zieht die vorhandene Quantisierungsreserve von drei E-Schritten/s ab; ein nichtpositives Restbudget führt zu einem Nulljoin. Ein kleiner konfigurierter Jerk ist deshalb keine Aufforderung, ihn aus Integrationsgründen zu erhöhen.

Das Entfernen der Anhebung aus dem **Queue-Junction-Budget** würde jedoch die bisherige Bewegungsstrategie ändern, häufig konservativer. Es ist nicht erforderlich, diese Änderung mit C1 zu koppeln. Der vorgeschlagene aktive abgeleitete Wert kann im ersten Reparaturschritt alle bestehenden Planner-Leser bedienen. Dadurch bleibt die alte Strategie ausdrücklich erhalten und die spätere Entscheidung sichtbar.

### Normales Direct

Der Energiealgorithmus selbst kann Nullränder darstellen. Der ausgewählte Direct-Vertrag lässt aber nicht jede dabei entstehende Periode zu. Der reale Gegenfall oben genügt, um ein ungeprüftes Entfernen der Anhebung auszuschließen. Bei einem nicht auf Null gesenkten Energieboden mit ganzzahligem Rand `u >= 1` sind beide Wurzeln mindestens 1; der nichtplateauförmige Nenner ist dann mindestens 2 und die Periode höchstens 16 Millionen. Diese einfache Implikation erklärt einen relevanten Effekt positiver Direct-Ränder, rechtfertigt **nicht** die komplette historische Beschleunigungsformel als notwendige Untergrenze.

Auch spätere Stop-Tails und Anfangszustände müssen bei einem neuen Nullrandvertrag mitgeprüft werden. Aus der erfolgreichen höheren-Feed-Kontrolle folgt kein allgemeiner Satz „ab vMax 2 immer unproblematisch“, insbesondere nicht für beliebige vorzeitige Stop-Energien.

### Guarded/Scan

`runGuardedMoveTo` erlaubt nur X/Y/Z und setzt E-Anforderung auf Null. `runScanMove` erzeugt ausschließlich Z. Der noch vorhandene guarded Zeitpfad begründet deshalb an diesen Produktionsaufrufern keine E-Jerk-Mindestkorrektur. Die normale gemischte Direct-Vorbereitung bleibt gesondert erhalten.

### Warum die alte Formel nicht als allgemeines Beschleunigungsargument übernehmen

M201/M202 verändern die aktiven E-Druck-/Travel-Beschleunigungsarrays und führen `Printer::updateDerivedParameter()` aus. Sie verändern **nicht** `extruder[].maxAcceleration` und rufen nicht `Extruder::applyCurrentSettings()` auf. Schon heute kann die für den Jerk verwendete Tool-Beschleunigung von der aktiven Planner-Beschleunigung abweichen. Eine Behauptung, die Formel passe automatisch alle aktiven Beschleunigungen an, wäre falsch.

## 4. Welche Werte wohin gehören

| Wert | Besitzer / gültige Aussage | Persistenz / Anwendung |
|---|---|---|
| `stepsPerMM` | Konfigurierte Tool-Auflösung; tatsächliche gekoppelten numerischen Grenzen aus `toolCalibration` | Toolblock; beim Anwenden nach Printer übertragen |
| `maxAcceleration` | Konfigurierte gemeinsame Tool-Beschleunigung, gespeichert positiv bis 10000 und Produkt geprüft | Toolblock; Anwenden setzt beide aktiven E-Arrays |
| E-Druck-/Travel-Beschleunigung in Printer | Aktive Werte; durch M201/M202 innerhalb Produktdomäne unabhängig änderbar | Kein allgemeines `a <= 10000` aus dem Toolblock ableiten |
| `maxFeedrate` | Konfigurierter Tool-Feed, gespeichert positiv bis `99.99999f` | Toolblock; aktive Printer-Grenze kann durch physische E-Periode kleiner werden |
| `maxEJerk` nach Reparatur | Konfigurierter Jerk, positiv und höchstens konfigurierter Feed | Unverändert speichern, laden, anzeigen, editieren; nicht durch Ableitung überschreiben |
| Abgeleiteter aktiver Bewegungs-Jerk | Berechneter Kompatibilitätswert für den aktuellen Planner; darf konfigurierten Feed übersteigen, ohne dass dies den tatsächlichen Feed erhöht | Nur RAM, keine automatische Persistenz, keine UI-Untergrenze für Feed |
| `advanceL` | Gespeichert 0 oder 20..250; M233 erlaubt ausdrücklich flüchtiges 0..250 einschließlich (0,20) | Derzeit dasselbe live Feld; ungewollte vollständige Block-Captures bleiben eine zusätzliche Grenze |
| `PhysicalEClock`-Periode und Printer-E-Feed | Abgeleitete, tatsächlich representierbare Bedienkalibrierung | Nullperiode bleibt Bewegungsfehler; keine Sättigung auf einen schnelleren Takt |

Die bestehende kalibrierte S-Domäne wird nicht auf alte willkürliche Steps/mm-Bereiche zurückgesetzt. Insbesondere bleiben S2 und gültige hohe Auflösungen grundsätzlich zulässig. Keine globale Feed-/Beschleunigungs-/Advance-Domäne wird aus einem einzelnen Persistenzvalidator abgeleitet.

## 5. Vollständiges Aufruferinventar für diese Grenze

| Pfad | Bestehende Sequenz und Wirkung | Konsequenz für die Reparatur |
|---|---|---|
| `Printer::setup` → `applyCurrentSettings` | Nach EEPROM-Initialisierung/abgeleiteten Parametern; aktuelle kalibrierte E-Einstellungen werden gesetzt | Aktiven abgeleiteten Jerk initialisieren, gültige Konfiguration nicht überschreiben |
| `Extruder::selectExtruderById` | Aktionsausschluss und `AllOutputs`-Drain; Current-Pointer/Direction/Advance unter Maske; danach Anwenden | Ein einziger aktiver Cache genügt; bei jedem Toolwechsel neu berechnen |
| `LiveSettings::finishMotion` | Nach geprüfter Ladung bzw. M206-Motion-Publikation unter vorausgehender Motion-Inhibition; ruft beide Initialisierer auf | Geladenen Jerk erhalten, Cache erzeugen; keine zweite Kopie des persistenten Toolblocks erforderlich |
| UI Steps / Acceleration | Lokaler Wert + `toolCalibration` geprüft; danach live setzen, aktives Tool anwenden, einzelne Feld-Persistenz | Cache neu berechnen; bestehende Prüfung/Drain behalten; konsistente Publikationsreihenfolge für künftige Owner-Erweiterung |
| UI Feed / Jerk | Direkte Feldmutation mit problematischen Grenzen; Anwenden vor einzelner Feld-Persistenz | Primärer C1-Fix: lokaler Vorschlag, vollständige Prüfung, Commit, feldbezogene Publikation |
| UI Advance | `AllOutputs`-Drain; UI-Norm auf 0 oder >=20; nur `applyAdvanceSettings`, dann einzelne Feld-Persistenz | Flüchtige M233-Domäne nicht versehentlich zur Persistenzdomäne erklären |
| UI Microsteps | Prüft reskalierte Auflösung; deaktiviert Motoren/Referenzen; ändert Driver und Steps; wendet aktuelles Tool an; speichert ganze betroffene Blöcke | Neues Jerk-Konfigurationsfeld bleibt gültig. Vollständiges Capture flüchtiger Advance-Werte separat beachten |
| `EEPROM::storeToolMotion` | Genau fünf Feldfälle: Steps, Advance, Acceleration, Feedrate, Jerk; alle Aufrufer in obiger UI-Funktion | Keine versteckten M-Code-Aufrufer; void-API gibt momentan keinen Erfolg an UI zurück |
| M206 | Exakte Host-Whitelist; geprüfter bisheriger Block und vorgeschlagener Block; Admission vor Commit; guarded Publication; Motionblock → `finishMotion` | Das vorhandene Transaktionsmuster wiederverwenden, nicht ungültige neue Werte erst live anwenden |
| M201/M202 | Nur Printer-Beschleunigungen + `updateDerivedParameter` | Kein Tool-MaxAcceleration- oder E-Jerk-Apply; bei Quelländerungen gesondert neu prüfen |
| M233 | Aktuelles `advanceL` nach Drain verändern; nur `applyAdvanceSettings` | Flüchtige 0..250 bleiben zulässig |
| M502 | Drain, vollständige Defaults-Wiederherstellung, geprüfte Live-Ladung/Initialisierung | Fehler- und Inhibitionsvertrag erhalten |
| M205 / `EEPROM::writeSettings` | Berichtet gespeicherte Einstellungen | Kein allgemeines Save-All; keinen vermeintlichen M500-Save-Pfad aus dem Funktionsnamen erfinden |

Vollständige Fundstellen: `Extruder.cpp` 66/98/109, `Printer.cpp` 690, `EepromZoneLive.cpp` 174/282/291, `UiSettings.cpp` 497/597/604/681/708/735/753/768/783, `EepromZoneRuntime.cpp` 340/395, `GCodeMotion.cpp` 133..194, `GCodeCommands.cpp` Dispatch. Verwendete Quelldateien sind gehasht.

## 6. Die UI-Grenzen müssen ebenfalls konsistent werden

Auch nach bloßer Trennung des abgeleiteten Werts verbleiben gültige Konfigurationen, bei denen die vorhandenen Menüs einen ungültigen Vorschlag erzeugen:

| Gültige Konfiguration | Unveränderte Menügrenzen | Tatsächlicher ungültiger Vorschlag |
|---|---|---|
| Feed 90, konfigurierter Jerk 80 | Feed [80,60] | 60, also Feed < Jerk |
| Feed 0,75, konfigurierter Jerk 0,1 | Jerk [1,0,75] | 1 beim Dekrement, also Jerk > Feed |

`probe_setting_owner.py` prüft diese Fälle mit unveränderten Quellfragmenten und tatsächlicher `Session`. Die private Variante mit getrennter Konfiguration beseitigt C1, aber beide Tabellenfälle führen beim unveränderten Menü weiterhin zur terminalen Abweisung. Das ist eine Gegenkontrolle gegen einen unvollständigen Fix.

Zwei klar getrennte Möglichkeiten:

- **Minimaler Sicherheitsabschluss:** Vorprüfung lehnt die ungültigen Menüvorschläge ohne Änderungen ab. Alle akzeptierten Konfigurationen bleiben darstellbar. Das macht die betreffenden Menübereiche noch nicht vollständig bedienbar.
- **Vollständiger kleiner UI-Fix:** Feed-Inkremente verwenden den bereits vorhandenen zulässigen Konfigurationsbereich `[konfigurierter Jerk, vorhandene Schema-Feedobergrenze]`, nicht einen widersprüchlichen zweiten Höchstwert. Jerk bleibt im offenen positiven Bereich bis Feed; ein Schritt unter/auf Null wird ohne Änderung abgewiesen. Die Schrittweite kann zunächst unverändert 1 bleiben. Das macht Feed90/Jerk80 → Feed91 gültig, ohne eine neue Firmware- oder Nachhaltigkeitsrate festzulegen. Ein besseres Feinschritt-UI unter 1 ist eine unabhängige Komfortentscheidung.

Die zweite Möglichkeit ist meine Empfehlung, wenn Root den C1-Fix als vollständig bedienbare Konfigurationsreparatur integrieren will. Die vorhandene Schemaobergrenze sollte eine gemeinsame Konstante haben; sie wird hier **nicht** als globaler Runtime- oder Sustained-Rate-Beweis verwendet. Die Änderung erweitert lediglich die Menübedienung auf bereits per M206 zulässige Konfigurationen.

## 7. Transaktion und unveränderte Abwehr

Der private Proposal-Adapter folgt dem vorhandenen Muster:

1. Nach den vorhandenen UI-Admission-/Drain-Bedingungen einen **geprüften committed Block** lesen. `NeedsRecovery` oder Transportfehler bleiben terminal.
2. Die einzelne vorgeschlagene Änderung in einer lokalen Kopie anwenden und mit `validBlock` prüfen. Nur hier bedeutet ungültig eine normale, folgenlose Eingabeablehnung.
3. Mit der existierenden `Session::patchAndPublish` speichern und verifizieren.
4. Im Publication-Callback terminale Zustände erneut prüfen, ausschließlich das beabsichtigte Feld übernehmen und bei aktuellem Tool anwenden. Keine unbeteiligten flüchtigen Parameter aus dem gesamten gespeicherten Block zurücksetzen.
5. Fehler nach einem bereits dauerhaften Commit bleiben terminal; die neue Speicherung darf nicht als Berechtigung zum Wiedereinschalten gelten.

**Nicht** `accept(Result::Invalid)` global ungefährlich machen. `Session::patch` verwendet `PatchProvider` und kann seine `Invalid`-Antwort auch aus einem unbrauchbaren bisherigen/zusammengesetzten Block erhalten. Erst der vorgelagerte geprüfte Read unterscheidet den gültigen Ausgangszustand von einer ungültigen neuen Eingabe. Der Host-Edit-Vertrag besitzt bereits eine entsprechende Trennung.

`AvrDevice::service()` führt während einer Settings-Session keine neue G-Code-/UI-/Scan-/Pause-Aktion und keine rekursive Persistenz aus. Es bedient Temperatur und begrenzte bestehende Dienste. Trotzdem können terminale Hardware-/Thermalzustände entstehen; die Publication-Prüfung bleibt notwendig. Der private Probe modelliert einen solchen Fehler unmittelbar vor der Publikation ausdrücklich.

**60 endliche Host-Source-/Proposal-Kontrollen** bestehen über vier Profile:

- Originale C1- und zwei zusätzliche Menügegenbeispiele;
- getrennte Konfiguration allein;
- geprüfte Vorschläge mit alten Grenzen;
- geprüfte Vorschläge mit Schema-Grenzen;
- beschädigter gespeicherter Block und Transportfehler: keine neue Feldpublikation, keine neuen EEPROM-Schreibvorgänge, terminale Sperre;
- Fehler nach erfolgreichem Commit und vor Publikation: persistierter Feed 2, live Feed 1, Ausgänge gesperrt und terminal. Diese absichtliche Durable-/Live-Abweichung wird nicht als Rollback ausgegeben.

Diese Proposal-Proben sind **keine kompilierte Produktionslösung**. Temperaturregelung, abgeschlossener Drain und Hardware sind explizite Stubs. Host-Arithmetik ist keine AVR-Timingqualifikation; der kritische Direct-Gegenfall wird deshalb gesondert im echten Image ausgeführt.

## 7a. Präzisierter aktiver Cache und alle fünf Feldpublikationen

Die vollständige Quellsuche findet genau **drei Planner-Funktionen mit vier Ausdrücken**, die aktuell `Extruder::current->maxEJerk` lesen: `safeSpeed` zweimal, `prepareCheckedMove` einmal und `limitJunction` einmal. Keine davon benötigt den abgeleiteten Wert eines inaktiven Tools; kein ISR liest dieses Feld. Ein **privater statischer aktiver float mit Getter** ist deshalb ausreichend. Das `Extruder`-Objektlayout kann vollständig unverändert bleiben. Nur `applyCurrentSettings` berechnet ihn. Getter/Planner müssen einen noch nicht initialisierten oder ungültigen abgeleiteten Wert weiterhin fail-closed behandeln; es ist kein zusätzlicher IRQ-Maskenbereich für reine Foreground-Leser erforderlich. Bestehende physische E-Clock-Masken bleiben unberührt.

Für den gemeinsamen bool-`storeToolMotion`-Owner ergibt sich folgende Publikationstabelle; alle Werte werden aus dem verifizierten betroffenen Feld übernommen:

| Feld | Ausschließliche Feldpublikation | Wenn aktuelles Tool | Wenn inaktives Tool |
|---|---|---|---|
| Steps | `tool.stepsPerMM` | `applyCurrentSettings` | Kein aktiver Cache-/Clock-Wechsel |
| Advance | `tool.advanceL` | Nur `Printer::applyAdvanceSettings` | Keine Änderung der aktuell ausgewählten Advance-Policy |
| Acceleration | `tool.maxAcceleration` | `applyCurrentSettings` | Kein aktiver Cache-/Clock-Wechsel |
| Feedrate | `tool.maxFeedrate` | `applyCurrentSettings` | Kein aktiver Cache-/Clock-Wechsel |
| Jerk | konfiguriertes `tool.maxEJerk` | `applyCurrentSettings` | Kein aktiver Cache-/Clock-Wechsel |

Die bestehenden unterschiedlichen UI-Admission-Bedingungen bleiben erhalten: gemeinsamer AllOutputs-Drain und Aktionsausschluss; Steps zusätzlich nicht pausiert/nicht busy sowie keine laufende direkte/Queue-/Scan-Bewegung. Die neue UI-Transaktion darf nicht ungeprüft den strengeren M206-Idle/Cold-Admissionvertrag übernehmen und dadurch bestehende zulässige UI-Anwendung stillschweigend einschränken.

**Persistenter No-op ist nicht notwendig ein Live-No-op.** Bei gespeichertem Advance0 und gültigem flüchtigem M233-Advance10 soll ein UI-Vorschlag0 tatsächlich live0 herstellen. `Session::hostEdit` kehrt bei unveränderten persistenten Bytes früh ohne Publication zurück. Deshalb nicht den Host-Echo-Pfad für alle fünf UI-Felder wiederverwenden. `Session::patchAndPublish` führt den erforderlichen feldbezogenen Callback auch in diesem Fall aus.

`probe_all_tool_fields.py` bestätigt mit der echten Session und dem echten (für den Cache privat umgeleiteten) Apply-Quellkörper **30 Feld-/Tool-Fälle** über alle vorhandenen aktiven/inaktiven Tools der vier Profile. Zehn abwesende Toolfälle sind ausdrücklich übersprungen. Der Probe kontrolliert:

- genau eine Publication, auch für gespeichert0/live10 → UI0;
- als Negativkontrolle null Publications beim unveränderten Host-Echo;
- ein unbeteiligtes live Advance10 bleibt bei Steps/Accel/Feed/Jerk erhalten, während gespeichert Advance0 bleibt;
- inaktive Feldänderungen beeinflussen weder aktiven Jerk-Cache noch E-Clock/Advance-Policy;
- aktives Steps/Accel/Feed/Jerk-Apply setzt die konsistent eingesäten aktiven M201/M202-Beschleunigungsarrays wie bisher auf die Tool-Konfiguration zurück; ein reines Advance-Apply und inaktive Änderungen tun dies nicht;
- Session-Ownership umfasst den gesamten Publication-Callback.

Die echte Produktionspublikation muss sowohl **vor als auch nach** dem Apply `blockAll`/terminalen Motion-/Thermalzustand beachten. Auch ein semantisch gültiger gespeicherter Block kann einen nicht repräsentierbaren physischen E-Zeitraum ergeben; `applyCurrentSettings` ruft dann die vorhandene `latchMotionFault`-Abwehr auf. Diese Abwehr darf weder durch ein erfolgreiches EEPROM-Commit noch durch einen Rückgabewert wieder aufgehoben werden. Der Host-Adapter modelliert die echte Hardware-/Thermalfehlerkopplung nicht vollständig; das bleibt eine ausdrückliche Kandidaten-Reviewgrenze.

## 8. Zwei angrenzende Grenzen nicht verdecken

1. **Historisches Hochratcheten:** Heute bleibt ein einmal angehobener `maxEJerk` nach einer späteren Absenkung der Tool-Beschleunigung/Erhöhung der Auflösung unter Umständen hoch, bis ein expliziter neuer Wert oder Load ihn zurücksetzt. Ein deterministisch aus der Konfiguration berechneter aktiver Cache entfernt diesen historischen Nebeneffekt. Das ist eine ausdrückliche Verhaltensänderung, regelmäßig konservativer; keine Behauptung bitgleicher Historien. Sie benötigt Übergangstests. Eine zusätzliche pro-Tool-Historie nur zur Bewahrung dieses Nebeneffekts wäre unnötige Komplexität.
2. **Microstep-Vollcapture und flüchtiges Advance:** `storeMicrostepConfiguration` speichert ganze live Toolblöcke. Nach M233 mit `0 < advanceL < 20` kann dies die unverändert engere Persistenzprüfung verletzen. Der C1-Jerk-Fix beseitigt diese separate Grenze nicht. Eine gezielte Steps-/Microstep-Patch-Transaktion würde nur die beabsichtigten Felder speichern und den gültigen persistierten Advance erhalten. M233 einzuschränken oder das komplette Live-Capture pauschal als gültig anzunehmen wäre keine saubere Lösung. Root kann diese angrenzende Änderung getrennt behandeln.

Bei unverändert niedriger konfigurierter Jerk-Grenze darf ein neuer Cache nicht bei jedem idempotenten `applyCurrentSettings()` dieselbe alte Warnung erneut in TX schreiben. Diagnose/Anzeige müssen Konfiguration und effektiven Wert korrekt benennen und nur sinnvolle Änderungen melden. Dieser Kommunikationspfad gehört in die nächste tatsächliche Image-Qualifikation.

## 9. Kleinster nächster Integrationsschritt und Regression

Root kann einen isolierten Kandidaten mit (a) aktivem abgeleitetem Jerk statt Konfigurationsmutation, (b) konsistenten Feed-/Jerk-Vorschlägen und (c) geprüftem Commit vor allen fünf Feldpublikationen erstellen. Die bestehende operative Jerk-Formel bleibt im ersten Schritt bestehen, sämtliche Domains und Gates bleiben unverengt. Kein Timer-/Energieexecutor-Fix ist für diesen begrenzten Schritt nötig.

Die aussagekräftige Regression umfasst:

- C1 auf allen vier Boards: Konfiguration j1 bleibt j1; Feed-Inkrement führt zu 2, nicht 141; gültiger Commit, keine terminale Sperre; effektiver Bewegungswert separat 141.
- Tatsächliche Direct-Startprofile des gültigen groben Tupels bleiben mit erhaltenem operativen Wert möglich; ebenso ein Direct-Stop und Toolwechsel mit/ohne vorbereitetem E-Rest. Keine bloßen Setter-Spiegeltests.
- Feed90/Jerk80 sowie Feed0,75/Jerk0,1: Menü erzeugt gültige Änderung oder folgenlose Ablehnung; niemals widersprüchliche Clamp-Grenzen/invalides Live-Publishing.
- Höhere/niedrigere S/a-Werte, erneutes idempotentes Apply, inaktives Tool, Wechsel zurück, M206-Load und UI-Microsteps: konfigurierte Felder bleiben unverändert gültig, aktiver Cache entspricht tatsächlich aktivem Tool. Historisches Hochratcheten bewusst entfernt/dokumentiert.
- Beschädigte Speicherung, Transportfehler, Fehler während Commit und nach Commit vor Publication bleiben terminal; keine Wiedereinräumung von Heater/Motion-Admit.
- Aktuelle M201/M202-Beschleunigungen und M233-Advance nicht pauschal aus Persistenzbounds beschränken. Unbeteiligtes flüchtiges Advance wird durch einzelne Feed/Jerk-Publikation nicht überschrieben. Der bestehende Apply-Nebeneffekt auf M201/M202 wird ausdrücklich geprüft: beide aktiven E-Beschleunigungen werden wieder auf tool.maxAcceleration gesetzt.
- Tatsächliche Build-/Image-/RAM-/Timingqualifikation neu durchführen; die vier zusätzlichen RAM-Bytes und veränderte Planner-Leser ausdrücklich messen. Bestehende A/B/C-7c-Nachweise werden dadurch nicht stillschweigend übertragen.

## Dateien, Portabilität und Reproduktion

- `probe_direct_jerk.py` → `direct-jerk-results.json`: 36 tatsächliche Image-Komponentenfälle.
- `probe_setting_owner.py` → `setting-owner-results.json`: 60 Host-Source-/Proposal-Gegenkontrollen; extrahierte Fragmente und erzeugter C++-Harness in `setting-owner/`.
- `probe_all_tool_fields.py` → `all-tool-fields-results.json`: 30 vorhandene Feld-/Tool-Fälle, 10 explizite Abwesenheitsfälle; C++-Harness in `all-tool-fields/`.
- `dependencies/` enthält die exakt kopierten, hashgebundenen Hilfsquellen. Die privaten Reproducer benötigen keine anderen Review-Verzeichnisse. Der kopierte Initialisierungshelfer wird nur über seine Funktionen importiert; sein historischer Demonstrations-Einstieg wird nicht ausgeführt.
- `portable_paths.py` verlangt ein extrahiertes S3.125-Paket über den Parameter `--package`, optional einen dazu bytegleichen Sourcebaum über `--source`, und ein separates Reproduktionsverzeichnis über `--out`. Standardquelle ist der dauerhaft erhaltene Unterbaum `source` des Pakets. Er prüft Manifest, alle 734 Sourcepins und die Quellen nach dem Lauf erneut. Originalresultate können durch den normalen Aufruf nicht überschrieben werden.
- Der Direct-Reproducer benötigt zusätzlich `--images`: entweder den dauerhaft erhaltenen canonical1825-ZIP oder den ursprünglichen qualifizierten canonical1836-ZIP. Beide werden nur nach Container- und 24 kanonischen Image-Member-Zuordnungen akzeptiert; alle vier ELF-Hashes sind fest gebunden. Der erste ZIP hat SHA256 `220a47715571555ef60a739347d3573fd8a1635eff36f68c0180f777b52172c0`.
- Der All-Five-Reproducer verwendet den vom Settings-Reproducer im selben Ausgabeordner erzeugten Harness; deshalb läuft die Settings-Reproduktion zuerst. Es wird kein AVR-Compiler benötigt. Die Hostdiagnostik verwendet den vorhandenen C++-Compiler, der Image-Probe Python und `readelf`.
- Die portable Reproduktion wurde aus dem erhaltenen Sourcebaum ausgeführt und gegen die ursprünglichen Resultate verglichen. `portable-equivalence.json` bindet die Vergleiche; separate `*-inputs.json` halten die Eingangsprüfung fest. `manifest.json` bindet die mitgelieferten Quellen, Reports, Daten und extrahierten Harness-Fragmente. Lokale Host-Binaries sind reproduzierbare Zwischenprodukte und nicht Teil des Manifests.

Dies ist eine Beschreibung bereits durchgeführter privater Diagnostik, keine Aufforderung an den Owner, jetzt Befehle auszuführen. Entsprechend AGENTS.md werden keine künftigen Owner-Kommandos in ausführbaren Codeblöcken angeboten.

Alle vor diesem Auftrag angenommenen A-Dateien bleiben unverändert. Dieses Verzeichnis ist eine private, sourcegebundene Analyse mit endlichen Gegenkontrollen und einem konkreten Integrationsvorschlag. `releaseProof` bleibt false. Root alleine erstellt und integriert einen Produktionskandidaten; dessen Review wird separat geführt.
