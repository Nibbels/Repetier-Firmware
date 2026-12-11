# Task0032: Energiezustand an echten G1-Segmentwechseln

## Wiedereinstieg — 2026-12-11

1. **Ziel / offene Frage:** Der passive Energie-/Reserve-/Wurzelzustand der festen zwölf von36 XE-Generationen ist auf allen vier aktuellenbb7-Images unabhängig nachgewiesen. Die nächste Abnahmefrage ist seine Erweiterung auf alle36 Generationen einschließlich ungleicher X-Anschlüsse, G2/G94 und langer E-Perioden; Arm→Deadline und Gesamtdomäne bleiben getrennt offen.
2. **Qualifizierter Stand:** Main `bb7b0d3b3beb08984e7d0b55e9f4ca17952bee8f`, [vollständige gemeinsame Abnahme](Task0032-g1-pacing.md#exakter-main-bb7--abgenommen), Canonical2774/Native1210/Supplemental1730 SUCCESS. Frische CU02772 und neun G1-Fälle bestanden; alle20 tatsächlichen kanonischen ELF-/Image-Dateien gleich der gesicherten2e9-Referenz. Keine isolierte Testbranch-Abnahme als neuer Main-Build übertragen.
3. **Gesicherte Ergebnisse:** Je20 relevante Energiegrenzen, zwölf Initialarme, zwölf Prä-Verbrauchszustände und vier Same-vector-Joins in allen vier frischen XE-Fällen. Aktueller gemeinsamer Pacing-/Perioden-/Energie-Record `877ec8a8965022e339908346506112726ef111ea367c1f39bc3a4213a9ec3e2a` enthält zusätzlich36 Maxima und20 nominale Perioden je Board; die ursprünglichen12 Energieerwartungen bleiben unverändert. Frühere2e9-Energieabnahme `074b6739824409f61099a17d81eb9ef711e48b6f54ee2171ddb97f4e39fe20ae` und ihre vollständige Quellenbindung bleiben als Referenz erhalten.
4. **Nächster Schritt:** Die nominale36-Vorbereitung ist unterf7d5aa86 gesichert. Die isolierte Erweiterung des vorhandenen Energieobservers/Validators soll dieselben bereits gelesenen Snapshots vollständig behalten und die alte12-Projektion exakt erhalten. Vier neue XE-Aufzeichnungen werden die bisher verworfenen SRAM-Ränder liefern; kein zusätzlicher CPU-Hook, keine zweite Validatorimplementierung. Selected36 benötigt ausdrücklich den passenden Root-Witness und die vollständige unabhängige36-Nominalprüfung; historische selected12 bleiben über ihren ausdrücklichen historischen Quellenpfad prüfbar. Noch keine Main-Abnahme dieser Erweiterung und keine globale Kadenz-/20k-/Hardware-/Releasefreigabe.

## Vertrag und kleinster Beobachtungsausbau

`g1_energy_witness.py` liest nur SRAM über die vorhandene CPU und den bestehenden Queue-Generationen-Owner. Es erzeugt keine Instruktion, Zeitachse, IRQ-, Queue- oder GPIO-Zustandsänderung. Der bestehende Driver erhält vier passive Hooks und ein zusätzliches XE-Ergebnisfeld. Symbolgrößen und vorhandene DWARF-Layoutprüfung binden die RAM-Felder.

Die festen X-Paare38/42,47/50,54/58,62/66 mit folgenden E-Restslots44/52/60/68 bleiben die einzige gewählte Teilmenge. Die unabhängige bisherige G-Code-/Kalibrierungs-/Geometrie-/Caller-Belegungs-/Junction-/Perioden-Prüfkette wird vollständig als `g1_period_scope.py` gepflegt, mit relativem Standardwurzelpfad. Ihre vier bisherigen Gegenkontrollen bleiben erhalten. Sobald ein Report das neue Feld enthält, muss die Zustandsprüfung folgen; die zusätzliche CLI-Anforderung lehnt Reports ohne Feld ab. Alte Reports bleiben ausdrücklich nur als bisheriger verbrauchter Periodenteilnachweis ausgewiesen.

| Zustand | Eintritt | Exitreserve | Bereits ge-armte Energie / Wurzel | Horizon | Periode |
|---|---:|---:|---:|---:|---:|
| Erstes X |0|456976|456976 /676|6|47338|
| Zweites X |676|0|0 /0|6|47338|
| E-Restslot |0|0|0 /0|3|24692, v2:25828|

Die erste X-Energie folgt aus dem unabhängig hergeleiteten Ein-Schritt-Korridor: min(2×228570,676²)=456976. Der Fehlerwert457140 behielte Wurzel676 und Periode47338; der neue Zustandsvergleich erkennt ihn. Die Sollwerte kommen nicht aus beobachteten Profilen oder Wurzeln. Alte und neue Generationen werden auch bei gleicher Periode strikt getrennt. Die tatsächliche Konsumption ist zusätzlich an X-Rise oder E-Base-Publikation im richtigen IRQ gebunden; verzögertes E-Retirement bleibt zulässig. Gleichbleibende aktive Slots müssen am selben Vektorende identische Snapshots haben. Stationäres Retirement löscht Rate/Exitreserve, während alte Clock-/Direction-Werte legitim stehen bleiben dürfen.

## Reale passive Gleichheitsprobe

Genau ein RF1000-`xe-quarter-96`-Lauf auf Canonical #2768, Artefakt16470721542, SHA256 `73990d55b52d4f6ffdab06d31800009cafb7004f441457aa613e9334ba097ba5`. Tatsächliches ELF `06b7923cbe048a5dad22926ecd69c2517b681b56e61f8036115d90bb5341e926`, ELF/HEX und95303 Instruktionen authentisiert; keine Firmwareänderung. Runtimebasis a0dd2463 mit den originalen sechs7bc-Observerquellen, ausschließlich Driver erweitert und neues passives Modul ergänzt.

Der vollständige neue Report wurde vor jeder Vergleichsassertion gesichert: SHA256 `a5965378270b0b6179a17a167dd53fed4258ea0cabcdbaaee480f77e3f220267`. Nach Entfernung allein des zusätzlichen `rows[0].newGenerationEnergyBoundaries`, des neuen Modul-Hashfeldes und Rücksetzung des ausdrücklich geänderten Driver-Hashfeldes ist die gesamte serialisierte Datei exakt gleich der alten Referenz: SHA256 `faa38e0bf90be702b471b28a69e5dffe78e5d6f616de8c63dcdc6d83f7ea5fb7`. Keine Zahl, Zeit, Profil-, GPIO-, IRQ-, Wire- oder alte Zustandsangabe ausgenommen.20 zusätzliche Vektorgrenzensätze, SHA256 `ffc2dee372f3dba51cb2cf5b7afd211edcee68b0f98fab303ead371ff0b51c12`;50,62s Wallzeit, keine Aussage über echte Druckdauer.

Die vier Quellen sind während des Laufs eingefroren und der Patch privat angewandt samt exakter Postimages geprüft. Driver SHA256 `96fc97155265d0d1816f321ff0558040e6d8fd7e0b0b417c0e905d6454d29fe5`; Boundary-Modul `592d4dc483edef5d308a5c849b6f7bfc3f5175f80ed9ea4c21dd79ffffd4ebfe`; numerischer Verifier `4a67c27d943122ea88bf2dbfe1d2e267d8857e46c97d84b9e53e61902e0ae9e9`; synthetische Tests `3e42bf908d584e1ee3afadbd2bead6f7697e46173d1cbf322d86c9c295958adb`. Historischer unabhängiger Verifierursprung `ed2594d4d3a2783cab3af316332a10fe039541a105d70718e687a4833628436a`; keine zweite aktive Implementierung.

Die Aufbewahrung der nötigen kanonischen Referenz ist bereits in der verlinkten Main-Abnahme belegt. Keine weitere redundante Übertragung und keine generierten Payloads in Git. `newGenerationExactPeriodProof`, `fullCaseExactPeriodProof` und das neue Arm→Deadline-Messflag bleiben false.

## Unabhängige Zustandsabnahme und gezielter Fehler

Numerischer Bericht SHA256 `9a50157ae790f073f9863be3acb82a5554917df47f23d858cd3ee8de9f04e89e`: vollständige ursprüngliche Eingangs-/Caller-/Junction-/Periodenkette und alle vier alten Negativkontrollen bestanden, danach20 vollständige relevante Timer1-Grenzen, zwölf Initialarme, zwölf Zustände vor dem tatsächlichen Verbrauch und vier Übergänge im selben Vektor. `energyBoundaryObserved=true` ausschließlich für die feste Zwölf-Teilmenge auf diesem RF1000-Image. Alle übrigen Globalflags bleiben false.

Zusätzlich wurde genau der gespeicherte reale Report offline mutiert: Initialenergie von Generation38 auf457140 statt456976, bei unveränderter Wurzel676, Periode47338 und sämtlichen bisherigen Profil-/Bewegungsdaten. Der alte Perioden-Verifier akzeptiert ihn weiterhin; der neue Zustands-Verifier lehnt exakt am Armed-clock-Vergleich ab. Das vorhandene Zusatzfeld wird auch ohne verpflichtendes CLI-Flag geprüft. Kontrollrecord SHA256 `b2dd7ddb70d07c94934b3c8efc48287bceda0b3400f9682fc2370c71cf0484b1`; Originalreport unverändert, keine zweite CPU-Ausführung.

## Getrennte Vorbereitung: Nullschritt-Kalibrierungsgrenzen

Die bestehende Actual-source-Fixture `pause-sense-offset` erhält68 gezielte Queue-Transaktionsfälle:25 positive endliche Inverskalierungen bleiben NoMotion, drei positive XYZ-FLT_MAX-Fälle müssen wegen unabhängig erforderlichem endlichem Software-Endstop ablehnen,40 ungültige Inverskalierungen über alle vier Achsen bleiben atomar abgewiesen. Live-MoveTarget, Cartesian/E-Rest, Wobble und Queue-Count/Writeindex bleiben unverändert. Alle übrigen bisherigen Szenarien und Bedingungen bleiben erhalten.

Die einzelne Diagnose `queued-transaction` auf unverändertem336a-Produktionscode besteht einschließlich der bisherigen anschließenden Fractional-E-/Published-/XY-Cap-Prüfungen. Ein separat kompilierter privater Kontrollmutant ohne Motion-Inversskalierungs-Guard scheitert genau bei E-Achse/+0-Skala: Er würde NoMotion statt Rejected liefern. Produktionsquelle anschließend bytegenau restauriert (`a3c4f6c6d530477dfeea52f27f4e037d3f99b08e0992fedae22cfccfda47a7fe`). Kein vollständiger Hostsuite-Pass aus diesem einzelnen lokalen Szenario abgeleitet.

Der erste private Testentwurf hatte XYZ-FLT_MAX irrtümlich als gültige Gesamttransaktion erwartet. Die tatsächliche Transformationsvorprüfung verlangt zusätzlich endliche Endstop-Distanz; FLT_MAX×positiver Mehrschritt-Endstop muss überlaufen. Diese drei Fälle bleiben nun explizite Rejections. Ursprünglicher Entwurf/Fehlerlog erhalten; kein Produktionsfehler und keine entfernte Abnahmebedingung. Finale Testpatch-SHA256 `042dbc965f409cde93a2b40b0c3484f20353cb4816a85fa9888866572554bfd8`.

Die Tests sichern die nun separat vorbereitete lokale Null-Distanz-Auswahl ab. Die tatsächliche Kandidaten-Queue-Diagnose besteht ebenfalls; ein Nettogewinn ist vor der neuen Imageabnahme nicht behauptet. Der unveränderte Skalen-Guard muss auch bei null Schritten laufen; XYZ/Direct/Jog/Wobble- und E-Quantisierung einschließlich Carry und späterem Commit bleiben erforderlich.
