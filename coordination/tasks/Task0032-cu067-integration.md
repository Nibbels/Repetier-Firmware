# Task0032: CU067 auf qualifiziertem Präfix-Main

## Einstieg und Abnahmekriterium — 2026-12-11

**Frage:** Bleiben der vollständig qualifizierte CU067-Boot-/Versionsvertrag und der neue Main-Präfix-/Fullqueue-Vertrag auf denselben tatsächlichen vier Images gemeinsam erhalten? Abnahme erst nach vollständiger regulärer Push-CI (Canonical, Native/CMake/Paar, Supplemental), tatsächlicher Quellen-/Imagebindung, Ressourcen-/Timingvergleich, frischen unveränderten CU027 72/72 und allen neun festgelegten G1-Fällen. Keine Worker-Imageabnahme auf die neue Kombination übertragen.

Letzter qualifizierter Main ist `7bc4f990c7d71b13a95e006aab141c9e466ef106`; [vollständige Abnahme samt selektiv gesicherter kanonischer Referenz](Task0032-main-2768.md). Aktueller Integrationsparent `a0dd2463f193a178491e4ba8ecc840848e1a0f27` ist ausschließlich ausgeschlossener Markdown-Nachfolger. Worker-Codehead `f2ba83588104b60e38dff585ba2fb1c1894d6200`, seine zwei finalen Dokumentpostimages `16313f9df6da004b0469cf3a695041e650bfd5ae`; [vollständige Worker-Abnahme und Referenzarchive](../cleanup/CU-067-evidence.md). Beide Originaleltern bleiben durch den echten Merge nachvollziehbar.

## Komposition und gezielte Prüfung

22 Workerpfade einschließlich der abschließenden Abnahmenotiz. Außer der gemeinsam betroffenen `tools/task0032/foreground_fixture.py` sind sämtliche übernommenen Worker-Code-/Testblobs einschließlich Modi exakt gleich 16313. Alle nicht betroffenen Main-Quellen/Modi bleiben erhalten. Die neue Owner-Koordinationsprosa wird fortgeschrieben; kein weiterer Produktionskandidat.

Die gemeinsame Foreground-Datei hat SHA256 `8126d24f63a31bfb0516f3f221a16fe624a8fe12dff9e316ac3e27ce5d978776`: AST von `main_entry` gleich CU067, `same_observed_call` und `boundary` gleich Main. Damit bleiben Bootsuffix-Authentisierung und echte Callframe-/Fullqueue-Beobachtung gemeinsam erhalten.

Gezielt auf der Komposition bestanden: `tests/task0032-foreground.py` mit 16 Gruppen; `tests/task0032-g1-activity.py` mit sechs positiven Ownershipfällen, 31 Partition-, acht Layout-, sechs physischen Frame-Kontrollen und drei echten Boundary-Abschlüssen; `tests/boot-eye.py` mit 16x4/20x4, je 4800 Animationsphasen, 56 Startup-/Fault-Pfaden, Bed-only-/Late-fault-Vorrang sowie abgewiesenen Altlogo-, fehlenden Menü- und versteckten Bed-Recovery-Mutanten. Dies sind lokale Kompositionskontrollen, kein Ersatz der vollständigen Push-CI.

Die unabhängige Übergabeprüfung bestätigt zusätzlich die tatsächlichen vier Workerarchive/CRCs, 77 Git-Bäume, 792 gestagte/140 Runtime-/14 Supplementalquellen, tatsächliche Images und CMake/Paarprüfung samt sechs Negativkontrollen. Alle 20 Worker-DMS-Fälle enthalten genau 96 committed Reads im wirklichen ersten Hardwarefenster. Kompakter Prüfrecord SHA256 `03cebcb0d7fff4de6c692b991e198b4877f76412de71abc50864502c696e993b`; keine neuen Worker-CPU-Läufe. Der feste DMS-Stimulus muss mit dem neuen Main-Präfix erneut auf den kombinierten Images bestehen.

**Tatsächlicher Integrationspush:** `336a0c6aff0f269957e970d366e531da954f9d6c`, Tree `0fc1e30aedb043c96ca497fcee0d77e0841419e1`, Eltern a0dd2463 und 16313f9d. PR254 ist anschließend tatsächlich geschlossen/merged. [Canonical #2770](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48681544834) und [Native #1206](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48681544937) laufen; [Supplemental #1726](https://github.com/Nibbels/Repetier-Firmware/actions/runs/48681544826) ist SUCCESS. Alle drei event=push/Attempt1/exakter Head336a. Die beiden aktiven Supplemental-Jobs und vollständige Artefaktbindung werden separat geprüft.

**Nächster Schritt:** vollständige tatsächliche Archive/Quellen/Images prüfen, Ressourcen/Timing mit7bc vergleichen und frische unveränderte CU02772 sowie neun G1 ergänzen. Keine weitere funktionale Main-Änderung vor bestandenem Gate oder gezielter Reparatur eines konkreten Fehlers. Hardware, globaler 20k-Durchsatz, universelle Kadenz/WCET und Release bleiben offen; kein Flash.
