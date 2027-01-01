# Task0032/0039 · Automatische Nachprüfung für RF2000-X44

## RF2000-X44 auf 64cd6eef

**01.01.2027.** Gemeinsame Softwareeingabe für 0032, 0039 und die
übernommenen 0044-Prüfungen ist [64cd6eefc3847c3d96bcda732c37d0db136f45ec](https://github.com/Nibbels/Repetier-Firmware/commit/64cd6eefc3847c3d96bcda732c37d0db136f45ec).
Quelle `Nibbels/Repetier-Firmware`, Push auf `ai-firmware-review`,
Git-Baum `cb8bd78ece4056b0e7e7de9e9695e715b6c637e0`,
Unterbaum Repetier `dedfdb31f5b44b98f53e3da274f1097d330fe986`.
[Arduino #3007](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53179846585/job/164680825006),
[Native #1443](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53179846530/job/164680824673)
und [Simulation #1963](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53179846626) bestanden.
Der [Abgleich](https://github.com/Nibbels/Repetier-Firmware/blob/89b1857e14f9076eac7a0a5f9411bf32baa34f80/research/task0032-ports/parallel/a/reloc_pair.md#f37aed6b-und-64cd6eef) mit
#3006 und #1442 auf f37aed6b ergibt
`08b14d0f6281feae32302f77e31692fa357e1849c7b9a70841cbe70d5bb69a78`.
Alle acht Programme, die zugehörigen Bewegungseingaben und die
geprüften Resultate stimmen überein. Das schließt die Zeitverläufe
im E-Bericht ein. Die P0-Entscheidung wird gesondert geprüft.
Der eingebettete Bericht von #3007 besteht 48 Prüfungen und 470
Gegenproben. Der frühere eingebettete Befund von #3006 bleibt
bei 20 von 48.

### Dauerhafte Eingaben für den Schichtstand

Das Paar enthält das korrigierte Programm für Rückzug, Z-Hub und
Ausblendgrenze sowie die dazu geprüfte P0-Zuordnung. Die älteren
Archive auf c48c392c enthalten andere Programme. Erhalten werden
deshalb die beiden aktuellen Original-ZIPs. Die zwischenzeitlichen
Diagnosebilder und erzeugten Spuren werden nicht zusätzlich abgelegt.
Der [Verzeichnisabgleich](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/53182610525/job/164689573703) ergab
keinen vorhandenen Eintrag. Verzeichnis
`Repetier-Firmware-Archive/new-evidence/Task0032/`. Jeweils stimmen
GitHub-Digest, lokale ZIP-Prüfsumme, übertragene und zurückgelesene
Bytezahl und SHA-256 überein. Eindeutige Mitgliedsnamen und CRC
wurden geprüft.

| Original und Datei | Byte | SHA-256 | Rücklesung |
|---|---:|---|---|
| [#3007 · 18420371284](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53179846585/artifacts/18420371284) · `arduino-3007-64cd6eef-artifact-18420371284.zip` | 93.843.972 | `78a96fe7ba4edc5f2908aedf3a4604f1ad2c786110e41f0b335129613b82c16c` | [53185589812](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/53185589812/job/164698980122) |
| [#1443 · 18419659167](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53179846530/artifacts/18419659167) · `native-1443-64cd6eef-artifact-18419659167.zip` | 31.529.270 | `256ec42e4d358db4c5e7ee6a87befb66596ba690b268efa5d7d87ff9ac78aabb` | [53185672003](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/53185672003/job/164699238695) |

Die [Wiederholung der Simulation](https://github.com/Nibbels/Repetier-Firmware/blob/89b1857e14f9076eac7a0a5f9411bf32baa34f80/research/task0032-ports/parallel/a/simulation.py) stimmt mit
[Archivkosten](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53179846626/job/164680826095)
und [Timerphasen](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53179846626/job/164680826582)
überein. Der Phasenlauf enthält 3.200.000 Operationen ohne
vorzeitige Freigabe. Die beiden Ergebnisse sind aus dem Prüfer
wiederherstellbar. SHA-256 jeweils über den Ausgabeinhalt.

| Lauf | GitHub-Artefakt | SHA-256 des ZIP | SHA-256 des Berichts |
|---|---|---|---|
| Kosten | [18418100892](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53179846626/artifacts/18418100892) | `3a717d79d323498a70dd216e2b853d67b9ee8f905438596c70f97f82d6308c18` | `e8bebb7bef53d93d0fc5915c34b12147cf4bdcc492f4e151c9776ea08b9d8056` |
| Phasen | [18417647022](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53179846626/artifacts/18417647022) | `46e27b97b6513c157e4d6e9bf74d11072cbf18346a3d4e71d7ba8a5543c5219c` | `4cf9963f04b8a15daa0fc9a151856541a710af51d3a200966105e46b537c9e4e` |

### Anwendungsbilder und Prüfeingaben auf 64cd6eef

Arduino und Native unterscheiden sich auf RF1000, RF2000,
RF2000v2 und RF2000-X44 um 537, 487, 651 und 519 Bytes.
Alle Unterschiede wurden im Bauvergleich zugeordnet. X44 hat
248.392 Byte Flash und 5.602 Byte statisches SRAM. Die folgenden
ELF- und HEX-Werte betreffen die Anwendung ohne Bootloader.

| Board | Bauweg | ELF SHA-256 | HEX SHA-256 |
|---|---|---|---|
| RF1000 | Arduino | `dd7de73bee72e08068d389f79be9a85f50618dc7fb09c881231c105c356b1b07` | `9ee1e28fa93ca582d551b32467a9e5d565870c3dc9cbbd814d9b3d3e1d8bef20` |
| RF1000 | Native | `1777797cb7629cb8a9e6afe5c11ada30a6293ec0ca4a5a047ae31b3946293f08` | `80037f52697fa45e847cafeb8ab6ab5f0d00da8d4a92886599ea09da8a69955e` |
| RF2000 | Arduino | `ae3bcf6cd8ef335955499637e816d8747955397bc3b91779454328899d6eb1c0` | `5799527917c9b87100fe416e44246df6bf0cf6dea2d0e05582979c72885a22c7` |
| RF2000 | Native | `de7d36483497aef93f0a707989a4f64e4fa27033ea0129f0ece5c8c39b22b798` | `e1bde7e7df29fae0fe90251b830b8c4c06ebc112d247885109baa1077c2491c6` |
| RF2000v2 | Arduino | `c11d0f2c28fd47cde879689353e36dc77bd42af09a2abb1cd6be172918d924c2` | `818645e76029fff7ac1a26c1bfa567f51e31bbb21fdd04fb0f18ffffc3d674db` |
| RF2000v2 | Native | `6a098bac1fec68ba8df5e7259dc191a6df45151f5f59dc247db78121e620b8f2` | `30ecf135bcdf5a003ff21690e80bbf4cf9f8f06c4edc974a4545d74951a8e78c` |
| RF2000-X44 | Arduino | `b324bad2661b31782bf024d73192efb81e17c0f8624a6db87d28c78119c7ffcb` | `1866fda3f3aae5936a467e21ac00f593881b38000c15f6ed9e91cda32387e326` |
| RF2000-X44 | Native | `5c704fa8b53112f81477370478699d13b00dca715f2a490010f562a0a8ae2297` | `29edb6ecd394d81ed64cf595401eda3211c029630eba67da44236d56fe3102ae` |

| Prüfeingang | SHA-256 |
|---|---|
| Arduino `summary.json` | `11d6146c04cb6a9901a3ec9177cdf2095146f821d6476467fe743e03d91ce34b` |
| Arduino `a73-linked.json` | `30f12250d0d24816540b1932c1830d5269a736553758c4c9a5f2165702e26cac` |
| Arduino `task0032/irq-cpu.json` | `3ed2956ddfc80b5bc141662f9e02ea1f9e63c79a68290843dd2702c4375264a1` |
| Arduino `task0032/advance-service.json` | `41d02c1f0d65a330a77f1ba6534b519236326933c80f9a0461d7e1aa01bbefd8` |
| Arduino `task0032/linked-advance-debt.json` | `9568f752f9b526f73a55347e2cb462982deadfb0e324e8ff3e33b7b0419ffe37` |
| Arduino `task0032/joint-chain-window.json` | `9d660b131fa1c72e278870eeb097f83a3680f0d1d87a5f4cb604d2929af76fa5` |
| Arduino `task0032/mesh-live-source.zip` | `82ace42848aeb52bb113a0fa75bc23490388faaecc9e73d2a0ffced465f94660` |
| Arduino `RF2000-X44/build/firmware.map` | `088754cec0ae8057dda3f949650eee59aa2badc9bb79a0501d2fdb18eb6105b0` |
| Arduino `RF2000-X44/recovery-text.bin` | `70515e0b1fe9549001801b5a1e9f7636173804b2449b785012ce9f1c2a19ade2` |
| Native `summary.json` | `1475f928eb6efc4da2a910331569c484c9ffcbb1a8026830f2b8919a2aabf1aa` |
| Native `build-comparison.json` | `83c65be029bfaff90db87250abf19a1612d4b737ccef8882f69031f1c3cd7bab` |
| Native `overflow-readiness.json` | `44fdf71788d188ba23247db53e90cd2547fd333eb3f912cb4a3ed9b1f0fef8ac` |
| Native `RF2000-X44/native-input-audit.json` | `4494a7987659740a1f75cadd029016c010ba26e8749c6ddf88bcad823395ae80` |
| Native `RF2000-X44/build/firmware.map` | `e83413bd23689c3ca5fa60cd2a2acd4155451e931dedbd3ff9ddf84a67333854` |
| Native `RF2000-X44/recovery-text.bin` | `72b1393af0ee4147b05d0a014a50fd558decd985f4255e9490084c207b4b640f` |

Für die gemeinsamen Zeitgrenzen gilt der [Abschlussplan](Task0032-abschluss.md).
Geräteprüfung und Freigabe bleiben getrennt.

## Historische Prüfung auf c48c392c

**Nachprüfung vom 29. bis 31.12.2026 für die Builds vom 28.12.2026.** Die Softwareprüfungen
[Arduino #3000](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52395578140/job/162070784726),
[Native #1436](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52395577794/job/162070784690) und
[Simulation #1956](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52395577929) auf
[`c48c392c0f0d8cd2fa074e57079126c48d5ed70c`](https://github.com/Nibbels/Repetier-Firmware/commit/c48c392c0f0d8cd2fa074e57079126c48d5ed70c) bestanden.
Die Simulation führte [archived-linked-costs](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52395577929/job/162070787191)
und [current-compare-phase-clock](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52395577929/job/162070787725)
aus. Die bedingten historischen Zusatzjobs waren übersprungen.
Die Änderung betraf nur die Nachweise. Die Firmware blieb unverändert.
Der Druckertest ist weiterhin zurückgestellt.

[Prüfanleitung, Eingaben und Skripte](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/solo_auto.md) ·
[Stand von H1 bis H4](Task0032.md) · [Bisherige Messungen](Task0032-solo-groups.md) ·
[Aufgaben beider Bauwege](Task0039.md)

## Statusuhren und Timer1 während der X-Bewegung

**30.12.2026 · X44 #2995.** Vier simulierte Fahrten mit 0, 200, 275 und
500 ms Pause vor N238 empfingen jeweils alle 5.734 Bytes.
Die [Statusprüfung](https://github.com/Nibbels/Repetier-Firmware/blob/9b731a28c16ac1c8d808316e41a368e55d5b3a7e/research/task0032-ports/joint/wait_clocks.md) bestätigt 7.144 Zeitabfragen und
zwischen ACK78 und ACK79 je ein `busy: processing`. Die Pausen erzeugten
weder `wait` noch Resend. Von den [5.534 zugeordneten Bytes](https://github.com/Nibbels/Repetier-Firmware/blob/9b731a28c16ac1c8d808316e41a368e55d5b3a7e/research/task0032-ports/joint/wait_margins.md)
je Fahrt lagen bei 275 ms alle 44 aus N238–239 und bei 500 ms alle 110
aus N238–242 hinter dem zugehörigen X-Endpunkt. Nur bei 500 ms kamen
89 Bytes bei leerer Queue. Keine der [84 Heizfreigaben](https://github.com/Nibbels/Repetier-Firmware/blob/9b731a28c16ac1c8d808316e41a368e55d5b3a7e/research/task0032-ports/joint/wait_grants.md)
überlappte ein Paket. Der kleinste Abstand betrug 5.447 Takte.

Von [26 Besuchen offener Paare](https://github.com/Nibbels/Repetier-Firmware/blob/9b731a28c16ac1c8d808316e41a368e55d5b3a7e/research/task0032-ports/joint/wait_visits.md) entfielen 23 auf
[innere X-Schritte](https://github.com/Nibbels/Repetier-Firmware/blob/9b731a28c16ac1c8d808316e41a368e55d5b3a7e/research/task0032-ports/joint/wait_activevisits.md) und drei auf einen Aufruf
bei leerer Queue. Bei allen war TX deaktiviert. Während der 360 tatsächlichen
TX-Dienste an den 14 überwachten Stellen endete kein RX-Byte.

Die [Zeitrechnung](https://github.com/Nibbels/Repetier-Firmware/blob/9b731a28c16ac1c8d808316e41a368e55d5b3a7e/research/task0032-ports/joint/wait_activeall.md) für den [inneren X-Weg](https://github.com/Nibbels/Repetier-Firmware/blob/9b731a28c16ac1c8d808316e41a368e55d5b3a7e/research/task0032-ports/joint/wait_activepath.md)
deckt alle 214 regulären recent-Paare bei 84 TX-Takten bis zur ersten
Empfangslücke ab, sofern COMPA und nächster Timer1 ab TX-Auswahl frühestens
nach 1.186 Takten eingreifen und die übrigen Modellannahmen gelten.
Timer1 kam bei anderen Besuchen bereits nach 232 Takten zurück.
Die [zusätzliche Frist aus dem vorigen E-Dienst](https://github.com/Nibbels/Repetier-Firmware/blob/9b731a28c16ac1c8d808316e41a368e55d5b3a7e/research/task0032-ports/joint/wait_activegap.md)
gilt nur unter ihren eigenen Voraussetzungen. Der ursprüngliche
[Gesamtvergleich](https://github.com/Nibbels/Repetier-Firmware/blob/9b731a28c16ac1c8d808316e41a368e55d5b3a7e/research/task0032-ports/joint/wait_review.md)
und die unabhängige Gegenrechnung bestanden.

### Zwei direkte Sperren

**Beide Kombinationen bei `0xe802` sind für den V2-Referenzauftrag
bis zur ersten abgebauten Empfangslücke bedingt geklärt.** Die
[gemeinsame Prüfung](https://github.com/Nibbels/Repetier-Firmware/blob/38e961aa4bf781154acafbf703b9b5ff0c88fe22/research/task0032-ports/joint/wait_activehistory.md) verbindet 33 Berichte. Die
[lokalen Aussagen für die direkten Sperren](https://github.com/Nibbels/Repetier-Firmware/blob/8ecaa1ff08c9c161d727d969207d3a6d5a73aab5/research/task0032-ports/joint/wait_activeimages.md) gelten auf
Arduino #2995 und #3000 sowie Native #1431 und #1436. Die folgenden
Untersuchungen zur Vorgeschichte und Fortsetzung bleiben an #2995 gebunden.

* **Einstellungen bei `0x1168a`.** Aus den [zulässigen Aufrufern](https://github.com/Nibbels/Repetier-Firmware/blob/8ecaa1ff08c9c161d727d969207d3a6d5a73aab5/research/task0032-ports/joint/wait_activedirect.md)
  führt im geprüften Profil kein Weg zu dieser [Fehlersperre](https://github.com/Nibbels/Repetier-Firmware/blob/8ecaa1ff08c9c161d727d969207d3a6d5a73aab5/research/task0032-ports/joint/wait_activesettings.md).
  Das setzt die tatsächliche Befehlsausführung voraus. Zum Profil gehören
  anfangs leere Queue, Bett aus, keine Selbstkalibrierung, Bedienaktion
  oder aktive Scanfolge und nur M104, M105, M110, M114 und M400 am
  M-Dispatcher. Das Hotend darf heizen.
* **Abschaltung bei `0x27812`.** Nur der Transportstopp aus `0x711a`
  kann im Profil voll abschalten. Bei mindestens 640 Takten Byteabstand,
  erstem Byteende während TX ohne älteren Rückstand und den
  [gemeinsamen Bedingungen](https://github.com/Nibbels/Repetier-Firmware/blob/8ecaa1ff08c9c161d727d969207d3a6d5a73aab5/research/task0032-ports/joint/wait_activepair.md) reicht ein nächster Timer1 ab
  Takt 1.247. Darin enthalten sind I = 36 ohne erneute Freigabe und
  COMPB und Überlauf frühestens ab 1.532. Auf allen 10.196 gemeinsamen
  Phasen ergibt sich mit [Z-Probe](https://github.com/Nibbels/Repetier-Firmware/blob/8ecaa1ff08c9c161d727d969207d3a6d5a73aab5/research/task0032-ports/joint/wait_activereturn.md) und [Heizuhr](https://github.com/Nibbels/Repetier-Firmware/blob/8ecaa1ff08c9c161d727d969207d3a6d5a73aab5/research/task0032-ports/joint/wait_activelease.md)
  für die erste Lesung höchstens 84 + 487 + 675 + 33 = **1.279 Takte**.
  Die vierte RX-Rückkehr liegt spätestens bei 2.474. Bei Timer1 ab
  1.246 reicht diese Rechnung nicht mehr.
  Ein erreichbarer Verlust ist damit nicht belegt.
* **Z-Ziel bereits erreicht.** Bei [gleichem Z-Soll und Z-Ist](https://github.com/Nibbels/Repetier-Firmware/blob/8ecaa1ff08c9c161d727d969207d3a6d5a73aab5/research/task0032-ports/joint/wait_activesettled.md)
  nach dem X-Schritt darf Timer1 sofort wieder eintreten. Der alte Rest
  sinkt auf 217 Takte. Für alle vier vollen Abschaltgründe erfolgt die
  erste Lesung spätestens bei 1.279 und die dritte Rückkehr bis 1.498.
  Das gilt unter den dort genannten Bedingungen auch bei zwei aktiven
  Heizungen. Ein ruhender Motor allein belegt die Gleichheit nicht.

Bei der bisherigen gemeinsamen Frist 1.465 für Timer1 und COMPA
sind damit im Profil auch zusammen mit `0x27810` alle drei Sonderfälle
erfasst. Für die direkte CLI bei `0x27812` greift zusätzlich der
folgende Ausschluss des ersten Transportfehlers. Andere Vorgeschichten
verlangen weiterhin eine eigene Rechnung. Der [erste TX](https://github.com/Nibbels/Repetier-Firmware/blob/8ecaa1ff08c9c161d727d969207d3a6d5a73aab5/research/task0032-ports/joint/wait_activefirst.md)
muss im selben Timer1 bereits vor den letzten beiden Öffnungen liegen,
wenn UDRIE0 durchgehend aktiv ist und UDR binnen 640 Takten frei wird.
Die [Variante mit vorherigem COMPB](https://github.com/Nibbels/Repetier-Firmware/blob/8ecaa1ff08c9c161d727d969207d3a6d5a73aab5/research/task0032-ports/joint/wait_activegrid.md) hat eigene Fristen.

#### Empfang von G28 bis zum letzten V2-Paket

**30.12.2026 · H2.** In den vier vollständigen Druckfahrten lieferte
die UART alle Bytes. Für den festen Start auf Arduino #2995 sind
die UDR-Fristen beider ASCII-Blöcke und der ersten fünf V2-Pakete
unter den jeweiligen Eingangsbedingungen belegt. Mit dem Timer1-Verlauf
bis N19, den [Eingangsbedingungen für N15](#vom-wecken-bis-zur-aktivierung-von-n15)
und der [Beschleunigung von N15](#beschleunigung-von-n15-und-empfang-bis-n44)
sind die ersten 660 V2-Bytes bis N44 abgedeckt. Mit den
[gebundenen Rückkehrpunkten bis N16](#gemeinsame-lesefrist-von-n45-bis-n61)
und dem [Raster von N17 bis N19](#empfang-im-raster-von-n17-bis-n19)
reicht die Rechnung in allen vier Sendefolgen bis Ende N65.
Die [Fortsetzung ab N66](#temperaturdienst-und-empfang-von-n66-bis-n106)
reicht bis Ende N106. Der [gemeinsame Abschnitt bis N237](#gemeinsamer-empfang-von-n107-bis-n237)
umfasst 4.906 Bytes. Die [vier Eingänge nach der Pause](#vier-eingänge-ab-n238)
führen zu weiteren 760 Bytes je Fahrt. Damit sind für Arduino #2995
**alle 5.666 V2-Bytes je Referenzfahrt bedingt abgedeckt**.
Die Eintrittszustände sind teilweise an spätere Beobachtungen gebunden.
Der durchgehende Nachweis für andere Zeitlagen bleibt offen.

**Vollständige Fahrten.** Für 0, 200, 275 und 500 ms Pause vor N238
stimmen die [Hauptspuren beider Arduino-Programme](https://github.com/Nibbels/Repetier-Firmware/blob/928d2f3b610aca589d5f5f0e5727ab9db1d80895/research/task0032-ports/joint/wait_rxbuild.md)
#2995 und #3000 einschließlich der [RX-Auswahlen](https://github.com/Nibbels/Repetier-Firmware/blob/928d2f3b610aca589d5f5f0e5727ab9db1d80895/research/task0032-ports/joint/wait_rxwindow.md)
überein. Je Fahrt sind es vier Bytes G28 mit LF, 64 weitere ASCII-
und 5.666 Binärbytes. Der [Vergleich der 22.936 Intervalle](https://github.com/Nibbels/Repetier-Firmware/blob/928d2f3b610aca589d5f5f0e5727ab9db1d80895/research/task0032-ports/joint/wait_rxchain.md)
je Programm zeigt, warum ein scheinbares Alter von 1.327 Takten bei
Zeichen 58 ausscheidet. Das vorige Byte muss mindestens 640 Takte
früher enden. Für Zeichen 58 bleiben dann 687 Takte. Das Maximum
über alle Lesungen beträgt mit einem Vorgänger 957, mit zwei 948
Takte. Das setzt dieselben Interruptentscheidungen voraus.
Für #2995 gilt die [Timer5-Frist](https://github.com/Nibbels/Repetier-Firmware/blob/928d2f3b610aca589d5f5f0e5727ab9db1d80895/research/task0032-ports/joint/wait_rxlease.md) vom Start der Uhr
bis zum Ende aller vier Fahrten. Bei 88, 89, 89 und 91 Erneuerungen
beträgt der kleinste Abstand zur Schutzgrenze 1.463.422 Takte.
Die Watchdog-Bedienung selbst ist damit nicht überprüft.

**Geänderte Empfangszeiten.** Auf #2995 startete der zweite Block
nach G28 mit jedem [Versatz von −320 bis +319 Takten](https://github.com/Nibbels/Repetier-Firmware/blob/928d2f3b610aca589d5f5f0e5727ab9db1d80895/research/task0032-ports/joint/wait_rxshift.md).
Alle 40.960 Bytes gelangten in der richtigen Reihenfolge in den Ring.
Der Höchstwert von 961 Takten bis UDR0 trat bei Zeichen 25 und
Versatz +148 auf. Bis 1.280 bleiben 319 Takte. Beim letzten RX
war M104 in 507 Fällen bereits aufgerufen, in 133 noch nicht.
Der Lauf endet hier. Für den weiteren Übergang zu N15 darf der
veränderte Zustand nicht stillschweigend durch den ursprünglichen
ersetzt werden.

**Erste mögliche Verspätung.** Im Startprofil auf #2995 liegen
die vier [G28-Grenzen](https://github.com/Nibbels/Repetier-Firmware/blob/928d2f3b610aca589d5f5f0e5727ab9db1d80895/research/task0032-ports/joint/wait_rxstart.md) bei 1.210, 1.047, 1.047
und 577 Takten. Im zweiten Block folgt vor N14-LF plus 1.279
[noch kein nominaler Schritt](https://github.com/Nibbels/Repetier-Firmware/blob/928d2f3b610aca589d5f5f0e5727ab9db1d80895/research/task0032-ports/joint/wait_rxascii.md). Bis dahin kann
höchstens der erste Warteeintrag ausscheiden. Die [Z-Korrektur](https://github.com/Nibbels/Repetier-Firmware/blob/928d2f3b610aca589d5f5f0e5727ab9db1d80895/research/task0032-ports/joint/wait_rxwarm.md)
darf weiterlaufen. Bei 640 Takten je Byte, der festen Referenzphase
und bis dahin pünktlichem Empfang kann unter den [Timer0-Diensten](https://github.com/Nibbels/Repetier-Firmware/blob/928d2f3b610aca589d5f5f0e5727ab9db1d80895/research/task0032-ports/joint/wait_rxpoll.md)
nur B25472 eine ADC-Serie veröffentlichen. Die [Vordergrundrechnung](https://github.com/Nibbels/Repetier-Firmware/blob/928d2f3b610aca589d5f5f0e5727ab9db1d80895/research/task0032-ports/joint/wait_rxfront.md)
berücksichtigt auch die zu Beginn laufenden Sperren. Die
[gemeinsame Prüfung](https://github.com/Nibbels/Repetier-Firmware/blob/928d2f3b610aca589d5f5f0e5727ab9db1d80895/research/task0032-ports/joint/wait_rxreview.md) bindet elf Ergebnisse
einschließlich der Vorgeschichte.

**Zeitlage von Timer1.** Für die [durchgehende RX-Anforderung](https://github.com/Nibbels/Repetier-Firmware/blob/928d2f3b610aca589d5f5f0e5727ab9db1d80895/research/task0032-ports/joint/wait_rxbusy.md)
bleibt ein erster Fehler ab dem dritten wartenden Byte ausgeschlossen.
Im engeren Profil gelten insbesondere die geprüfte Ausgangslage nach
G28, durchgehende Z-Bereitschaft, E und Vorhalt null, COMPA aus,
Bettanforderung null, die Bedingungen für die ruhenden Eingänge,
TX bis 74 Takte ohne Resend-Markierung und acht Takte Eintritt.
Mit [vor dem Byteende fälligen Diensten](https://github.com/Nibbels/Repetier-Firmware/blob/928d2f3b610aca589d5f5f0e5727ab9db1d80895/research/task0032-ports/joint/wait_rxcarry.md) blieben
zunächst 26 und fünf Positionen offen.

Nach dem [dritten Z-Korrekturschritt](https://github.com/Nibbels/Repetier-Firmware/blob/928d2f3b610aca589d5f5f0e5727ab9db1d80895/research/task0032-ports/joint/wait_rxepoch.md) sind noch zehn
Schritte offen. Der vierte kann frühestens 42.014 Takte nach dem
dritten kommen. Für die ersten sechs Leerlaufentscheidungen liefert
die [gemeinsame Zeitrechnung](https://github.com/Nibbels/Repetier-Firmware/blob/928d2f3b610aca589d5f5f0e5727ab9db1d80895/research/task0032-ports/joint/wait_rxtimeline.md) maximal 2.667 Takte
ab dem Timer1-Flag bis RETI. Sie schließt Position 7 beim zweiten
wartenden Byte aus. Auch bei [teilweise veröffentlichter Queue](https://github.com/Nibbels/Repetier-Firmware/blob/928d2f3b610aca589d5f5f0e5727ab9db1d80895/research/task0032-ports/joint/wait_rxarm.md)
gilt für den Dienst bei +17.994 ein frühester Folgetermin von +19.995.
Das deckt Position 30 beim ersten und 33 beim zweiten wartenden Byte.
Für die 33 begann der Rückstand schon 155 Takte vor diesem frühesten
Folgetermin. Damit konnte der laufende Timer1 noch keinen alten
Restauftrag aus dem ersten Warmup fortsetzen.

**Temperaturdienst und ADC.** Vor der Blockfreigabe sind alle
[65 Temperaturticks](https://github.com/Nibbels/Repetier-Firmware/blob/febdf64916910c34ee080edc88f7d0d6cab60fad/research/task0032-ports/joint/wait_rxtick.md) verbraucht. Im verbleibenden
Fenster kann der Zähler selbst mit den kürzesten Dienstzeiten nur
bis 296 von 391 steigen. Damit entfällt im angegebenen Profil die
[Interruptsperre für die Heizfreigabe](https://github.com/Nibbels/Repetier-Firmware/blob/febdf64916910c34ee080edc88f7d0d6cab60fad/research/task0032-ports/joint/wait_rxgrant.md) bei `0xe438`. M104 S210
darf den Sollwert ändern. Die Sperre beim Rücknehmen einer
Heizanforderung bleibt in der Rechnung. Der leere aktive Zeiger
begrenzt die Sperre beim [Druckschutz](https://github.com/Nibbels/Repetier-Firmware/blob/febdf64916910c34ee080edc88f7d0d6cab60fad/research/task0032-ports/joint/wait_rxnull.md) auch für
beide Druckentscheidungen. Position 12 als erstes wartendes Byte
ist so mit höchstens 1.279 Takten abgedeckt.

Für [zwei wartende Bytes bei B25472](https://github.com/Nibbels/Repetier-Firmware/blob/febdf64916910c34ee080edc88f7d0d6cab60fad/research/task0032-ports/joint/wait_rxadc.md) reichen bei
Position 57 höchstens 1.279, bei 59 höchstens 1.278 Takte bis UDR0.
Für die 59 zählt bei zwei noch laufenden oder wartenden Diensten
bereits die seit dem Überlauf vergangene Zeit. Im Timer1 mit
Z-Impuls kann die Ausweichrechnung bei `0x31090` nicht hinzukommen.
So genügen bei drei verdrängten Öffnungen 925 statt 932 eigene
Takte bis RETI. Der [gemeinsame Prüfer](https://github.com/Nibbels/Repetier-Firmware/blob/febdf64916910c34ee080edc88f7d0d6cab60fad/research/task0032-ports/joint/wait_rxseal.md) bindet diese
Bedingungen an die vorherige Rechnung für Leerlauf und Warmup.

**Vom zweiten zum ersten wartenden Byte.** Nach der obigen
Rechnung standen noch 14 Positionen beim ersten und eine beim
zweiten wartenden Byte aus. Im [erneuten Kaltstart mit G28](https://github.com/Nibbels/Repetier-Firmware/blob/956dd616a2d2a081ccc2ab96fbd4980dbfdf080b/research/task0032-ports/joint/wait_rxstop.md)
ist das Bit für den periodischen Funktionsaufruf bei der
Blockfreigabe null. Der Zähler erreicht danach höchstens 58, der
nächste Aufruf erfordert 196. Die [Vordergrundzeiten](https://github.com/Nibbels/Repetier-Firmware/blob/956dd616a2d2a081ccc2ab96fbd4980dbfdf080b/research/task0032-ports/joint/wait_rxfeed.md)
für eine bis drei Öffnungen sinken damit und mit der Prüfung des
DMS-Pfads auf 208, 210 und 212 Takte. Für die
[ADC-Veröffentlichung](https://github.com/Nibbels/Repetier-Firmware/blob/956dd616a2d2a081ccc2ab96fbd4980dbfdf080b/research/task0032-ports/joint/wait_rxpublish.md) reichen 493 statt
517 Takte. Der Zählerstand, PWM 254 und die Umschaltung auf den
nächsten ADC-Kanal bestimmen den Weg.

Für die erste [Timer1-Fortsetzung](https://github.com/Nibbels/Repetier-Firmware/blob/956dd616a2d2a081ccc2ab96fbd4980dbfdf080b/research/task0032-ports/joint/wait_rxorigin.md) ist
+34.835 der früheste Termin. Vorher ist der laufende Timer1 entweder
weiterhin im Leerlauf oder prüft einen Warteeintrag. Der
[gemeinsame Prüfer](https://github.com/Nibbels/Repetier-Firmware/blob/956dd616a2d2a081ccc2ab96fbd4980dbfdf080b/research/task0032-ports/joint/wait_rxpair.md) deckt damit die ersten
Bytes 31, 32, 37, 38, 43, 44, 45, 50 und 51 ab. Bei 58 als zweitem
Byte bleibt in der bisherigen Rechnung nur eine Fortsetzung mit
drei belegten Stellen und bestandener Zeitprüfung. Der Endschalter
kann den Schritt noch verhindern. Dann wird die Stufe auf 15
zurückgesetzt. Bei einer Flanke beginnt die Frist der nächsten
Korrektur neu.

| Herkunft der laufenden Fortsetzung bei Ende von 57 | Höchstens so viele Takte bis UDR0 ab Ende von 58 |
|---|---:|
| Ausgeschiedener Warteeintrag | 1.254 |
| Geteilter Leerlauf mit regulärem Termin | 1.235 |
| Geteilter Leerlauf mit angehobenem TOP | 1.242 |

Die drei Grenzen gelten für den Fall mit drei belegten Stellen.
Für weniger Belegungen bleibt die bisherige Grenze von 1.279
bestehen. Beim geteilten Leerlauf zählt die Rechnung ältere RX
und TX über beide Timer1-Aufrufe hinweg. Die simulierten
Startverschiebungen liefern dafür keine allgemeine Zeitgarantie.

**Abschluss der beiden ASCII-Blöcke im festen Modell.**
Der [gemeinsame Prüfer](https://github.com/Nibbels/Repetier-Firmware/blob/b5cadc5e51939cb93001fea837df8431fe9421e6/research/task0032-ports/joint/wait_rxprefix.md) bindet 14 Berichte, darunter
die vier Lesungen von G28 und den vollständigen Rückstand im
64-Byte-Block. Für die letzten fünf Positionen als jeweils erstes
wartendes Byte gelten folgende Grenzen ab Byteende.

| Position ab M104 | Obergrenze bis UDR0 | Höchster simulierter Wert |
|---|---:|---:|
| 56 | 1.130 | 394 |
| 57 | 1.270 | 321 |
| 58 | 1.264 | 732 |
| 63 | 1.276 | 527 |
| 64 | 1.276 | 424 |

Bei 57 liegt die letzte Auswahl im [frühen Timer1](https://github.com/Nibbels/Repetier-Firmware/blob/b5cadc5e51939cb93001fea837df8431fe9421e6/research/task0032-ports/joint/wait_rxphase.md)
spätestens bei +35.645. Bis RETI reichen +36.124, vor Überlauf und
COMPB. Die [ADC-Teilsumme](https://github.com/Nibbels/Repetier-Firmware/blob/b5cadc5e51939cb93001fea837df8431fe9421e6/research/task0032-ports/joint/wait_rxsample.md) begrenzt B25472 auf
489 Takte. Für 63 und 64 greift der [Heizrahmen](https://github.com/Nibbels/Repetier-Firmware/blob/b5cadc5e51939cb93001fea837df8431fe9421e6/research/task0032-ports/joint/wait_rxframe.md)
bei ausgeschalteter Bettanforderung. Andere Rückstände erreichen
die vollen 1.279 Takte. Beim [blockierenden Sender](https://github.com/Nibbels/Repetier-Firmware/blob/b5cadc5e51939cb93001fea837df8431fe9421e6/research/task0032-ports/joint/wait_rxtx.md)
fehlen mindestens 786 Takte für den ersten Fehler in diesem Fenster.

Im [Vergleich von #2995 und #3000](https://github.com/Nibbels/Repetier-Firmware/blob/b5cadc5e51939cb93001fea837df8431fe9421e6/research/task0032-ports/joint/wait_rxcurrent.md) stimmen für
73.728 Folgen der Z-Endschalter- und Richtungsabfragen alle
4.718.592 Lesealter je Bild überein. Das Maximum von 954 Takten
liegt bei Zeichen 44. Die 640 Startverschiebungen und die freien
Pinentscheidungen wurden getrennt geprüft. Die statischen Grenzen
gelten weiterhin für das verknüpfte Bild #2995.

#### Vom ASCII-Vorlauf zu N15

Der [Referenzhost](https://github.com/Nibbels/Repetier-Firmware/blob/38e961aa4bf781154acafbf703b9b5ff0c88fe22/research/task0032-ports/joint/wait_activeascii_host.md) verlangt für N15 sieben
Befehlsaufrufe und einen Mindestabstand. Er wartet nicht ausdrücklich
auf das unnummerierte `ok` für N14 M110. Das erste Byte von N15 endet
frühestens 250.641 Takte nach dem letzten ASCII-Byte. Bei regulärer
Verarbeitung bis M114 passen selbst zwölf verbliebene ASCII-Bytes und
fünf V2-Pakete mit **122 Bytes** in den Ring. In allen vier Fahrten
endete das `ok` auf der Leitung vor der Freigabe von N15.

Zwischen den beiden maßgeblichen Schleifenköpfen ruft jeder regulär
zurückkehrende Weg die Eingabepumpe auf. Ist der Leser frei und der
Empfang bisher fehlerfrei, kann er den vollständigen Rest von N14
verarbeiten. Der [verknüpfte Parser](https://github.com/Nibbels/Repetier-Firmware/blob/38e961aa4bf781154acafbf703b9b5ff0c88fe22/research/task0032-ports/joint/wait_activeascii.md) bestand 1.536
vorbereitete Ausschnitte der acht Zeilen sowie die Gegenproben mit
voller Befehlsqueue. Unter den angegebenen Dienstbedingungen reichen
für Teilzeilen sechs bzw. acht Millisekunden. Die [Bewegungsprüfung](https://github.com/Nibbels/Repetier-Firmware/blob/38e961aa4bf781154acafbf703b9b5ff0c88fe22/research/task0032-ports/joint/wait_activesize.md)
verwendet jetzt den vom AVR gelesenen Wert von `X9.4`. Der Unterschied
von einer darstellbaren Stufe zur direkten Rundung ändert weder die
1.432 Ausgangsschritte noch die Ergebnisse der 256 Bewegungsbefehle.

Unter den [Senderbedingungen](https://github.com/Nibbels/Repetier-Firmware/blob/b5cadc5e51939cb93001fea837df8431fe9421e6/research/task0032-ports/joint/wait_rxhandoff.md) bis zur Hostfreigabe
C bei 120.474.342 endet der letzte leere TX spätestens bei C + 10.609.
Bis zum ersten V2-Byteende bleiben 31 Takte. Die engere Rechnung für
offene ASCII-Zeilen ergibt drei und sechs Millisekunden. Die Bedingungen
für Leser, Ausgabe und Dienste bleiben erforderlich.

#### Vom ersten V2-Byte bis zur zweiten ADC-Veröffentlichung

Mit noch offener Z-Korrektur genügen für die [ersten beiden Bytes](https://github.com/Nibbels/Repetier-Firmware/blob/b5cadc5e51939cb93001fea837df8431fe9421e6/research/task0032-ports/joint/wait_rxv2.md)
1.243 und 1.255 Takte. Im gebundenen Vorlauf sind bei C Ziel und Ist
der Korrektur null. Zwischen M und C genügen 78 der 81 Timer1-Aufrufe,
um [den Wartezähler abzubauen](https://github.com/Nibbels/Repetier-Firmware/blob/b5cadc5e51939cb93001fea837df8431fe9421e6/research/task0032-ports/joint/wait_rxmove.md#leerlauf-vor-c). Damit stehen
vier Warteeinträge vor dem ersten nominalen Schritt. Die
[Antwortrechnung](https://github.com/Nibbels/Repetier-Firmware/blob/b5cadc5e51939cb93001fea837df8431fe9421e6/research/task0032-ports/joint/wait_rxreply.md) behandelt alle 254 Folgefreigaben.
Vor der Veröffentlichung von ACK15 oder der Ausführung von N15 liegen
mindestens 1.362 Takte nach dessen letztem Byteende.

Der [Speichervergleich](https://github.com/Nibbels/Repetier-Firmware/blob/b5cadc5e51939cb93001fea837df8431fe9421e6/research/task0032-ports/joint/wait_rxstate.md) bestätigt im simulierten
Vorlauf 149 Planerbytes sowohl bei C als auch beim Planereintritt
von N15. Der Schreibplatz ist 16, die Druckphase 1 und der
Wartezähler null. Beim Eintritt in die erste Entnahme stehen vier
Warteeinträge im Ring. Beim erneuten Freigeben von Timer1 sind es
drei und es bleiben 67.232 Takte.

| Umfang auf #2995 | Nachweis und Grenze |
|---|---|
| [N15 bis N19](https://github.com/Nibbels/Repetier-Firmware/blob/b5cadc5e51939cb93001fea837df8431fe9421e6/research/task0032-ports/joint/wait_rxnext.md) | 327 Fenster über alle Paketgrenzen. Höchstens 1.276 Takte je Byte bei ausgeglichener Korrektur, ruhenden Tasten und bis zu 74 Takten TX-Rest. |
| [Erster Kredit](https://github.com/Nibbels/Repetier-Firmware/blob/b5cadc5e51939cb93001fea837df8431fe9421e6/research/task0032-ports/joint/wait_rxgap.md) | Abstände ab 640 Takten bis zum Byteende C + 97.754. Ganz N20 ist enthalten, wenn das LF von ACK15 bis C + 83.034 ausgeschoben ist. |
| [B26912](https://github.com/Nibbels/Repetier-Firmware/blob/b5cadc5e51939cb93001fea837df8431fe9421e6/research/task0032-ports/joint/wait_rxlate.md) | 495 Takte für die ADC-Veröffentlichung. Die erste Entnahme samt Rückkehr bis C + 98.080 würde genügen. |
| [Zeitfenster mit dem Timer1-Vorlauf bis N19](https://github.com/Nibbels/Repetier-Firmware/blob/b5cadc5e51939cb93001fea837df8431fe9421e6/research/task0032-ports/joint/wait_rxcredit.md) | Die erste Entnahme endet bei C + 71.976. Bei B26912 bleibt Timer1 aus. Einschließlich [B26937](https://github.com/Nibbels/Repetier-Firmware/blob/b5cadc5e51939cb93001fea837df8431fe9421e6/research/task0032-ports/joint/wait_rxcomp.md) reichen die Grenzen bis zum Byteende C + 228.826. |

Für die letzte Zeile sind die 24 bis C + 80.400 abgeschlossenen
Timer1-Aufrufe gebunden. Ohne Entnahme gäbe es bis C + 79.974 einen
weiteren. Erst danach wird die Paketfolge zugeordnet. Die vier
Fahrten enthalten 208 V2-Bytes in diesem Fenster. Das elfte Byte
von N24 endet bei C + 229.320. Seine Lesefrist reicht bereits über
B26944 bei C + 230.106 hinaus. Bei anderen Kreditzeiten gilt der
zeitliche Schnitt, die Paketposition kann sich verschieben.

#### Bis zum ersten regulären Bewegungsvergleich

Mit der ersten Entnahme sind alle vier Warteeinträge sichtbar.
Die [Prüfung der Wartezeiten](https://github.com/Nibbels/Repetier-Firmware/blob/a7cf9a321e9b412f3aa4c7d6a7e9ed47bdaea4da/research/task0032-ports/joint/wait_rxperiods.md) deckt 6.160 Fälle
aus Ringlage, Schwelle und Belegung ab. Die Entnahmevergleiche
liegen bei C + 71.150, 171.151, 271.152 und 371.153. Zwischen diesen
Aufrufen und ihren Fortsetzungen liegen die Empfangsfenster von
B26912, B26944 und B26976. Auch beim vollen ADC-Preis von 517 Takten
genügen bis zur ersten UDR-Lesung dort 1.020 Takte. Das deckt in
den vier Fahrten N15 bis N27 ab.

Der [Temperaturtick bei B26979](https://github.com/Nibbels/Repetier-Firmware/blob/a7cf9a321e9b412f3aa4c7d6a7e9ed47bdaea4da/research/task0032-ports/joint/wait_rxwaiting.md) kann bei C + 373.466
die Temperaturverwaltung wieder freigeben. Die Rechnung mit der
längeren Vordergrundsperre berücksichtigt den 85 Takte langen
Überlauf und den Ausgleich bei B27000. Nach dem letzten COMPB
im Fenster reichen zunächst 583 und dann 499 Takte bis UDR0.

| Bezug zu C | Takte | Folgerung im geprüften Profil |
|---|---:|---|
| Ende der Rechnung vor dem ersten Vergleich | +470.654 | Fristgerechte Lesung vor der Bewegung |
| Byte sieben von N29 in allen vier Fahrten | +470.374 | Lesung bis +470.873 und RX-Rückkehr bis +470.922 |
| Byte acht von N29 in allen vier Fahrten | +471.014 | Lesefrist überlappt den ersten Vergleich |
| Erster möglicher regulärer Vergleich | +471.154 | 140 Takte nach Byte acht |

#### Vom Wecken bis zur Aktivierung von N15

**Unter den folgenden Bedingungen halten Byteenden bis C + 942.889
die Frist ein.** Das sind 462 V2-Bytes in den vier Sendefolgen.
Die Übertragung auf andere Paketzeiten erfordert weiterhin mindestens
640 Takte Abstand und die gleichen Zustandsbedingungen auf #2995.

1. Bei der [Rückkehr nach N15](https://github.com/Nibbels/Repetier-Firmware/blob/d27b297022b73a16081946e54ef2c177379547b8/research/task0032-ports/joint/wait_rxwakeup.md) liegen drei Warteeinträge
   vor dem ersten echten Segment mit 1.402 X- und vier E-Schritten.
   XYZ sind bereit. Der erste reguläre Vergleich fordert E0 an.
   Selbst mit laufender Temperaturverwaltung sind alle Bytes von
   N29 abgedeckt.
2. Für den weiteren Verlauf gilt zusätzlich die [vollständige Rückkehr
   nach B26979](https://github.com/Nibbels/Repetier-Firmware/blob/d27b297022b73a16081946e54ef2c177379547b8/research/task0032-ports/joint/wait_rxwakecut.md). Der [Wecknachweis](https://github.com/Nibbels/Repetier-Firmware/blob/d27b297022b73a16081946e54ef2c177379547b8/research/task0032-ports/joint/wait_rxsettle.md)
   umfasst 105 COMPB, vier ADC-Veröffentlichungen, einen Heizrahmen
   und 26 Überläufe. Bis zur ersten Lesung genügen 1.256 Takte.
   Das nächste Vergleichsflag darf sich durch die Zählerprobe
   verschieben. Die genaue Anzahl der Versuche ist keine Eingabe.
3. [Die Aktivierung](https://github.com/Nibbels/Repetier-Firmware/blob/d27b297022b73a16081946e54ef2c177379547b8/research/task0032-ports/joint/wait_rxengage.md) setzt den aktiven Zeiger, ohne
   bereits einen Schritt auszulösen. Für den anschließenden
   [Vordergrund](https://github.com/Nibbels/Repetier-Firmware/blob/d27b297022b73a16081946e54ef2c177379547b8/research/task0032-ports/joint/wait_rxmotionfg.md) kosten zwei verdrängte Öffnungen
   bis zu 502 Takte. Das nächste Timer1-Flag ist ab +944.809 und
   bis +954.646 fällig. Die erste Lesung im Übergang kostet
   höchstens 1.184 Takte.
4. Die [Z-Korrektur von N15](https://github.com/Nibbels/Repetier-Firmware/blob/d27b297022b73a16081946e54ef2c177379547b8/research/task0032-ports/joint/wait_rxwakez.md) bleibt im Profil an allen
   1.403 X-Positionen ausgeglichen. Der Nachweis endet mit dem
   Eintragswechsel. N36 beginnt in den vier Fahrten mit dem
   Byteende +966.023.

#### Beschleunigung von N15 und Empfang bis N44

**Im Referenzprofil auf Arduino #2995 gilt die UDR0-Frist bis
C + 1.973.082.** Das umfasst 660 Bytes in 30 V2-Paketen N15 bis
N44. C ist 120.474.342. Der frühere Vorlauf und seine Bedingungen
bleiben notwendig. Insbesondere gelten der belegte Ring, freie
X-Fahrt, keine Bedienaktion, Pause, Abschaltung oder fremde
E-Freigabe sowie intakte Register und Speicherobjekte.

| Zeitraum ab C | Erste Lesung höchstens | Zweite | Dritte | Grundlage |
|---|---:|---:|---:|---|
| +936.000 bis +1.174.362 | 1.221 | 1.561 | 1.700 | [Erste X-Schritte](https://github.com/Nibbels/Repetier-Firmware/blob/2db5264ff22d6470c64295b430cae60c9a672144/research/task0032-ports/joint/wait_rxfirstspan.md) bis N39 |
| +1.162.000 bis +1.973.082 mit Abstand zum ADC | 1.221 | 1.561 | 1.700 | [Alle vier Sendefolgen](https://github.com/Nibbels/Repetier-Firmware/blob/2db5264ff22d6470c64295b430cae60c9a672144/research/task0032-ports/joint/wait_rxnextspan.md) bis N44 |
| +1.162.000 bis +1.973.082 mit gebundenen Hotendwerten | 1.258 | 1.512 | 1.651 | [Beliebige Empfangsphase](https://github.com/Nibbels/Repetier-Firmware/blob/2db5264ff22d6470c64295b430cae60c9a672144/research/task0032-ports/joint/wait_rxnextspan.md) ab dem Übergang bei +1.162.000 |

Die Zeiten gelten jeweils im genannten Teilfenster ab dem ersten
Byteende einer zusammenhängenden Folge. Die Grenzen sind 1.279,
1.919 und 1.919 Takte. Für frühere Teilfenster gelten die dort
berechneten Werte. Die letzte Lesung kommt vor dem nächsten
möglichen Byteende bei 1.920.

* Beim [ersten X-Schritt](https://github.com/Nibbels/Repetier-Firmware/blob/2db5264ff22d6470c64295b430cae60c9a672144/research/task0032-ports/joint/wait_rxfirstx.md) bucht Timer1 bereits +1.
  Bei eingeschaltetem Advance, unbekannter Richtung und ohne Drain
  bleibt COMPA gesperrt. Die [neutrale Intervallskala](https://github.com/Nibbels/Repetier-Firmware/blob/2db5264ff22d6470c64295b430cae60c9a672144/research/task0032-ports/joint/wait_rxfirstscale.md)
  gilt auch nach neuen DMS-Proben. Für die X-Pfade wurden 1.050
  verknüpfte Ausführungen über die ersten 350 Schritte verglichen.
* Vor dem Feature-Tick können bei zwei ADC-Veröffentlichungen ein
  alter und ein neuer Timer1 rechnerisch zusammen 1.308 Takte bis
  UDR0 ergeben. Am alten Anker reichen aber 4.408 Takte bis zur
  Auswahl. Das folgende Flag liegt mindestens 4.688 Takte entfernt.
  Damit entfällt die gleichzeitige Belastung in diesen Fällen.
* Ab [B27175](https://github.com/Nibbels/Repetier-Firmware/blob/2db5264ff22d6470c64295b430cae60c9a672144/research/task0032-ports/joint/wait_rxnextgrid.md) kommt bis vor B27370 höchstens eine
  [Druckprobe](https://github.com/Nibbels/Repetier-Firmware/blob/2db5264ff22d6470c64295b430cae60c9a672144/research/task0032-ports/joint/wait_rxnextfg.md) zu der bereits vorhandenen hinzu.
  Die Drucksperre verlangt drei. Bei 190 °C gespeichertem Istwert
  und 210 °C Sollwert reichen durch die [DMS- und Planerzweige](https://github.com/Nibbels/Repetier-Firmware/blob/2db5264ff22d6470c64295b430cae60c9a672144/research/task0032-ports/joint/wait_rxfirstrevoke.md)
  170 statt 219 Takte bis zur ersten Vordergrundöffnung.
  Das deckt die sechs weiteren ADC-Veröffentlichungen selbst bei
  altem und frischem Timer1 ab. Für die breitere Rechnung beträgt der
  kleinste gemessene Abstand eines Byteendes zum ADC 24.550 Takte.

#### E-Ausgabe zwischen N44 und N45

**Im untersuchten Zeitfenster von N45 entfällt COMPA.** Die
[vier E-Buchungen](https://github.com/Nibbels/Repetier-Firmware/blob/2db5264ff22d6470c64295b430cae60c9a672144/research/task0032-ports/joint/wait_rxfirste.md) liegen bei X1, X351, X702 und
X1052. Erst [X351](https://github.com/Nibbels/Repetier-Firmware/blob/2db5264ff22d6470c64295b430cae60c9a672144/research/task0032-ports/joint/wait_rxsecondx.md) schaltet COMPA nach 544 bis
632 eigenen Takten frei. Die 822 verknüpften Proben decken die
beiden Startwege und die Folgeschritte bis X487 ab.

Die [Antwortrechnung](https://github.com/Nibbels/Repetier-Firmware/blob/2db5264ff22d6470c64295b430cae60c9a672144/research/task0032-ports/joint/wait_rxsecondservice.md) lässt den Temperaturdienst
ab B27370 zu. Sie setzt wirksame Heizfreigaben und keine fälligen
freigegebenen Heizvergleiche bei der COMPA-Probe voraus. Beide
E-Impulse und das Sperren sind ab TCNT0-Lesung nach spätestens
18.704 Takten abgeschlossen. X362 ist frühestens nach 19.499 möglich.
Der Prüfer liest TCNT0 am Ende des IN. Der Unterschied von einem
Takt kann bei Gleichstand den Vergleich um 64 Takte verschieben.
Die vier Aufzeichnungen und die Obergrenze bleiben unverändert.

Die [Summenrechnung](https://github.com/Nibbels/Repetier-Firmware/blob/2db5264ff22d6470c64295b430cae60c9a672144/research/task0032-ports/joint/wait_rxsecondgap.md) nimmt die geprüfte Paketlage
und höchstens 512 TX-Dienste einschließlich eines laufenden Dienstes
an. In den vier Fahrten sind es jeweils 80. Aus den ACKs und bis zu
100 weiteren veröffentlichten Bytes ergeben sich höchstens 506.
Jeder Unterbrecher zählt über die gesamte Beschleunigung nur einmal.

| Ereignis | Takte ab C |
|---|---:|
| Letztes RETI der ersten E-Ausgabe spätestens | +2.321.960 |
| Erstes Byteende N45 | +2.323.713 |
| Letztes Byteende N45 | +2.337.153 |
| Horizont einschließlich Rückstand | +2.339.072 |
| Nächste E-Buchung frühestens | +2.367.167 |

Für die [Untergrenze ab X488](https://github.com/Nibbels/Repetier-Firmware/blob/2db5264ff22d6470c64295b430cae60c9a672144/research/task0032-ports/joint/wait_rxthirdfloor.md) genügt jeder
produktive X-Pfad mit mindestens 680 eigenen Takten im vollständigen
Timer1-Graphen. Die stärkere [Rechnung zur Konstantfahrt](https://github.com/Nibbels/Repetier-Firmware/blob/9d74f59de87b3301d059eef69725bbf35ecc082d/research/task0032-ports/joint/wait_rxcruisetimer.md)
verschiebt das früheste X702 auf +2.573.249. Die dritte E-Buchung ist
damit auch über den Empfang von N46 ausgeschlossen.

#### Gemeinsame Lesefrist von N45 bis N61

**Die 374 zusätzlichen V2-Bytes halten in allen vier Zeitfolgen
die Lesefrist ein.** Der [gemeinsame Abgleich](https://github.com/Nibbels/Repetier-Firmware/blob/9d74f59de87b3301d059eef69725bbf35ecc082d/research/task0032-ports/joint/wait_rxn16review.md)
verbindet sechs Prüfergebnisse und kontrolliert für jedes Byte
Inhalt, Ankunft, Auswahl, Lesung und Rückkehr. Die statischen
Grenzen gelten für Arduino #2995, C = 120.474.342, unter den
bisherigen Betriebsbedingungen und den unten genannten
Rückkehrzuständen. Die Zeiten der Lesungen zählen ab dem ersten
Byteende einer zusammenhängenden Folge.

| Pakete | Erste Lesung | Zweite | Dritte | Ausschlaggebender Fall |
|---|---:|---:|---:|---|
| N45–46 | 1.259 | 1.517 | 1.656 | [B27456 mit O7493](https://github.com/Nibbels/Repetier-Firmware/blob/9d74f59de87b3301d059eef69725bbf35ecc082d/research/task0032-ports/joint/wait_rxcruisespan.md) |
| N47–48 | 1.253 | 1.511 | 1.650 | [X705 bis vor X913](https://github.com/Nibbels/Repetier-Firmware/blob/9d74f59de87b3301d059eef69725bbf35ecc082d/research/task0032-ports/joint/wait_rxbrakespan.md) |
| N49 | 1.079 | 1.337 | 1.476 | [Bremsphase vor X1052](https://github.com/Nibbels/Repetier-Firmware/blob/9d74f59de87b3301d059eef69725bbf35ecc082d/research/task0032-ports/joint/wait_rxbrakespan.md) |
| N50–55 | 1.248 | 1.505 | 1.644 | [Laufende Temperaturverwaltung](https://github.com/Nibbels/Repetier-Firmware/blob/9d74f59de87b3301d059eef69725bbf35ecc082d/research/task0032-ports/joint/wait_rxbrakehot.md) |
| N56 | 1.253 | 1.511 | 1.650 | [B27936 mit O7613](https://github.com/Nibbels/Repetier-Firmware/blob/9d74f59de87b3301d059eef69725bbf35ecc082d/research/task0032-ports/joint/wait_rxbrakeend.md) |
| N57 | 1.025 | 1.283 | 1.422 | [Vor X1402](https://github.com/Nibbels/Repetier-Firmware/blob/9d74f59de87b3301d059eef69725bbf35ecc082d/research/task0032-ports/joint/wait_rxbrakeend.md) |
| N58–61 | 1.217 | 1.356 | 1.440 | [COMPA während N16](https://github.com/Nibbels/Repetier-Firmware/blob/9d74f59de87b3301d059eef69725bbf35ecc082d/research/task0032-ports/joint/wait_rxn16span.md) |
| Grenze | 1.279 | 1.919 | 1.919 | UDR0 vor dem nächsten Überlauf der Empfangskapazität |

**X488 und B27456.** [X488 erreicht die Zielenergie](https://github.com/Nibbels/Repetier-Firmware/blob/9d74f59de87b3301d059eef69725bbf35ecc082d/research/task0032-ports/joint/wait_rxcruisex.md).
X489 berechnet die 1.072 Takte nochmals. X490 bis X912 verwenden
diesen gespeicherten Abstand ab dem Timeranker. Eine Anhebung
von TOP kann den tatsächlichen Abstand verlängern. Beim [ADC-Termin B27456](https://github.com/Nibbels/Repetier-Firmware/blob/9d74f59de87b3301d059eef69725bbf35ecc082d/research/task0032-ports/joint/wait_rxcruisegrid.md)
kostet das gleichzeitige Zurücksetzen des 39er-Zählers sechs
zusätzliche Takte. Für COMPB und Überlauf genügen zusammen 584.
Am [Schleifenkopf nach X457](https://github.com/Nibbels/Repetier-Firmware/blob/9d74f59de87b3301d059eef69725bbf35ecc082d/research/task0032-ports/joint/wait_rxcruisecut.md) ist die Verwaltung
nach B27370 beendet. Die Isttemperatur von E0
beträgt 190 °C bei 210 °C Soll. Der Druckzähler ist null und
beide E-Impulse sind abgerechnet. Dieser Anschluss
braucht die ältere Zusatzannahme von höchstens 512 TX-Diensten
nicht. Mit dem [Vordergrund](https://github.com/Nibbels/Repetier-Firmware/blob/9d74f59de87b3301d059eef69725bbf35ecc082d/research/task0032-ports/joint/wait_rxcruisefg.md) bleiben 20 Takte
Reserve bis zur ersten Lesefrist (84 + 558 + 584 + 33 = 1.259).

**Letzte zwei E-Buchungen von N15.** Die [COMPA-Folge an X702](https://github.com/Nibbels/Repetier-Firmware/blob/9d74f59de87b3301d059eef69725bbf35ecc082d/research/task0032-ports/joint/wait_rxcruisea.md)
endet vor X706. Der erste der [beiden weiteren Rückkehrpunkte](https://github.com/Nibbels/Repetier-Firmware/blob/9d74f59de87b3301d059eef69725bbf35ecc082d/research/task0032-ports/joint/wait_rxlatercuts.md)
bestätigt die Abschaltung bereits nach X705. Der zweite bindet
X986 in der [Bremsphase](https://github.com/Nibbels/Repetier-Firmware/blob/9d74f59de87b3301d059eef69725bbf35ecc082d/research/task0032-ports/joint/wait_rxbrakex.md) mit reservierter Austrittsrate
987. Für die [Buchung an X1052](https://github.com/Nibbels/Repetier-Firmware/blob/9d74f59de87b3301d059eef69725bbf35ecc082d/research/task0032-ports/joint/wait_rxbrakelate.md) liefert die
[gemeinsame Timerrechnung](https://github.com/Nibbels/Repetier-Firmware/blob/9d74f59de87b3301d059eef69725bbf35ecc082d/research/task0032-ports/joint/wait_rxbraketimer.md) zwei getrennte Grenzen.
Das Flag kommt frühestens bei +3.309.563. Mit der
[Blockrechnung](https://github.com/Nibbels/Repetier-Firmware/blob/9d74f59de87b3301d059eef69725bbf35ecc082d/research/task0032-ports/joint/wait_rxbrakegap.md) und höchstens
[1.198 TX-Diensten mit 86.855 eigenen Takten](https://github.com/Nibbels/Repetier-Firmware/blob/9d74f59de87b3301d059eef69725bbf35ecc082d/research/task0032-ports/joint/wait_rxbraketx.md)
ist die E-Ausgabe spätestens bei +3.489.169 beendet.

**Temperatur, ADC und Z.** Die [Heiz- und Fortschrittsfristen](https://github.com/Nibbels/Repetier-Firmware/blob/9d74f59de87b3301d059eef69725bbf35ecc082d/research/task0032-ports/joint/wait_rxcruiselease.md)
decken beide [Kalender](https://github.com/Nibbels/Repetier-Firmware/blob/9d74f59de87b3301d059eef69725bbf35ecc082d/research/task0032-ports/joint/wait_rxbrakegrid.md) unter ihren Schreiberbedingungen.
Für N50 bis N55 darf die [Temperaturverwaltung](https://github.com/Nibbels/Repetier-Firmware/blob/9d74f59de87b3301d059eef69725bbf35ecc082d/research/task0032-ports/joint/wait_rxbrakefg.md)
noch laufen. Für N56 und N57 gilt nach [X1263](https://github.com/Nibbels/Repetier-Firmware/blob/9d74f59de87b3301d059eef69725bbf35ecc082d/research/task0032-ports/joint/wait_rxbrakecut.md)
wieder die enge Kurve. In jeder Fahrt wartet bei N56 das achte
Byte bereits zehn Takte auf die Lesung des siebten. Beide
Lesungen enden nach zusammen 734 Takten. Die Z-Korrektur
bleibt für alle 1.403 Positionen von N15 sowie die
[32 Positionen von N16](https://github.com/Nibbels/Repetier-Firmware/blob/9d74f59de87b3301d059eef69725bbf35ecc082d/research/task0032-ports/joint/wait_rxjoinz.md) ausgeglichen.

**Richtungswechsel und Advance.** [X1402 aktiviert N16](https://github.com/Nibbels/Repetier-Firmware/blob/9d74f59de87b3301d059eef69725bbf35ecc082d/research/task0032-ports/joint/wait_rxjoin.md).
Die zwei Vorhaltspulse und der [Sperrdienst](https://github.com/Nibbels/Repetier-Firmware/blob/9d74f59de87b3301d059eef69725bbf35ecc082d/research/task0032-ports/joint/wait_rxjoinservice.md)
enden mindestens 379 Takte vor dem nächsten X-Flag. Der
[Schleifenkopf in N16](https://github.com/Nibbels/Repetier-Firmware/blob/9d74f59de87b3301d059eef69725bbf35ecc082d/research/task0032-ports/joint/wait_rxjoincut.md) bindet das erste Flag
bei +4.404.346. Drei Grundschritte und vier Erhöhungen des
Vorhalts starten [sieben weitere Folgen](https://github.com/Nibbels/Repetier-Firmware/blob/9d74f59de87b3301d059eef69725bbf35ecc082d/research/task0032-ports/joint/wait_rxn16.md).
Die kürzeste Periode beträgt 5.269 Takte. Bei wartendem RX genügen
vom Anker des alten Timer1 höchstens 5.050 Takte bis zur Auswahl.
Selbst mit vier Takten Abschlag kann damit kein neuer Timer1
hinzukommen. Die [Leserechnung mit COMPA](https://github.com/Nibbels/Repetier-Firmware/blob/9d74f59de87b3301d059eef69725bbf35ecc082d/research/task0032-ports/joint/wait_rxjoinrx.md)
bleibt auch im möglichen Zusammentreffen bei N58 unter der Grenze.

N61 endet bei +4.611.529. Bis zum frühesten Flag von X1433
bei +4.618.865 verbleiben nach der Leseabfolge 5.417 Takte.

#### Empfang im Raster von N17 bis N19

**N62 bis N65 halten unter den geprüften Voraussetzungen die
Lesefrist ein.** Diese vier Pakete mit 88 Bytes treffen während
der Ausführung von drei früher empfangenen Bewegungen ein. Die
[gemeinsame Rechnung](https://github.com/Nibbels/Repetier-Firmware/blob/e2b9970b739227bdfe1e1c170c9e6238a6c83a6c/research/task0032-ports/joint/wait_rxrasterspan.md) bindet jeweils die
[erste Rückkehr nach der E-Ausgabe](https://github.com/Nibbels/Repetier-Firmware/blob/e2b9970b739227bdfe1e1c170c9e6238a6c83a6c/research/task0032-ports/joint/wait_rxrastercut.md). Die vier
Spuren stimmen an den beobachtbaren Terminen überein. Das
Speicherbild stammt aus dem festen Vorlauf von #2995.

| Bewegung | Pakete | Erste Lesung spätestens | Höchstes gemessenes Einzelalter | Reserve bis zum nächsten Wechsel |
|---|---|---:|---:|---:|
| N17 | N62 | 1.258 | 344 | 63.450 |
| N18 | N63 und N64 | 1.258 | 229 und 295 | 6.947 |
| N19 | N65 | 1.258 | 378 | 51.047 |

**Vier Segmentwechsel.** Beim [Übergang X1433](https://github.com/Nibbels/Repetier-Firmware/blob/e2b9970b739227bdfe1e1c170c9e6238a6c83a6c/research/task0032-ports/joint/wait_rxrasterjoin.md)
übernimmt N17 die erreichte Rate 3.037 trotz gespeichertem
Startwert 3.036. Der Vorhalt steigt von sechs auf sieben.
An X1494 steigt er auf acht. Beide Vorhaltspulse enden vor dem
ersten Schritt der neuen Linie. Dessen Grundbuchung kann noch
mit der Abschaltung zusammentreffen. Die Rechnung lässt dafür
zwei verdrängte Öffnungen und zusammen 376 Takte zu. An X1463
und X1524 bleibt der Vorhalt gleich. Die [inneren Schritte](https://github.com/Nibbels/Repetier-Firmware/blob/e2b9970b739227bdfe1e1c170c9e6238a6c83a6c/research/task0032-ports/joint/wait_rxrasterx.md)
liefern die weiteren E-Buchungen und die Timer1-Abstände.

**Gemeinsamer Ausschluss.** Bei 39 Paaren aus COMPB und Überlauf
schließt die [Rückrechnung vom jüngeren Dienst](https://github.com/Nibbels/Repetier-Firmware/blob/e2b9970b739227bdfe1e1c170c9e6238a6c83a6c/research/task0032-ports/joint/wait_rxrastertail.md)
für die geprüften inneren Schritte eine bestimmte Reihenfolge aus.
Wenn RX beim Ende des alten Timer1 wartet, können die drei
Timer0-Dienste nicht alle erst im neuen Timer1 vor der ersten
Lesung zum Zug kommen. Dafür müsste der neue Timer1 spätestens
4.051 Takte nach dem alten Anker ausgewählt werden. Sein Flag
kommt frühestens nach 4.180 Takten. Die [vier Paketfenster](https://github.com/Nibbels/Repetier-Firmware/blob/e2b9970b739227bdfe1e1c170c9e6238a6c83a6c/research/task0032-ports/joint/wait_rxrastergrid.md)
enthalten ausschließlich solche Paare. Die beiden Folgelesungen
brauchen höchstens 1.571 und 1.655 Takte ab dem ersten Byteende.
Die letzte Tabellenspalte reserviert jeweils volle 1.919 Takte
nach dem letzten Byteende.

**Reichweite.** Die [Rückwärtsplanung](https://github.com/Nibbels/Repetier-Firmware/blob/e2b9970b739227bdfe1e1c170c9e6238a6c83a6c/research/task0032-ports/joint/wait_rxrasterz.md) kann die
Rasterenergien bis N47 im geprüften Profil nicht mehr erhöhen.
Geometrisch bleibt das Z-Ziel bei Y = 0 und Z = 256 bis X = 2.665
ohne Korrektur. X = 2.666 in N102 ergibt erstmals −1. Für weitere
Einträge sind die tatsächlichen Versätze und die Schichtkennung
erneut zu binden.

#### Temperaturdienst und Empfang von N66 bis N106

**Die 41 weiteren Pakete halten unter den geprüften Voraussetzungen
die drei Lesefristen ein.** Das sind 902 weitere V2-Bytes je
Referenzfahrt auf Arduino #2995. Die vier Sendefolgen unterscheiden
sich erst bei der Pause vor N238. Alle Zeiten zählen ab
C = 120.474.342, soweit kein anderer Bezug angegeben ist.

| Empfang | Was die Rechnung verbindet | Größte Grenze der ersten Lesung | V2-Bytes bis dahin |
|---|---|---:|---:|
| [N66–70](https://github.com/Nibbels/Repetier-Firmware/blob/5813903a94c1171f2687f4155353767b6db98b2e/research/task0032-ports/joint/wait_rxpostspan.md) | Temperaturdienst, E-Grundschritt und Rückkehr | 1.250 | 1.232 |
| [N71–72](https://github.com/Nibbels/Repetier-Firmware/blob/5813903a94c1171f2687f4155353767b6db98b2e/research/task0032-ports/joint/wait_rxfastspan.md) | Beschleunigung und schon gesetzte Timerflags | 1.245 | 1.276 |
| [N73–76](https://github.com/Nibbels/Repetier-Firmware/blob/5813903a94c1171f2687f4155353767b6db98b2e/research/task0032-ports/joint/wait_rxlevelspan.md) | Ganzzahlige Rundung des Vorhalts und Ringumlauf | 1.250 | 1.364 |
| [N77–80](https://github.com/Nibbels/Repetier-Firmware/blob/5813903a94c1171f2687f4155353767b6db98b2e/research/task0032-ports/joint/wait_rxnextjoint.md) | Rückkehr nach B28543, Abschaltung mit B und Überlauf | 1.238 | 1.452 |
| [N81–83](https://github.com/Nibbels/Repetier-Firmware/blob/5813903a94c1171f2687f4155353767b6db98b2e/research/task0032-ports/joint/wait_rxdebtspan.md) | Timer3-Umlauf und negativer E-Saldo | 1.165 | 1.518 |
| [N84–90](https://github.com/Nibbels/Repetier-Firmware/blob/5813903a94c1171f2687f4155353767b6db98b2e/research/task0032-ports/joint/wait_rxhighspan.md) | Aktualisierte Austrittsenergien und zwei ADC-Paare | 1.253 | 1.672 |
| [N91–97](https://github.com/Nibbels/Repetier-Firmware/blob/5813903a94c1171f2687f4155353767b6db98b2e/research/task0032-ports/joint/wait_rxrepeatspan.md) | B28934, Wiederholung von N56 und ADC-Termin B29024 | 1.272 | 1.826 |
| [N98–106](https://github.com/Nibbels/Repetier-Firmware/blob/5813903a94c1171f2687f4155353767b6db98b2e/research/task0032-ports/joint/wait_rxmorespan.md) | B29130, zusätzliche leere Empfangspuffer und ADC-Termin B29312 | 1.250 | 2.024 |

**N66 mit B28152.** Nach O7667 bei +5.178.010 und B28152 bei
+5.178.074 endet das erste Byte bei +5.178.333. Die
[Temperaturverwaltung](https://github.com/Nibbels/Repetier-Firmware/blob/5813903a94c1171f2687f4155353767b6db98b2e/research/task0032-ports/joint/wait_rxpostfg.md) darf noch laufen.
Auch mit X1540 und einem E-Grundschritt reichen ab dem Anker
3.957 von mindestens 4.065 Takten. Damit entfällt das
Zusammentreffen eines zurückkehrenden und eines neuen Timer1
in der Wartezeit. Für die erste Lesung reichen 1.212 von 1.279
Takten, für die beiden Folgelesungen 1.424 und 1.563 von jeweils
1.919 Takten. In N66 betrug das größte beobachtete Bytealter
393 Takte. Dieser Messwert ist von der Obergrenze zu trennen.

**Bewegung und E.** Bei N73 lässt die [Öffnung vor der Rundung](https://github.com/Nibbels/Repetier-Firmware/blob/5813903a94c1171f2687f4155353767b6db98b2e/research/task0032-ports/joint/wait_rxlevelx.md)
den positiven E-Puls rechtzeitig zu. Der Vorhalt bleibt auf 22.
Die [Gegenprüfung](https://github.com/Nibbels/Repetier-Firmware/blob/5813903a94c1171f2687f4155353767b6db98b2e/research/task0032-ports/joint/wait_rxpostreview.md) bestätigt eine aktive
Höchstrate von 10.142 Schritten pro Sekunde und eine davon
abweichende Austrittsenergie von 9.390². Bei X2271 entsteht ein
[Saldo von −1](https://github.com/Nibbels/Repetier-Firmware/blob/5813903a94c1171f2687f4155353767b6db98b2e/research/task0032-ports/joint/wait_rxdebt.md), der bei X2277 ohne Richtungswechsel
ausgeglichen wird. Für N48 bis N51 hat die Rückwärtsplanung die
Austrittsenergie erhöht. Die [späteren Queue-Einträge](https://github.com/Nibbels/Repetier-Firmware/blob/5813903a94c1171f2687f4155353767b6db98b2e/research/task0032-ports/joint/wait_rxhighcut.md)
und die [Wiederholung bei X2652](https://github.com/Nibbels/Repetier-Firmware/blob/5813903a94c1171f2687f4155353767b6db98b2e/research/task0032-ports/joint/wait_rxrepeatx.md) belegen für die
untersuchten Empfangsfenster ab N84 eine konstante Rate von
7.673 Schritten pro Sekunde.

**Engste Stelle.** In N94 bleiben bei gleichzeitigem Puls und
ADC-Paar sieben Takte. Für die spätere Abschaltung ergibt sich
eine andere Grenze. X2743 und X2744 brauchen vor dem Puls mindestens
3.802 eigene Takte. Mit B29023 und den vier früheren RX-Diensten
kann das Abschaltflag erst 7.216 Takte nach dem ersten Byteende
stehen. Wenn B29024 beim elften oder zwölften Byteende noch läuft
oder wartet, zählt die durchgehende Wartezeit ab seinem Flag.
Damit genügen in diesem Fall 1.271 Takte. Die [zusätzlichen Schnitte](https://github.com/Nibbels/Repetier-Firmware/blob/5813903a94c1171f2687f4155353767b6db98b2e/research/task0032-ports/joint/wait_rxsplitempty.md)
in N102 und N106 setzen einen beobachteten leeren Empfangspuffer
nach sechs bzw. zwölf Bytes voraus.

**Beobachtung und Grenze.** In den 41 Paketen wartet je Fahrt
viermal beim Lesen schon ein zweites Byte. Das betrifft N70,
N102, N104 und N106. Der größte gemessene Abstand vom eigenen
Byteende zur Lesung beträgt 728 Takte in N102. Für ganze
Wartefolgen gelten ab ihrem ersten Byteende über die 41 Pakete
höchstens 1.272, 1.710 und 1.794 Takte bis zur jeweiligen Lesung.

#### Gemeinsamer Empfang von N107 bis N237

**131 weitere Pakete mit 2.882 V2-Bytes je Fahrt sind auf #2995
unter den geprüften Voraussetzungen abgedeckt.** Die vier
Sendefolgen haben bis hierhin dieselben Paketzeiten und Bytewerte.
Die Zahl der Fahrten vervierfacht daher die Zahl verschiedener
Zeitlagen in diesem Abschnitt nicht. Zeiten ab C = 120.474.342.

| Empfang | Was neu zu berücksichtigen ist | Erste Lesung höchstens | V2-Bytes bis dahin |
|---|---|---:|---:|
| [N107–122](https://github.com/Nibbels/Repetier-Firmware/blob/9e2f0b8f64f4eabef1b2a635e8c1bdc379744531/research/task0032-ports/joint/wait_rxturnspan.md) | B29325, X3201 und sinkende Austrittsenergie | 1.270 | 2.376 |
| [N123–138](https://github.com/Nibbels/Repetier-Firmware/blob/9e2f0b8f64f4eabef1b2a635e8c1bdc379744531/research/task0032-ports/joint/wait_rxslowspan.md) | Temperaturdienst im Fenster, B30048, erste Z-Korrektur | 1.275 | 2.728 |
| [N139–158](https://github.com/Nibbels/Repetier-Firmware/blob/9e2f0b8f64f4eabef1b2a635e8c1bdc379744531/research/task0032-ports/joint/wait_rxtailspan.md) | Ringumlauf und zweite Korrektur nach N155 | 1.253 | 3.168 |
| [N159–175](https://github.com/Nibbels/Repetier-Firmware/blob/9e2f0b8f64f4eabef1b2a635e8c1bdc379744531/research/task0032-ports/joint/wait_rxnexttailspan.md) | Gesetztes Feature-Bit und dritte Korrektur nach N172 | 1.250 | 3.542 |
| [N176–187](https://github.com/Nibbels/Repetier-Firmware/blob/9e2f0b8f64f4eabef1b2a635e8c1bdc379744531/research/task0032-ports/joint/wait_rxfullspan.md) | 40 belegte Plätze, Z und E im selben Timer1 | 1.253 | 3.806 |
| [N188–202](https://github.com/Nibbels/Repetier-Firmware/blob/9e2f0b8f64f4eabef1b2a635e8c1bdc379744531/research/task0032-ports/joint/wait_rxrisespan.md) | Dritte Druckprobe, ausstehendes Abschalten und wartendes Byte | 1.272 | 4.136 |
| [N203–218](https://github.com/Nibbels/Repetier-Firmware/blob/9e2f0b8f64f4eabef1b2a635e8c1bdc379744531/research/task0032-ports/joint/wait_rxrunspan.md) | Beschleunigung und Z am Segmentwechsel X6004 | 1.253 | 4.488 |
| [N219–234](https://github.com/Nibbels/Repetier-Firmware/blob/9e2f0b8f64f4eabef1b2a635e8c1bdc379744531/research/task0032-ports/joint/wait_rxflowspan.md) | Vorhalt 14 bei 6.080 Schritten je Sekunde, ADC bei N222 | 1.275 | 4.840 |
| [N235–237](https://github.com/Nibbels/Repetier-Firmware/blob/9e2f0b8f64f4eabef1b2a635e8c1bdc379744531/research/task0032-ports/joint/wait_rxlastspan.md) | Achte Z-Korrektur und letztes gemeinsames Paket | 1.238 | 4.906 |

**Engste Grenzen.** Bei N136 sind [B30048, O8141 und OFF](https://github.com/Nibbels/Repetier-Firmware/blob/9e2f0b8f64f4eabef1b2a635e8c1bdc379744531/research/task0032-ports/joint/wait_rxshiftcarry.md)
zusammen möglich. Bei N222 sind es das ADC-Paar B32160 und O8669
sowie ein möglicher Puls bei X6341. In beiden Fällen bleiben vier
Takte bis zur Grenze von 1.279. Die größte tatsächlich beobachtete
Zeit ab eigenem Byteende in diesen 131 Paketen war 918 Takte bei
N136. Die zweiten und dritten Lesungen sind ab dem ersten Byteende
einer Wartezeit mit höchstens 1.713 und 1.797 von 1.919 Takten
begrenzt.

**Zusätzliche Eingangsbedingungen.** Auf N106 bei +9.934.012
folgen B29325 bei +9.982.682 und X3201 bei +10.053.327.
Das erste Byte von N107 endet 143 Takte später, noch während
des Timer1-Aufrufs. Die Austrittsenergie für [N74](https://github.com/Nibbels/Repetier-Firmware/blob/9e2f0b8f64f4eabef1b2a635e8c1bdc379744531/research/task0032-ports/joint/wait_rxturnx.md)
ist bereits auf 6.821² bei einer Höchstrate von 7.673
begrenzt. Der [leere FIFO nach
Byte elf](https://github.com/Nibbels/Repetier-Firmware/blob/9e2f0b8f64f4eabef1b2a635e8c1bdc379744531/research/task0032-ports/joint/wait_rxturncopy.md) trennt zwei Wartezeiten. Bei N197 ist
[dagegen das dritte Byte noch ungelesen](https://github.com/Nibbels/Repetier-Firmware/blob/9e2f0b8f64f4eabef1b2a635e8c1bdc379744531/research/task0032-ports/joint/wait_rxrisehot.md). Erst
nach dessen Bedienung darf der Prüfer neu ansetzen. Die
[erste Höhenstufe](https://github.com/Nibbels/Repetier-Firmware/blob/9e2f0b8f64f4eabef1b2a635e8c1bdc379744531/research/task0032-ports/joint/wait_rxslowz.md) liegt bei der nominalen Koordinate
X = 2.666. Der Schrittzähler steht dort auf 4.038. Der Z-Puls
folgt erst bei X4068 zwischen N137 und N138. In N185 und N211
binden die [Rückkehrpunkte vor und nach dem Puls](https://github.com/Nibbels/Repetier-Firmware/blob/9e2f0b8f64f4eabef1b2a635e8c1bdc379744531/research/task0032-ports/joint/wait_rxfullz.md)
den Übergang jeweils an einen Timer1-Aufruf. Bei X5203 bucht
derselbe Aufruf E. Auf X6004 folgt die Buchung erst in X6005.
Andere Veröffentlichungszeiten, die gesamte Vorgeschichte der
Eingänge und die Lücken zwischen Paketen bleiben separat zu prüfen.

#### Vier Eingänge ab N238

**Je Fahrt entfallen 760 Bytes auf N238 bis N273.** Der [Kalender](https://github.com/Nibbels/Repetier-Firmware/blob/9e2f0b8f64f4eabef1b2a635e8c1bdc379744531/research/task0032-ports/joint/wait_rxforkgrid.md)
und die [Belegungsfolgen](https://github.com/Nibbels/Repetier-Firmware/blob/9e2f0b8f64f4eabef1b2a635e8c1bdc379744531/research/task0032-ports/joint/wait_rxforkx.md) reichen bis zum letzten
Paket. Die [vier Eingänge](https://github.com/Nibbels/Repetier-Firmware/blob/9e2f0b8f64f4eabef1b2a635e8c1bdc379744531/research/task0032-ports/joint/wait_rxforkcut.md) haben einen leeren
Empfangspuffer. Die Pause gilt ab dem späteren Zeitpunkt von
Leitungsende und Kreditfreigabe. Bei direkt aufeinanderfolgenden
Paketen darf ein wartendes Byte über die Grenze hinweg bestehen.

| Pause | Erste ununterbrochene Folge | Bytes | Queue am Eintritt | Besonderheit |
|---:|---|---:|---:|---|
| 0 ms | N238 | 22 | 40 | O8763 ist erledigt. X6797 ist im Nachlauf berücksichtigt. |
| 200 ms | N238–243 | 132 | 15 | Zweite Nutzung von Eintrag 221, Timer1 bereits 584 Takte vor dem ersten Byteende fällig. |
| 275 ms | N238–243 | 132 | 3 | Ab X8107 nur zwei Plätze belegt. N243 enthält den langen Timer1. |
| 500 ms | N238–244 | 154 | 0 | Leerlauf, Veröffentlichung und erster Warteeintrag. Für den zweiten bleiben in der [genaueren Rechnung](https://github.com/Nibbels/Repetier-Firmware/blob/e6a73e0e2c54247b83e054476ece5414fb4c40d7/research/task0032-ports/joint/wait_rxforkspan.md) 15.933 Takte Abstand zum Nachlauf. |

Die frühere [Rechnung über alle 128 Folgen](https://github.com/Nibbels/Repetier-Firmware/blob/9e2f0b8f64f4eabef1b2a635e8c1bdc379744531/research/task0032-ports/joint/wait_rxforkrank.md) prüft
3.040 mögliche Anfänge. Gelten die engen Kosten aus N219–234
sowie die A-Abstände und Timer0-Fristen auch für den jeweiligen
Pfad, sind zweite und dritte Lesung mit 1.799 und 1.883 Takten
abgedeckt. Für die erste Lesung bleiben dann 558 Positionen
mit zusätzlichem Prüfbedarf bei COMPA. Bei durchgehendem
Vorrang von B und O entfallen über die [Vorgängerlesung und
die bereits verstrichene Wartezeit](https://github.com/Nibbels/Repetier-Firmware/blob/9e2f0b8f64f4eabef1b2a635e8c1bdc379744531/research/task0032-ports/joint/wait_rxforkearly.md) weitere
333 Positionen. Unter den übrigen 225 Positionen haben 23 eine
beobachtete A-Auswahl im Suchfenster. Diese Vorauswahl lieferte
noch keine vollständige Leserechnung. Die folgende Prüfung
rechnet auch die ausgeschiedenen Positionen mit den tatsächlich
zutreffenden Pfaden neu.

**31.12.2026 · [Gesamtrechnung bis N273](https://github.com/Nibbels/Repetier-Firmware/blob/e6a73e0e2c54247b83e054476ece5414fb4c40d7/research/task0032-ports/joint/wait_rxforkcomplete.md).**
Die kombinierten Obergrenzen gelten ab demselben ersten Byteende
einer Wartezeit. Alle Werte sind CPU-Takte. Die letzte Spalte ist
das größte beobachtete Einzelalter ab N238.

| Pause | Folgen | Start und Rang | Erste ≤ 1.279 | Zweite ≤ 1.919 | Dritte ≤ 1.919 | Gemessen |
|---:|---:|---:|---:|---:|---:|---:|
| 0 ms | 36 | 2.172 | 1.253 | 1.511 | 1.650 | 712 |
| 200 ms | 31 | 2.187 | 1.275 | 1.713 | 1.797 | 690 |
| 275 ms | 31 | 2.187 | 1.250 | 1.796 | 1.880 | 572 |
| 500 ms | 30 | 2.190 | 1.268 | 1.710 | 1.792 | 555 |

Die [128 Folgen](https://github.com/Nibbels/Repetier-Firmware/blob/e6a73e0e2c54247b83e054476ece5414fb4c40d7/research/task0032-ports/joint/wait_rxforkcomplete.py) umfassen 3.040
mögliche Anfänge und 8.736 Kombinationen aus Anfang und Rang.
Von den [letzten 44 Fenstern](https://github.com/Nibbels/Repetier-Firmware/blob/e6a73e0e2c54247b83e054476ece5414fb4c40d7/research/task0032-ports/joint/wait_rxforklater.md)
liegt N269 bei 200 ms am nächsten an der ersten Frist. Die vier
Takte entsprechen 0,25 µs bei 16 MHz. Bei N259 und 275 ms sind die
[zwölf Takte](https://github.com/Nibbels/Repetier-Firmware/blob/e6a73e0e2c54247b83e054476ece5414fb4c40d7/research/task0032-ports/joint/wait_rxforkriserx.md) dagegen eine
Abgrenzung von Timer1. In allen vier Aufzeichnungen ist das
größte Einzelalter über alle V2-Bytes 918 Takte, mit ASCII 948.

Der [Wiederholungslauf](https://github.com/Nibbels/Repetier-Firmware/blob/e6a73e0e2c54247b83e054476ece5414fb4c40d7/research/task0032-ports/joint/wait_rxforkcheck.md) erzeugt aus
fünf geprüften Eingaben 29 Zwischenberichte. Alle 29 stimmten
bytegenau mit den Einzelprüfungen überein. Die vier Fahrten wurden
vom Start neu ausgeführt. Die älteren Teilnachweise bis N218 und
die Bremsbedingung nach 986 Schritten blieben bei dieser
Wiederholung Voraussetzungen. Die Zusatzrechnungen sind getrennt
von den Werten der Tabelle zu verwenden.

- Bei 275 ms erlaubt die [erste Folge](https://github.com/Nibbels/Repetier-Firmware/blob/e6a73e0e2c54247b83e054476ece5414fb4c40d7/research/task0032-ports/joint/wait_rxfork33626.md)
  schon die Bedienung von B33626. Mit vier Zeitbedingungen an
  X8100 bis X8108 reichen 1.279, 1.779 und 1.863 Takte.
  Für die erste Lesung bleibt keine Reserve. Die frühere
  Abschaltung nach X8093 und das Flag von X8103 bleiben gebunden.
- Bei [N269 und 275 ms](https://github.com/Nibbels/Repetier-Firmware/blob/e6a73e0e2c54247b83e054476ece5414fb4c40d7/research/task0032-ports/joint/wait_rxfork269.md) darf der
  Vordergrund B34017 bereits verarbeiten. Es genügen 1.201,
  1.683 und 1.767 Takte ohne den späteren Tick-Befund.
- Bei 500 ms decken die [drei übrigen Warteeinträge vor N245](https://github.com/Nibbels/Repetier-Firmware/blob/e6a73e0e2c54247b83e054476ece5414fb4c40d7/research/task0032-ports/joint/wait_rxfork252.md)
  den Nachlauf bis N252 mit 6.171 Takten Abstand ab. Die erste
  Veröffentlichung benötigt damit keine eigene Zeitvorgabe.
- [Vor N271](https://github.com/Nibbels/Repetier-Firmware/blob/e6a73e0e2c54247b83e054476ece5414fb4c40d7/research/task0032-ports/joint/wait_rxforkm400.md) reicht die vorhandene
  Bewegung bis hinter den Nachlauf von N273. Es bleiben mindestens
  31, 13, 16 und 15 Plätze belegt. Ein früheres M400 kann bis dahin
  keine Entleerung beginnen. Die RX-Rechnung verwendet weiter die
  gebundenen Einzeleingänge.

#### Wiederanlauf aus dem Zustand vor N238

**500 ms.** Für [N238 bis N252](https://github.com/Nibbels/Repetier-Firmware/blob/f1d9cd2ab132991ede25a3f0268d59044e6f2dfa/research/task0032-ports/joint/wait_rxforkwarm.md) genügt auf #2995 der
Eingang bei +31.146.026 ab C = 120.474.342. Der frühestmögliche
Termin zur Aktivierung der ersten regulären Linie bei +31.563.412
kann vor dem letzten Paket liegen. Die erste X-Fälligkeit aus
Ruhe kommt frühestens bei +31.610.751. Die Rechnung umfasst deshalb
auch die Aktivierung und einen blockierten Kopf. Beide Z-Termine
B34500 und B34562 treffen weiter die ausgeführte Korrektur −5.

Für 330 Byteenden im Fenster +31.147.317 bis +31.603.546 mit
mindestens 640 Takten Abstand reichen unter den angegebenen
Bedingungen höchstens **1.227, 1.512 und 1.595 Takte** bis zu
den ersten drei Lesungen ab demselben Byteende. Bis zur ersten
Lesefrist bleiben 52 Takte. Für diese Rechnung entfallen die
acht späteren Eingangsbilder N245 bis N252. Die Rechnung
mit dem isolierten N238-Eingang lief auch ohne Empfangsspur.
Die Bedingungen an den regulären G1-Aufruf,
die Kreditsteuerung und den Software-Ring bleiben erforderlich.

**275 ms.** [Der zeitliche Zusammenhang bei X8100](https://github.com/Nibbels/Repetier-Firmware/blob/b8581582c1e4922b08d8ba3429978f142b3f34c2/research/task0032-ports/joint/wait_rxforkwide.md)
macht sowohl die Zeitvorgabe für die Rückkehr von X8100
als auch die Grenze von 51.840 Takten für den Haltedienst
entbehrlich. Wäre B33626 vor der Auswahl von X8100 bereits
beendet, könnte X8106 frühestens bei 75.559 Takten zurückkehren.
Das widerspricht der hier vorausgesetzten Obergrenze von 75.520.
Die Rechnung verwendet für RX auch den kurzen Fehlerpfad mit
66 Takten. Für die Rückkehr des Haltedienstes genügen nun
58.656 Takte als abgeleitete Obergrenze.

Die Lesefristen bleiben 1.279, 1.779 und 1.863 Takte bei
möglicher Verarbeitung beider Meldungen. Für diesen Nachweis
bleiben die Abschaltung nach X8093 vor 26.240, das Flag X8103 ab
59.240, die Rückkehr X8106 bis 75.520 und das Flag X8108 zwischen
81.887 und 82.900 an die feste Referenzfahrt gebunden. Nullpunkt
ist das erste Byteende bei +27.547.637. Für genau diesen Start
liefert die folgende Simulation alle vier Zeiten aus dem Kaltstart.

**Sendestart.** Der [Kaltstart mit verschobenem N238](https://github.com/Nibbels/Repetier-Firmware/blob/f1d9cd2ab132991ede25a3f0268d59044e6f2dfa/research/task0032-ports/joint/wait_rxforkforward.md)
prüft auf #2995 alle ganzzahligen Änderungen der Hostpause von
−320 bis +319 Takten. Jeder Folgestart berücksichtigt die neu
berechneten Bestätigungen. Die späteren Zustände bei +27.636.184
und +31.271.600 dienen bei unveränderter Pause nur zum Vergleich.

| Pause | Pakete je Start | Größtes Lesealter bei Δ = 0 | Maximum über 640 Starts | Lage des Maximums |
|---|---|---:|---:|---|
| 275 ms | N238–N243 | 572 | 622 | −258 Takte, N243, Byte 11 |
| 500 ms | N238–N252 | 340 | 766 | +37 Takte, N239, Byte 3 |

Bei 275 ms bleiben beide Meldungen von B33626 in allen 640 Fällen
über den Nachlauf von N243 hinaus gesetzt. Bezogen auf das jeweilige erste
Byteende liegen 29 Rückkehren des Haltedienstes bei mindestens
51.840 Takten. Die früheren Schwellen für X8103 und X8108 werden
148 bzw. 95 Mal unterschritten. Auch die neue Untergrenze von
81.887 Takten für X8108 wird bei diesen 95 Starts unterschritten.

Bei 500 ms bleibt das Flag zur Aktivierung in allen 640 Fällen bei +31.605.426.
Der Nachlauf endet mindestens 6.171 Takte davor. Die beiden
Fenster umfassen zusammen 295.680 simulierte Lesungen.

#### Verschobene Starts bis N243 und erster X-Puls nach N253

**275 ms.** Für alle 640 Startlagen gilt jetzt dieselbe
[bedingte Rechnung](https://github.com/Nibbels/Repetier-Firmware/blob/10a5126835c2d792382c24f4e9667039332c440e/research/task0032-ports/joint/wait_rxforkphase.md)
für die 132 Bytes von N238 bis N243. Die 95 frühen X8108-Fälle
sind darin enthalten. Der Nullpunkt T bleibt bei +27.547.637.
Um Δ von −320 bis +319 verschieben sich nur die Byteenden.
Die Wiederholung auf Arduino #2995 bestätigt die vier
Zeitbedingungen im simulierten Profil.

| Ereignis | Voraussetzung ab T | Bereich im Modell ab T |
|---|---:|---:|
| Ende des Abschaltens nach X8093 | vor 26.055 | 25.014 bis 25.540 |
| Flag X8103 | ab 59.495 | 59.519 bis 59.938 |
| RETI X8106 | bis 75.260 | 73.681 bis 74.450 |
| Flag X8108 | max(81.498, 81.261 + Δ) bis 83.463 | 81.498 bis 82.676 |

Bei B33626 kann die frühere Bearbeitung beider Meldungen weiter
zugelassen werden. Eine Rückkehr von B33626 vor der Auswahl von
X8100 würde RETI X8106 mindestens bis 75.261 verschieben.
Bei [B33632 und O9037](https://github.com/Nibbels/Repetier-Firmware/blob/c86419194f6babbb3c58ea16615fb1a1d94a6b84/research/task0032-ports/joint/wait_rxforkpair32.md)
ist der Folgedienst nach der Richtungswahl im engsten Fall
einen Takt zu spät, um RX zu verzögern. Für die
[letzten acht Warteanfänge](https://github.com/Nibbels/Repetier-Firmware/blob/d9b24086d5a81c436defc8c75aa187d6296b0b7e/research/task0032-ports/joint/wait_rxforklate8.md)
liegt das Flag X8109 mindestens zwei Takte hinter dem letzten
möglichen Eingriff. Alle 251.520 Fälle zusammen ergeben
**1.279, 1.779 und 1.863 Takte**. Für die erste Lesung bleibt
in der Rechnung keine Reserve. Das simulierte Maximum von 622
Takten gehört zum konkreten Ablauf.

**500 ms.** [Der Übergang über B34604](https://github.com/Nibbels/Repetier-Firmware/blob/6e7ab26b87298d814d331bdc7225c8d7bb138a82/research/task0032-ports/joint/wait_rxfork253.md)
verbindet die 330 Bytes bis N252 mit N253 und dem ersten X-Puls.
Die drei späteren Zustandsbilder entfallen. Bei erfolgreicher
geordneter Verarbeitung belegt ACK240 vor N245, dass der Planer
die erste X-Bewegung aus N238 bereits in die Queue gestellt hat.
Für das erste Entnahmeflag gilt zusätzlich das Zeitfenster
+31.203.000 bis +31.215.500. Die Aktivierung folgt 400.004
Takte später.

Für jeden der 12.501 möglichen Zeitpunkte bleiben zwischen der
Aktivierung und dem nächsten Vergleich 18.340 Startlagen für N253.
Der gemeinsame Bereich für das erste Byteende reicht von
+31.629.144 bis +31.634.983. Die Lesungen brauchen höchstens
**696, 780 und 864 Takte**. Im Referenzlauf bleiben nach dem
Nachlauf 6.359 Takte bis zum nächsten Vergleich. Der erste
X-Puls liegt dort bei +31.653.469, die Obergrenze für das
gesamte Zeitfenster bei +31.669.451.

Offen bleiben die Herleitung der Zeitbedingungen für andere
Vorgeschichten, die übrigen Übergänge zwischen den Empfangsfolgen,
der reale Repetier-Server und die endgültigen Binärstände. Lokal
bestanden 2.057 Tests in `joint`, 27 Advance-Tests und 58 Tests
der automatischen Solo-Prüfung. Die Firmware blieb unverändert.

#### Wann ein Transportstopp den ersten Fehler erklären kann

**Bei noch offener Z-Korrektur und produktivem innerem X-Schritt
braucht der volle Stopp bei `0x27812` aus `0x711a` bereits eine
frühere Störung oder eine Abweichung vom Profil.** Das Ergebnis zu
`0x7110` steht vor der späteren CLI fest. Für diesen Ausschluss
spielt es keine Rolle, wie früh der nächste Timer1 fällig wird.

Das gilt für Arduino #2995, intakten Start mit nur einer Referenzfahrt,
gesunden Zustand nach N14 M110 und den unveränderten V2-Auftrag des
Referenzhosts. Erforderlich sind die [Dienstgrenzen](https://github.com/Nibbels/Repetier-Firmware/blob/38e961aa4bf781154acafbf703b9b5ff0c88fe22/research/task0032-ports/joint/wait_activequota.md)
mit E-Intervall 36, gültige Timer5-Frist, reguläre Bewegung ohne Pause,
Bremsanforderung, direkte Bewegung oder weiteren Fehler sowie die
[Bedingungen für den jeweiligen Abschnitt](https://github.com/Nibbels/Repetier-Firmware/blob/38e961aa4bf781154acafbf703b9b5ff0c88fe22/research/task0032-ports/joint/wait_activehistory.md).
Die folgenden drei Auslöser decken die Entscheidung des Transportdienstes ab.

1. **Empfang.** Der [Referenzhost Stream](https://github.com/Nibbels/Repetier-Firmware/blob/38e961aa4bf781154acafbf703b9b5ff0c88fe22/research/task0032-ports/joint/wait_activecredit.md) erlaubt
   fünf unbestätigte Pakete. Jede weitere Freigabe erfordert die
   Entnahme eines ganzen Pakets. 110 V2-Bytes passen selbst mit
   68 ASCII-Bytes in die 255 nutzbaren Plätze. Die unteren sieben
   [Verlustbits](https://github.com/Nibbels/Repetier-Firmware/blob/38e961aa4bf781154acafbf703b9b5ff0c88fe22/research/task0032-ports/joint/wait_activeloss.md) als erster Auslöser würden deshalb
   einen früheren UART-Fehler erfordern. Ein Überlauf vor der Lesung
   von UDR0 bleibt gesondert zu prüfen.
2. **Blockierende Ausgabe.** In den vier Fahrten erreichte die
   [Eigenzeit eines Timer1](https://github.com/Nibbels/Repetier-Firmware/blob/38e961aa4bf781154acafbf703b9b5ff0c88fe22/research/task0032-ports/joint/wait_activebudget.md) 4.349 Takte. Das alte
   Budget von 1.570 Takten je Aufruf plus einmalig 146 reicht als
   allgemeine Annahme nicht. Die [Zählung offener Stellen](https://github.com/Nibbels/Repetier-Firmware/blob/38e961aa4bf781154acafbf703b9b5ff0c88fe22/research/task0032-ports/joint/wait_activecharge.md)
   erfasst auch E- und Z-Wiederholungen. Bei sichtbarer Sendebereitschaft
   erzwingen 98 offene Stellen eine Entnahme. Das reicht für beide
   blockierenden Ausgaben und die beiden Fenster der Temperaturverwaltung.
3. **Wiederholung und Sendefristen.** Die [259 Pakete](https://github.com/Nibbels/Repetier-Firmware/blob/38e961aa4bf781154acafbf703b9b5ff0c88fe22/research/task0032-ports/joint/wait_activeparse.md)
   lösen bei beliebiger Aufteilung auf Parserbesuche keine Wiederholung
   wegen Inhalt, Länge oder Reihenfolge aus. Bei 640 Takten je Byte im
   Paket ergibt die [letzte Vollmeldung beim Senden von wait](https://github.com/Nibbels/Repetier-Firmware/blob/38e961aa4bf781154acafbf703b9b5ff0c88fe22/research/task0032-ports/joint/wait_activering.md)
   höchstens **198 ms** für ein Teilpaket gegenüber 201 ms.
   Die [Rechnung mit positiven inneren Wurzeln](https://github.com/Nibbels/Repetier-Firmware/blob/38e961aa4bf781154acafbf703b9b5ff0c88fe22/research/task0032-ports/joint/wait_activeend.md) liefert
   mit den [Längen der X-Segmente](https://github.com/Nibbels/Repetier-Firmware/blob/38e961aa4bf781154acafbf703b9b5ff0c88fe22/research/task0032-ports/joint/wait_activesize.md) höchstens 188 ms.
   Beide brauchen für diese Altersprüfung keine UDR-Frist von 1.279
   Takten. Die [ausstehende Z-Korrektur](https://github.com/Nibbels/Repetier-Firmware/blob/38e961aa4bf781154acafbf703b9b5ff0c88fe22/research/task0032-ports/joint/wait_activehome.md) schließt frühere
   zusätzliche Timer5-Erneuerungen beim Rücknehmen der Korrektur aus.
   Der unveränderte Fortschrittszähler erreicht höchstens **804 ms**.
   Bis zur abgewiesenen [vorgemerkten Antwort](https://github.com/Nibbels/Repetier-Firmware/blob/38e961aa4bf781154acafbf703b9b5ff0c88fe22/research/task0032-ports/joint/wait_activeack.md) kann der
   Vordergrund hier nichts zusätzlich veröffentlichen. Das ACK wird
   höchstens **1.803 ms** alt. Beide Fristen betragen 2.000 ms.

Die [vier instrumentierten Fahrten](https://github.com/Nibbels/Repetier-Firmware/blob/38e961aa4bf781154acafbf703b9b5ff0c88fe22/research/task0032-ports/joint/wait_activesample.md) bestätigen an
allen 25.720 langen inneren X-Schritten gleiche Z-Werte, davon
19.756-mal ungleich null. In 326 Fällen war der Vergleich vor
Takt 1.247 fällig, davon 24 mit aktivem TX-Interrupt. Damit ist der
Fall mit offener Korrektur in diesen Fahrten nicht beobachtet.
Die bedingte Rechnung oben stützt sich auf die Zustandsübergänge.
Der reale Repetier-Server, die Timerfristen ab Start und frühere
UART-Fehler bleiben offen.

Nach einem vollen Transportstopp bleiben [weitere Empfangsfenster](https://github.com/Nibbels/Repetier-Firmware/blob/8ecaa1ff08c9c161d727d969207d3a6d5a73aab5/research/task0032-ports/joint/wait_activeafter.md)
auch [über die Rückkehr zum Aufrufer](https://github.com/Nibbels/Repetier-Firmware/blob/8ecaa1ff08c9c161d727d969207d3a6d5a73aab5/research/task0032-ports/joint/wait_activebridge.md) gedeckt, solange sie
innerhalb der geprüften Wege liegen. Die nächste freie Öffnung folgt
dort nach höchstens 1.453 Takten. Fenster über den Eintritt in
Temperaturverwaltung, Displaypflege oder den nächsten Aufrufer hinaus
bleiben offen. Die allgemeinen Listen von 214 und 273 Paaren bleiben
unverändert.

#### Bisherige Grenzen ohne Eingrenzung auf den V2-Auftrag

Für den langen inneren Schritt in der breiteren Modellklasse
sind die drei bisher offenen Kombinationen bei `0xe802` jetzt getrennt.
Bei TX bis 84, frühestem COMPA und nächstem Timer1 ab 1.465 Takten
sowie den [gemeinsamen Bedingungen](https://github.com/Nibbels/Repetier-Firmware/blob/38bd94a3abf87ef8d7786ac4c936355bc8a7896f/research/task0032-ports/joint/wait_activecut.md)
ist `0x27810` abgedeckt. Dort kann RX vor der Abschaltung gewinnen.
Ohne die Z-Probe bei `0x31008` bestehen unter diesen Bedingungen alle drei.

Bei voller Abschaltung und bis zu 501 Takten Rest gelten an den beiden
direkten CLI die folgenden [hinreichenden Grenzen](https://github.com/Nibbels/Repetier-Firmware/blob/3717d68a9cc5379965ea39d7d0c2f772bc8545d0/research/task0032-ports/joint/wait_activewire.md)
für TX bis 84. Die erste Zahlenkombination oder die letzte Spalte reicht.
Alle Angaben zählen ab TX-Auswahl bis zur ersten Empfangslücke.

| Aufrufer | Timer1 frühestens | Drittes Byteende frühestens | Drittes Byteende bei Timer1 ab 1.179 |
|---|---:|---:|---:|
| Einstellungen bei `0x1168a` | 1.382 | 1.331 | 1.746 |
| Transport bei `0x27812` | 1.387 | 1.337 | 1.676 |
| Diagnose bei `0x27812` | 1.388 | 1.338 | 1.677 |
| HeatWait bei `0x27812` | 1.464 | 1.414 | 1.753 |

Für den Einstellungsfehler kostet der folgende Timer1 bis zu 227 Takte,
für die drei anderen Gründe bis zu 149. Ein früheres Byteende allein
belegt keinen Verlust. Ob der Host, der wirksame Widerruf, die Z-Probe
und die Timer tatsächlich gemeinsam so liegen können, bleibt offen.

### Vorgänger eines TX beim inneren X-Schritt

* Der [letzte Platz ohne vorrangigen Dienst](https://github.com/Nibbels/Repetier-Firmware/blob/f6121287f10c2016443c6e89a7f52c627a27786b/research/task0032-ports/joint/wait_activetail.md)
  liegt bei einem wiederholten TX unter den letzten sechs Öffnungen.
  Hat seit dem vorigen TX ein COMPA stattgefunden und seit diesem
  Platz kein COMPB, kann der nächste autonome COMPA unter den genannten
  Voraussetzungen frühestens nach 1.723 Takten gewinnen.
* Bei [durchgehender Freigabe und ohne COMPB](https://github.com/Nibbels/Repetier-Firmware/blob/0c5117838a15d07819ba8c3deb46553b341fe6a1/research/task0032-ports/joint/wait_activequiet.md)
  in den letzten 95 offenen Befehlen vor `0xe802` kann der TX mit
  gleichzeitigem RX-Byteende keinen weiteren TX in den letzten 89
  dieser Befehle haben. Über 94 Befehle vor dem Sprung `0xe8f6`
  sind es 88. Die Schranke lässt bis zu drei alte Empfangsbytes
  am Anfang des Fensters zu. Für ältere Vorgänger und COMPB im Fenster
  gelten die zusätzlichen Bedingungen oben.

### Senderegister und Bytephase

**Alle vier Fahrten erneut vom Start an simuliert.** Die zwölf
[Eingabedateien des Vergleichs](https://github.com/Nibbels/Repetier-Firmware/blob/c67ca38874ade9987266b08d787bb84dfdda9986/research/task0032-ports/joint/wait_activeoffer.md)
stimmen mit den früheren SHA-256-Werten überein. Bei 722 von 25.720
langen inneren X-Schritten war der TX-Interrupt an `0xe802` aktiviert.
714-mal war das Datenregister noch belegt. Achtmal gewann TX. In keinem
der 722 Fälle endete ein Empfangsbyte innerhalb von 84 Takten.
Bei allen 45 eingeschalteten Fällen mit Timer1-Wiedereintritt vor
1.532 Takten blieb UDR0 noch mindestens 92 Takte belegt.

Bei freiem Sprung vor der CLI kann das Register nur in den letzten
beiden Takten frei geworden sein. Für den [Vergleich der Bytephasen](https://github.com/Nibbels/Repetier-Firmware/blob/27a8601e02bd731a231ad14ad572ba62118be8f4/research/task0032-ports/joint/wait_activephase.md)
zählt die tatsächliche Lage der RX-Enden zur Übernahme des TX-Bytes ins
Schieberegister. Ein TX bis 84 Takte kann unter diesen Bedingungen nur
bei den Resten 1 bis 85 modulo 640 mit RX zusammentreffen.
Von 6.834 lückenlosen Übergaben im V2-Abschnitt der vier Fahrten liegen
6.605 auf demselben Raster wie das nächste Empfangsbyte. Nur 31 haben
ein RX-Ende in den folgenden 85 Takten. Vier dieser Fenster schneiden
Timer1, keines eine offene CLI an `0xe802`. Die beiden bekannten
Überschneidungen innerhalb Timer1 an anderen Stellen in N240 bleiben
als Gegenproben erhalten.

Bei [wiederholtem TX und gleicher Phase](https://github.com/Nibbels/Repetier-Firmware/blob/759816f484e34a46a59d776a8ad2b6d12bf1891a/research/task0032-ports/joint/wait_activealigned.md)
muss für eine Überschneidung ein COMPB unter den letzten sechs Öffnungen
gewonnen haben. Bei zusätzlich belegtem COMPA seit dem vorherigen TX ist
der nächste COMPA frühestens nach 1.224 Takten möglich. Unter den
regulären Folge- und Synchronisierungsbedingungen reicht für die neun
späten Sensor- und Heizpaare dann auch ein sofortiger Timer1.
Fehlender COMPA, abweichende Phasen und neue Freigaben erfordern
je nach Fall eigene Belege. Keine allgemeine Paarreduktion.

## E-Grundmenge bei wechselndem Fluss

**Arduino #2995, drei F5880-Profile, Advance 20 ms, I fest bei 36 bis 40.**
Die [Bilanz mit Rundungsrest](https://github.com/Nibbels/Repetier-Firmware/blob/2007e744dc6fef9ee721fdec2010d3f760bc2570/research/task0032-ports/advance/bookings.md)
erlaubt M221 von 33 bis 300 %, DigitFlow von 30 bis 100 % und ECMP bis
419.431 / 2²³. Bei durchgehendem Dienst und fortgeführten Resten fehlen
höchstens elf bereits gebuchte E-Grundschritte. Für das Mischprofil
bei I = 36 war bisher die Grenze 26 belegt. Engere Grenzen bei geringerer
Dichte bleiben gültig. Die Firmware ist unverändert.

| Frage | Belegt unter den jeweiligen Annahmen | Grenze der Aussage |
|---|---|---|
| Wie schnell wird die gebuchte Grundmenge nachgeführt? | Bis auf eine Flanke in höchstens 81.883 Takten. Vollständig in 88.805 bei passender Richtung oder mindestens zwei fehlenden Flanken und anhaltender Anforderung. | Kein allgemeiner Maximalabstand für beliebige Geometrien und Dienstunterbrechungen. |
| Was passiert mit einer einzeln gehaltenen Vorwärtsflanke? | Der [Folgebuchungsnachweis](https://github.com/Nibbels/Repetier-Firmware/blob/2267f392d968fa6ebb469220ae7a0798195d070e/research/task0032-ports/advance/singleton.md) deckt die alte Grundmenge ab der nächsten positiven Grundbuchung in 19.585 Takten. In fortgesetzten Profilen höchstens 1.572 + 31 weitere X-Flanken ab ursprünglicher Buchung. | Ohne Folgebuchung oder Entleerung keine allgemeine Zeitgrenze. Ein verrechneter Vorhalt erfordert keinen bestimmten Rückpuls. |
| Wie lange dauert die Entleerung? | Bei M220 bis 100 %, der Energiegrenze von 14.939 Schritten/s und ohne neue Aufträge höchstens 779.950 Takte ab Eintritt in `drain()` bis zur letzten Flanke im Mischprofil. | Zeit bis zum Eintritt, Abbruch, Übernahme durch andere Dienste und mechanische Wirkung bleiben getrennt. |

Die Funktionsproben umfassen 137.484 Hostzeilen, 144 Kalibrierungsfälle,
600 Entleerungen mit 14.880 Pulsen sowie 448 vorbereitete Folgen für
den Einzelschritt mit 1.040 COMPA-Aufrufen. Die Zeitgrenzen stammen aus
der Dienstrechnung. Nachschub, Bremsung, Richtungszeiten, gemeinsame
Interruptlast und der vollständige Eingangsbereich bleiben in
[H1 und H2](Task0032-abschluss.md) zu prüfen.

### E-Pulse am stehenden X-Ende

Unter den zusätzlichen [Endbedingungen](https://github.com/Nibbels/Repetier-Firmware/blob/e6a73e0e2c54247b83e054476ece5414fb4c40d7/research/task0032-ports/advance/terminal.md)
bleiben nach Veröffentlichung von Vorhalt null höchstens sieben
Rückschritte oder ein Vorwärtsschritt offen. Die letzte steigende
Flanke liegt spätestens 60.062 Takte nach Eintritt in `drain()`.
Das setzt unter anderem vollständige G1, den ununterbrochenen
E-Dienst, den letzten X-Abstand von mindestens 47.338 Takten
und höchstens 19.551 Takte bis zur letzten inneren Änderung
des Vorhalts voraus. Die [Ratenübergabe](https://github.com/Nibbels/Repetier-Firmware/blob/e6a73e0e2c54247b83e054476ece5414fb4c40d7/research/task0032-ports/advance/terminal.md#raten-an-den-linienwechseln)
begrenzt die Energieänderung für die letzten 513 X-Schritte auf
472.199 bei 11.292 Ratenpaaren und 21.272.246 Kombinationen mit der erreichten Rate.

Die [Frist ab Freigabe](https://github.com/Nibbels/Repetier-Firmware/blob/e6a73e0e2c54247b83e054476ece5414fb4c40d7/research/task0032-ports/advance/release.md) beträgt für den
ausführbaren Saldo höchstens **52.881 Takte**. Ein zunächst
gehaltener einzelner Gegenschritt kann auf die Entleerung warten.
Mit δ Takten bis zum Eintritt in `drain()` genügen über alle
Fälle max(52.881, δ + 18.530). Nach einem vorangehenden E-Puls
ohne Reset reichen max(52.881, δ + 11.672). Die erfolgreiche
AllOutputs-Prüfung ab CLI bei `0x9fe0` benötigt bis zum Aufruf
höchstens 91 Takte bei ausgeglichener Z-Korrektur, bis zu 150
bei gesperrter Korrektur. Wann eine erfolgreiche Prüfung beginnt,
bleibt offen. Die Zahlen begrenzen weder die physische Reaktion
des Extruders noch die Bestätigungszeit von M400.

### Letzter E-Schritt bei neutralem Fluss

Mit ausreichender [Rate am Linienende](https://github.com/Nibbels/Repetier-Firmware/blob/3144432a6566cdfa240d6e817823a536c669bfda/research/task0032-ports/advance/tail.md) kann bei Freigabe
kein einzelner Gegenschritt in unpassender Richtung stehen bleiben.
Die Grenze gilt ab Veröffentlichung von Vorhalt null, selbst wenn
die Wartefunktion noch auf Z wartet. Sie setzt auf #2995 unter anderem
Advance 20 ms, neutralen Fluss, vollständige Schlusslinien,
durchgehenden E-Dienst und die Veröffentlichungsgrenze von 19.551
Takten für die verwendeten inneren Schritte voraus.

| F5880-Profil | Verbleibende X-Schritte | Benötigte Rate in X/s | Bis zur letzten E-Flanke bei I = 40 |
|---|---:|---:|---:|
| Kurz | 5 bis 2 | 892 | 25.193 Takte |
| Gemischt | 5 bis 2 | 874 | 25.193 Takte |
| 80 mm | 10 bis 5 | 1.366 | 18.271 Takte |

Die X-Abstände aller vier Kurzprofilfahrten ergeben mindestens
905 Schritte/s im engsten Fall bei 500 ms und zwei verbleibenden
Schritten. Der [Abgleich der beiden übrigen Fahrten](https://github.com/Nibbels/Repetier-Firmware/blob/6df33502bb806bc9cf31428878c4067919b7d939/research/task0032-ports/joint/solo_scope.md)
ergibt aus den Flanken samt Zeitanker mindestens 909 X/s im
Mischprofil und 1.367 X/s auf 80 mm. Die tatsächlichen Aufrufwerte
betragen mindestens 956 und 1.511 X/s. Bei I = 36 erfolgen die
letzten E-Flanken nach 2.988 und 415 Takten. Im ersten Fall beginnt
`drain()` noch mit Saldo −1, im zweiten mit Saldo null. Bei M114
sind jeweils Vorhalt und Saldo null. Damit ist diese Ratenfrage für
alle sechs Fahrten erledigt.

Vier vorbereitete Fälle knapp unter den
Schwellen behalten einen Schritt bis zur Entleerung. Für andere
Lasten und den tatsächlichen Beginn von `drain()` bleibt die
allgemeine Zeitfrage offen.

### Letzter Gegenschritt bei M400

**01.01.2027.** Der [Abgleich des M400-Zweigs auf #2995 und #3000](https://github.com/Nibbels/Repetier-Firmware/blob/073c2d4644707423bd63f892f1cf0fd666f9b2f8/research/task0032-ports/advance/solo_settle.md)
trennt den tatsächlich gehaltenen Gegenschritt von einem bereits
ausführbaren Rückschritt. Bei leerer Bewegung, dauerhaft ausgeglichenem
Z und den angegebenen Dienstgrenzen genügen für einen noch umzuschaltenden
Schritt höchstens 38.181 Takte ab Eintritt in den M400-Zweig oder 38.129
ab Rückkehr aus den periodischen Aufgaben. Wiederholte Prüfungen setzen
die laufende E-Frist nicht zurück. Beide Programme bestehen je 24
vorbereitete Folgen. Die Zeit bis zum Eintritt und die Dauer der
periodischen Aufgaben bleiben eigene Voraussetzungen.

An allen 64 Lagenenden der vier V1-Fahrten ist die Richtung bereits
passend. Die letzte steigende E-Flanke kommt nach höchstens 355 Takten.
Ein gehaltener Schritt bliebe im gemeinsamen Saldo. Ohne Zurücksetzen
oder Wechsel der Zuständigkeit wird derselbe Rückstand beim nächsten
Schichtbeginn nicht erneut addiert.

## Statusausgaben und ganze Pakete

**30.12.2026 · Der Binärlauf von #2995 ist bytegenau reproduziert.**
In den [vier vollständigen Drucksimulationen](https://github.com/Nibbels/Repetier-Firmware/blob/8a35cff03b7f55f5155ebf5e3a543d469e0ebc39/research/task0032-ports/joint/wait_actual.md)
mit 0, 200, 275 und 500 ms Pause vor N238 kommt von ACK15 bis ACK269
genau einmal `busy: processing` hinzu, zwischen ACK78 und ACK79.
Die 18 Bytes werden einzeln veröffentlicht. Zu keinem Zeitpunkt
stehen in diesem Abschnitt mehr als acht Bytes im Software-Sendering.
Drei frühere Busy-Zeilen und ein `wait` gehören zum Vorlauf.

**Was die Firmware garantiert.** Die [vier X44-Programme](https://github.com/Nibbels/Repetier-Firmware/blob/8a35cff03b7f55f5155ebf5e3a543d469e0ebc39/research/task0032-ports/joint/wait_notices.md)
zeigen, dass eine reguläre Bestätigung die Busy-Uhr nicht zurücksetzt.
In der geprüften G1-Folge ohne andere Ausgabepfade genügen höchstens
1.000 ms pro Annahmeabstand und 1.999 ms über fünf Abstände.
Damit entfällt `wait` und höchstens eine Processing-Zeile kommt hinzu.
Bei höchstens elf Softwarebytes nach ACK15 sind zunächst höchstens 57,
anschließend höchstens 58 der 63 nutzbaren Plätze nötig.

**Warum die Paketenden jetzt mitgezählt werden können.** Für den
Fünf-Paket-Host ohne zusätzliche Pause gilt unter den [geprüften
Bedingungen](https://github.com/Nibbels/Repetier-Firmware/blob/8a35cff03b7f55f5155ebf5e3a543d469e0ebc39/research/task0032-ports/joint/wait_latebytes.md) die stärkere Grenze für alle
253 Zuordnungen von ACK17/N21 bis ACK269/N273. Das gesamte Paket
n + 4 endet vor dem letzten X von n − 1. Bei bis zu vier Plätzen
begrenzt der Planer die Schrittfrequenz. Bei mehr als vier Plätzen
steht die vorherige Bewegung noch vollständig aus und gibt dem
Sender zusätzliche Zeit. Die Rechnung deckt zusammengefasste
Bewegungen ab. Unter dem regulären X-Zeitanker verbleiben mindestens
3.978 Takte. Das ist eine Leitungsgrenze. Ohne Annahmen zum
Empfang folgt daraus keine vollständige Lesung durch die Firmware.

**Heizfreigabe und Empfang.** Die [gemeinsame Aufzeichnung](https://github.com/Nibbels/Repetier-Firmware/blob/8a35cff03b7f55f5155ebf5e3a543d469e0ebc39/research/task0032-ports/joint/wait_grants.md)
prüft alle positiven Hotend-Freigaben von Beginn N15 bis Ende LF273.
In keiner Fahrt berührt ein Binärpaket das Fenster vom IN bis
537 Takte nach der CLI. Der Mindestabstand beträgt 5.447 Takte.
In der langen Pause gibt es zwei Freigaben bei leerer Queue.
Auch dort ist der Sender schon abgeschaltet. Die gemeinsamen
Vorlaufstücke zählen in jeder Fahrt mit. Andere Phasen und zwei
gleichzeitig angeforderte Heizungen bleiben eigene Fälle.

Die folgenden älteren Abschnitte halten die Zwischenrechnungen
fest. Der Druckertest bleibt zurückgestellt.

## Bewegungsqueue beim Empfang von N21

**Bei der regulären Heizfreigabe nach ACK17 kann die Bewegungsqueue
während der ersten fünf Byteenden von N21 im untersuchten Auftrag
nicht leer sein.** N16 ist bereits eingereiht und noch nicht fertig.
N17 kann noch nicht aktiv sein. Die Rechnung verlangt den regulären
Vorlauf ab M400, den Fünf-Paket-Host ohne zusätzliche Pausen und die
unten genannten Grenzen. Ob sich die Heizfreigabe und diese
Byteenden tatsächlich überlappen, bleibt offen.

**Warum N16 schon eingereiht ist.** Der [Befehlsweg](https://github.com/Nibbels/Repetier-Firmware/blob/4eff9ca6a4a9fed0ff9bb61a669a106336fe2ae4/research/task0032-ports/joint/wait_arrival.md)
hat nur zwei G-Code-Plätze. Bei Annahme von N17 darf höchstens
N16 noch auf Ausführung warten. Vor der nächsten regulären
Temperaturprüfung führt die äußere Schleife den ältesten Befehl aus.
Beim zweiten Empfangsaufruf nach der Temperaturprüfung im Leerlauf
war die Befehlsqueue vorher leer. Dann war N16 schon ausgeführt.
Hierfür müssen die G1 wirklich angenommen und als Bewegung
veröffentlicht werden. Bedienung, Diagnose, Abbruch, Scan, Startline,
Abschluss und andere Aufrufer bleiben ausgeschlossen.

Zwei mögliche Abkürzungen zur Heizprüfung entfallen.

* Nach erfolgreichem M400 und ohne weitere Produzenten stehen
  vor N16 höchstens fünf und vor N17 höchstens sechs der
  [40 Bewegungsplätze](https://github.com/Nibbels/Repetier-Firmware/blob/4eff9ca6a4a9fed0ff9bb61a669a106336fe2ae4/research/task0032-ports/joint/wait_occupancy.md) an.
  Eine neue Gruppe aus vier Aufwärmplätzen verlangt eine leere
  Queue. Erst vor N51 lässt die Zählung allein 40 Plätze zu.
* Nach ACK15 dürfen noch bis zu elf Softwarebytes anstehen,
  einschließlich der vier älteren Zeichen von M110. Bis ACK16 und danach bis ACK17
  dürfen jeweils 18 weitere Bytes zusätzlich zu den Antworten
  entstehen. [ACK17 passt](https://github.com/Nibbels/Repetier-Firmware/blob/4eff9ca6a4a9fed0ff9bb61a669a106336fe2ae4/research/task0032-ports/joint/wait_replyspace.md)
  dann selbst ohne TX-Entnahme mit insgesamt höchstens 61 von
  63 Bytes. In 256 Kontrollen je Programm an allen 64 Ringpositionen
  passen sieben Antwortbytes noch bei 56 belegten Plätzen. Bei 57
  genügt nach dem Aufschub eine Entnahme zur Veröffentlichung.

**Warum N16 noch nicht fertig ist.** Die [Senderegel](https://github.com/Nibbels/Repetier-Firmware/blob/4eff9ca6a4a9fed0ff9bb61a669a106336fe2ae4/research/task0032-ports/joint/wait_wireprefix.md)
erlaubt dem Host, auf die Bestätigungen zu warten. Schon N20 ist vor
der 107. von 1.402 X-Flanken von N15 vollständig übertragen. LF15
kann daher vor dem ersten X von N16 kein altes UDR mehr belegen.
Ein dort wartendes Zeichen zählt bereits zu den höchstens 25 Bytes
bis LF16 oder dieses LF ist selbst schon entnommen.

Mit den [vollständigen X-Fenstern](https://github.com/Nibbels/Repetier-Firmware/blob/4eff9ca6a4a9fed0ff9bb61a669a106336fe2ae4/research/task0032-ports/joint/wait_backlog.md)
und 1.570 Takten je Innenabstand beginnt N21 damit spätestens
7.478 Takte vor der letzten X-Flanke von N16. Nach dem fünften
Byte bleiben mindestens **4.278 Takte**. Elf Bytes sind vor der
Flanke vollständig übertragen. Nur bei verlustfreiem Empfang bis
einschließlich des erkannten zwölften Starts ohne fremde Entnahme
müssen dann auch mindestens neun UDR-Lesungen abgeschlossen sein.
Die Aussage über die Queue während der ersten fünf Byteenden
verwendet diese spätere Verlustfreiheit nicht.

**Bezug zum E-Dienst und zur offenen Z-Korrektur.** Wenn bereits
eine Bewegung aktiv ist, überspringt der reguläre Timer1 den
Z-Wartetest für die Übernahme. Andernfalls erfüllt die belegte
Queue jetzt eine der Voraussetzungen des [Vier-Bild-Vergleichs](https://github.com/Nibbels/Repetier-Firmware/blob/4eff9ca6a4a9fed0ff9bb61a669a106336fe2ae4/research/task0032-ports/joint/wait_live.md).
Beim Referenzgitter mit ausgeglichenem Start, konstantem nominalem Z
und den dortigen SenseOffset-Bedingungen bleiben bis N17 höchstens
32 positive und keine beweglichen negativen Korrekturschritte.
Eine Korrektur darf also offen sein. Bei regulärem Platz, den
geprüften Uhren, freiem RX bei TX-Auswahl und erstem Byteende
im TX genügen an `0xec26 × 0xe438` auf den 10.196 gemeinsamen
Phasen auch mit einem frühen E-Dienst höchstens
**84 + 171 + 231 + 82 = 568 Takte** bis RX1 vollständig zurückkehrt.
Die spätere Empfangsfolge ist davon nicht erfasst.

**Weitere Antwortfenster.** Für ACK17 bis ACK269 gilt unter
den Bedingungen der [erweiterten Rechnung](https://github.com/Nibbels/Repetier-Firmware/blob/4eff9ca6a4a9fed0ff9bb61a669a106336fe2ae4/research/task0032-ports/joint/wait_backlog.md)
die belegte Queue während der ersten fünf Byteenden von Paket
n + 4 bei einer solchen Heizfreigabe nach ACK n. Dafür sind in
jedem gleitenden Fenster von fünf Antwortabständen **zusammen**
höchstens 18 Zusatzbytes erlaubt, ebenso in den kürzeren
Anfangsstücken. Das ist strenger als die einzelne N21-Rechnung.
Bei freier Planung bleiben im engsten Fall 1.138 Takte nach
dem fünften Byte. Bei einem tatsächlich vollen Puffer können
bis zum Ende der nächsten fünf Pakete höchstens zehn der 40
Plätze frei geworden sein. Am Auftragsende zählt nur der Rest.

Das sind **253 Zuordnungen von Antworten zu Paketen**. Die
allgemeinen 214 bzw. 273 Adresspaare bleiben unverändert.
Der zusammengefasste Aufruf in `wait_backlog.py` prüft auch
die vorherige Aktivierung und die 16 gebundenen Berichte.
834 lokale Tests in `joint` und 54 der Automatisierung bestanden.
Firmware und CI-Eingaben blieben unverändert.

**Offen** sind insbesondere die tatsächlichen Ausgaben zwischen
den Antworten, andere Empfangsfenster vor der Veröffentlichung
von ACK17 oder später im Paket und die Timer1-Wege während
aktiver Bewegung. Die vorbereiteten Leerlaufverluste bleiben
als Gegenproben erhalten. H1 bis H4 und der Druckertest bleiben offen.

## Heizfreigabe beim Warten auf Z

**Bei `0xec26 × 0xe438` reproduzieren alle vier X44-Programme im
vorbereiteten UART-Modell den Verlust des dritten Bytes.** Der
Z-Korrekturschritt ist bereits ausgegeben, ein Queue-Eintrag wartet,
die Heizfreigabe ist unterbrochen und COMPA führt vor dem ersten
RX einen E-Schritt aus. Ohne älteren Empfangsrückstand genügt dabei
ein normaler TX ohne Resend-Marker. Ob diese Zustände aus einem
vollständigen Druck gleichzeitig entstehen, ist offen. Die
[vier bisherigen Druckläufe](Task0032-solo-groups.md#welche-der-offenen-adressen-die-cpu-erreicht)
haben keinen solchen gemeinsamen Eintritt gezeigt. Der Druckertest
bleibt zurückgestellt.

### Was im Interpreter geschieht

Der [gemeinsame Prüfer](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/wait_replay.md) führt die
Befehle von Arduino #2995 und Native #1431 sowie Arduino #3000
und Native #1436 aus. Er prüft je Bild 1.289 verschiedene abgerufene
Befehlsadressen. Die [Heizfunktion](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/wait_grant_trace.md)
erreicht nach genau 40 Takten die CLI. An dieser Grenze ist Timer1
neu fällig. Innerhalb des alten Timer1 kommen zwei Sendeinterrupts
vor. Ab der zweiten TX-Auswahl vergehen nach dem TX noch 611 Takte
bis zum Ende von Timer1 und 392 bis zur ersten Öffnung nach der
Heizfreigabe. Ein [E-Schritt](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/wait_erx.md) vor RX1
kostet 231 Takte, der dazwischen ausgeführte POP zwei. RX braucht
33 Takte bis zum Lesen.

| TX am letzten Z-Test | Lesen mit E zuerst | Eindeutiger Verlust bei erstem Byteende | Gleichstand | Lesen mit RX zuerst |
|---|---:|---|---:|---:|
| 74 Takte ohne Marker | 1.343 | 1–30 | 31 | 1.110 |
| 84 Takte mit Markertreffer | 1.353 | 1–40 | 41 | 1.120 |

Die Zahlen sind Takte ab der letzten TX-Auswahl. Der
[Vier-Byte-Vergleich](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/wait_overlap.md) prüft 632
Fälle je Bild bei 16 MHz, 250.000 Baud, 640 Takten pro Byte und
angenommenem Start 608 Takte vor dem jeweiligen Byteende.
Bei erstem Byteende in Takt 16 endet das dritte Byte bei 1.296.
Der vierte Start bei 1.328 verdrängt es aus dem Schieberegister.
Bei frühem RX werden in allen 74 bzw. 84 Zeitlagen die ersten
drei Bytes übernommen. Die Positionen sind keine Ausfallquoten.
Die beiden Gleichstände bleiben abhängig vom Ereignismodell.

Die [960 Grundfälle](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/wait_grant_pair.md) je Bild
mit 71.280 Lagen der ersten Byteankunft prüfen die beiden Heizkanäle
und auch zu alte Reservierungen. In 240 Fällen hält die Resend-Sperre
die gelesenen Bytes aus dem Softwarepuffer. Diese Verwerfungen sind
beabsichtigt. Ein [früherer E-Schritt](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/wait_eprev.md)
erzeugt separat die beiden angesetzten E-Vergleichsziele. Für den
vollständigen Vorlauf fehlen unter anderem die vorherige Schrittbilanz,
PWM, Z-Ziel, Heizticket und Senderzustand im selben Ablauf.

### Referenzschicht und sechs frühere Z-Vergleiche

**Für den Referenzdruck fehlt dem vorbereiteten Verlust bei
`0xec26 × 0xe438` der nötige Z-Rückstand.** Das ist ein bedingter
Nachweis für die Testschicht. Die vorbereiteten Verlustfälle bleiben
in den vier X44-Programmen reproduzierbar. Es gibt keine Änderung
der Firmware, keine erneute Simulation des gesamten Drucks und keinen Gerätetest.

**Belegte Queue.** Der [V2-Auftrag](https://github.com/Nibbels/Repetier-Firmware/blob/92ceb116653f685de97822a9f1b90ade6e7f4e71/research/task0032-ports/joint/wait_job.md) umfasst 256 G1 von N15
bis N270 mit 9.174 nominellen X-Schritten. Nach ausgeglichenem
M400, bei unverändertem Testgitter, nominalem Z = 256 und regulär
freigegebenem SenseOffset bleiben höchstens acht Schritte abwärts
und 38 aufwärts offen. Für die Kombination aus Korrekturpuls und
anschließendem Warten wären vor dem Puls mindestens 322 nötig.
Die [Verknüpfung mit der Queue-Übernahme](https://github.com/Nibbels/Repetier-Firmware/blob/92ceb116653f685de97822a9f1b90ade6e7f4e71/research/task0032-ports/joint/wait_live.md) verlangt einen
normalen Eintrag mit TaskId null und freiem Bit 7. Sie prüft auf
allen vier Programmen 8.679 Adressen. Bei anfangs leerem RX und
erstem Byteende während TX gelten bis zur ersten Empfangslücke
folgende Grenzen ab TX-Auswahl.

| Angenommene TX-Dauer | RX1 beendet auf 10.196 gemeinsamen Phasen | RX1 gelesen auf allen 16.384 bei freier Timer3-Probe in B |
|---|---:|---:|
| Bis 74 | 558 | 1.202 |
| Bis 84 | 568 | 1.212 |

Bei direktem Anschluss von N21 an N20 liegt nach der
[Rechnung zur ersten X-Fahrt](https://github.com/Nibbels/Repetier-Firmware/blob/92ceb116653f685de97822a9f1b90ade6e7f4e71/research/task0032-ports/joint/wait_job_e.md) das Ende von N21 noch vor der
letzten X-Flanke von N15. Vor Aktivierung fehlt beim ausgeglichenen
Start der E-Auftrag. Während der aktiven Fahrt sperrt der
Bewegungszeiger den Weg zu `0xec26`.

**Leere Queue.** [Bei ausgeglichener Z-Korrektur](https://github.com/Nibbels/Repetier-Firmware/blob/92ceb116653f685de97822a9f1b90ade6e7f4e71/research/task0032-ports/joint/wait_clear.md) ergeben
211 Zustände höchstens 317 Takte vom Wiedereintritt an der CLI bis
einschließlich RETI. Bei ausgeschaltetem E-Timer dauert es unter
den geprüften Heiz- und Eintrittsbedingungen bis zum ersten Lesen
höchstens 1.154 Takte. Für höchstens einen leeren E-Dienst, freie
Heizprobe, stepperWait null und freien Vergleichstest beim frischen
Timer1 sind es 1.143. Die leere Queue mit offenem Z- oder E-Auftrag
ist davon getrennt.

**Wenn Z tatsächlich wartet.** Der [Vorlauf mit fünf Vergleichen](https://github.com/Nibbels/Repetier-Firmware/blob/92ceb116653f685de97822a9f1b90ade6e7f4e71/research/task0032-ports/joint/wait_zbound.md)
und der [Übergang zum sechzehnten](https://github.com/Nibbels/Repetier-Firmware/blob/92ceb116653f685de97822a9f1b90ade6e7f4e71/research/task0032-ports/joint/wait_bridge.md) berücksichtigen alte
Dienste, die möglichen E-Flagwege und die Zählergrenzen. Daraus
ergeben sich zwei voneinander getrennte Ausschlüsse.

* [Normale Antworten](https://github.com/Nibbels/Repetier-Firmware/blob/92ceb116653f685de97822a9f1b90ade6e7f4e71/research/task0032-ports/joint/wait_supply.md) auf N16 und N17 beim Fünf-Paket-Host
  mit 640 Takten Reaktion reichen für die [benötigten Zeichenstarts](https://github.com/Nibbels/Repetier-Firmware/blob/92ceb116653f685de97822a9f1b90ade6e7f4e71/research/task0032-ports/joint/wait_shifts.md)
  nicht aus. Nach −3.200 sind acht Zeichen erforderlich, nach LF16
  stehen nur sieben zur Verfügung. Beim direkten Anschluss muss LF16
  rechtzeitig begonnen haben. Bei früherem Reglerbeginn genügen
  für die späteste Übertragung bis zum LF-Start höchstens 11.157 Takte
  beim Hotend und 11.738 beim Bett. Verfügbar sind 11.974.
  Beim späteren Reglerbeginn widerlegen die freien Auswahlstellen
  den nötigen Rückstau. Geprüft sind neun Reglerverläufe, alle
  22 Startpositionen, vier Zeichenlagen und x von 1 bis 32.
  Die [PWM- und E-Bedingungen](https://github.com/Nibbels/Repetier-Firmware/blob/92ceb116653f685de97822a9f1b90ade6e7f4e71/research/task0032-ports/joint/wait_counts.md) bleiben erforderlich.
* [Nach einem stehenden X-Ende](https://github.com/Nibbels/Repetier-Firmware/blob/92ceb116653f685de97822a9f1b90ade6e7f4e71/research/task0032-ports/joint/wait_end.md) bleiben unter den angegebenen
  Bewegungs- und Dienstbedingungen höchstens drei Rückschritte.
  Ist der Vorhalt spätestens bei −17.966 freigegeben und kommt
  kein neuer Auftrag hinzu, endet der letzte ausführbare Rückpuls
  bei I = 36 spätestens bei −555, bei I = 40 spätestens bei −43.
  Ein gehaltener Gegenschritt darf stehen bleiben. Bei I = 36
  und dem geprüften Z- und Heizweg genügt danach auch mit einem
  leeren E-Dienst die erste Lesung bis 1.257 bzw. 1.267 bei TX
  von 74 bzw. 84 Takten. Null ist jeweils der Heizaufruf.
  Die Lesezeiten zählen ab der späteren TX-Auswahl.

**Kürzere Z-Wartefolgen.** Der [getrennte Lauf mit einem bis fünf
Vergleichen](https://github.com/Nibbels/Repetier-Firmware/blob/9ad38a7bff7db722b4541385572992bad608febb/research/task0032-ports/joint/wait_span.md) prüft 60 Startfälle bei festem E-Intervall 36.
Dazu gehören zwei oder drei offene Rückschritte, die Richtung und
drei Restwerte. Beim ersten betrachteten Treffer sind der vorherige Timer1,
COMPB und Überlauf erledigt. COMPA darf bereits fällig sein,
darf aber noch nicht laufen.
Die E-Uhr ist aktiv. Die Zeit bis zur Auswahl des Rückpulses
muss zum Fenster −1.785 bis −1.720 passen. Mit den neun Heizwegen,
den beiden späten PWM-Diensten vor null und höchstens 163 eigenen
Vordergrundtakten je Lücke außerhalb des Reglers bleiben acht
Fälle offen. Bei frischem E-Start, Rest null bereits vor dem Start
und noch keiner A-Auswahl sind alle 20 entsprechenden Fälle
ausgeschlossen.

Unter den [zusätzlichen Bedingungen am stehenden X-Ende](https://github.com/Nibbels/Repetier-Firmware/blob/9ad38a7bff7db722b4541385572992bad608febb/research/task0032-ports/joint/wait_release.md)
mit Vorhaltfreigabe spätestens zum Einstieg bleiben davon **drei
der 60 Fälle**. Bei ausschließlich vorwärts gebuchter Grundmenge
setzt der negative Saldo einen früheren physischen E-Schritt voraus.
Ohne Reset bleibt das Restwort null. Ein noch nötiger Richtungswechsel
erfordert hier den frischen Start. Die drei offenen Fälle haben
daher bereits passende Rückrichtung.

| Einstieg | Rückschritte offen | Benötigte Auswahl | OCR0A beim Einstieg |
|---|---:|---|---|
| Vergleich 15 bei −5.962 | 3 | zweiter Puls | 126 bis 145 |
| Vergleich 16 bei −2.961 | 2 oder 3 | erster Puls | 173 bis 185 |

Vergleiche 12 bis 14 als Einstieg scheiden in dieser Rechnung aus.
Die vorbereitete 184 bei Vergleich 16 bleibt enthalten. Die
Zeitgrenzen für den vorherigen E-Dienst sind jetzt unabhängig
von der Ausgabe prüfbar. Die 60 Fälle sind weder Adresspaare
noch Häufigkeiten im Druck.

**Wiederholung.** Die [gemeinsame Prüfung](https://github.com/Nibbels/Repetier-Firmware/blob/92ceb116653f685de97822a9f1b90ade6e7f4e71/research/task0032-ports/joint/wait_history.md) bindet 15
Berichte für die vier Programme und zwei gesonderte Ergebnisse für
Quelle und Referenz. Getrennt liefen die Prüfungen der leeren Queue,
der kürzeren Z-Folgen und der Vorhaltfreigabe. Alle 275 lokalen
Tests bestanden. Die gemeinsame JSON-Zeile
einschließlich LF hat SHA-256
`2874dbd6dcd4a3bcb2642df0abd917084063506bc5911126d903575945fb67b3`.
Die bisherigen neun Berichte und die folgenden früheren Ergebnisse
bleiben als Vergleich erhalten.

### Voriger Timer1 bei den drei kurzen Z-Fällen

**Alle drei Fälle scheiden beim direkten Übergang vom regulären
X-Ende aus.** Die [alte E-Uhr](https://github.com/Nibbels/Repetier-Firmware/blob/66c344d37c8ac767cfeed49c8ad59b1cb138a0f6/research/task0032-ports/joint/wait_settle.md) steht bei den
betrachteten Salden bereits vor dem letzten X-Schritt. Erst nach
Freigabe des Vorhalts kann der Extruder die Richtung wechseln.
Vom Richtungswechsel bis Vergleich 15 wären mindestens 1.086 Takte
nötig, bis Vergleich 16 mindestens 1.527. Mit einem zusätzlichen
Rückpuls vor Vergleich 16 wären es 4.087.

Die [17 Öffnungen am Ende des vorigen Timer1](https://github.com/Nibbels/Repetier-Firmware/blob/66c344d37c8ac767cfeed49c8ad59b1cb138a0f6/research/task0032-ports/joint/wait_return.md)
und die [Zeitgrenzen für PWM und UART](https://github.com/Nibbels/Repetier-Firmware/blob/66c344d37c8ac767cfeed49c8ad59b1cb138a0f6/research/task0032-ports/joint/wait_close.md) lassen
höchstens **1.049 Takte** bis zum unmittelbar folgenden Treffer zu.
Die kleinste Reserve beträgt **37 Takte**, auch mit 84 Takten für
TX innerhalb des X-Abschlusses. Für die spätere Folge gelten deren
eigene TX-Bedingungen. Der [getrennte Vergleich der Z-Zeit](https://github.com/Nibbels/Repetier-Firmware/blob/66c344d37c8ac767cfeed49c8ad59b1cb138a0f6/research/task0032-ports/joint/wait_cadence.md)
prüft zusätzlich den letzten Z-Schritt und das Korrekturziel.
Die vier X44-Programme stimmen in den geprüften Pfaden überein.
Die PWM-Kosten aus Arduino #2995 bleiben eine Voraussetzung für die
Übertragung. Der vorbereitete Empfangsfall bleibt reproduzierbar.

### Zwischenaufrufe und Z-Motor

**Auch mit beliebig vielen der geprüften regulären Z-Warteaufrufe
bleibt keiner der drei Einstiege übrig.** Das Ergebnis gilt am
Paar `0xec26 × 0xe438` für die bisherige E-Pulsfolge, eine belegte
Queue nach dem stehenden X-Ende, bewegliche negative Korrektur,
unveränderten Besitzer und die [vollständigen Zeit- und
Betriebsbedingungen](https://github.com/Nibbels/Repetier-Firmware/blob/c6b8c58fccb340ebcbca855c2609fe2be59b3ffb/research/task0032-ports/joint/wait_junction.md). Es enthält die
[pulsfreien Folgen](https://github.com/Nibbels/Repetier-Firmware/blob/c6b8c58fccb340ebcbca855c2609fe2be59b3ffb/research/task0032-ports/joint/wait_earlier.md) und die [sechs Wege des
Z-Motors](https://github.com/Nibbels/Repetier-Firmware/blob/c6b8c58fccb340ebcbca855c2609fe2be59b3ffb/research/task0032-ports/joint/wait_pulse.md), darunter eine Flanke beim Aufwachen.

| Weg bis zum Einstieg | Mindestens fehlende Takte | Was die Grenze bestimmt |
|---|---:|---|
| Direkt vom X-Ende | 37 | Letzte Öffnungen im X-Aufruf |
| Nur Richtungswahl, mindestens ein Warteaufruf | 85 bei 15, 92 bei 16 | Erste Öffnung des Folgeaufrufs |
| Richtung und Rückpuls, ein regulärer Warteaufruf ohne Aufteilung | 37 | TOP bleibt 3.000, auch beim Aufwachen mit Puls |
| Richtung und Rückpuls, mindestens zwei reguläre Warteaufrufe | 95 | Rückpuls spätestens bei −5.208, benötigt ab −5.113 |
| Aufteilung direkt vor 16 | 387 | Zeit vom Z-Puls im Zwischenaufruf bis zur nötigen Z-Probe bei 17 |

Beim Aufwachen erreicht die letzte Probe unter Einrechnung beider
PWM-Dienste höchstens 2.852. Ohne deren Mindestpreis genügt 2.868.
Die Anhebung würde den Sollwert erst oberhalb von 2.872 verlängern.
Der [reine Zwischenaufruf](https://github.com/Nibbels/Repetier-Firmware/blob/c6b8c58fccb340ebcbca855c2609fe2be59b3ffb/research/task0032-ports/joint/wait_debt.md) übernimmt das echte
Restwort und gibt die Z-Flanke aus. Bis Vergleich 17 bleiben dann
höchstens 4.854 Takte Gutschrift. Die [Stufenprüfung](https://github.com/Nibbels/Repetier-Firmware/blob/c6b8c58fccb340ebcbca855c2609fe2be59b3ffb/research/task0032-ports/joint/wait_clamp.md)
begrenzt die Zeit bei 16 auch ohne exakte Vorgabe von 48.016.

### Zeitlage vor der Heizfreigabe und Byte vier

**Der letzte reguläre Wartevergleich bei −2.961 ergibt sich aus
dem Eintritt in die Heizfunktion bei null und dem Treffer bei +40.**
Die [Rückrechnung](https://github.com/Nibbels/Repetier-Firmware/blob/5747ce99a8f34c9f0583eede13a264d777c06e8a/research/task0032-ports/joint/wait_anchor.md) setzt weder den
vorletzten Vergleich bei −5.962 noch leere Timer0-Flags voraus.
Endet X unmittelbar vor +40, fehlen selbst bei passender E-Richtung
mindestens 74 Takte. Für die untersuchte Folge aus zwei physischen
E-Schritten bei I = 36 scheidet auch ein erster Puls [vor Freigabe
des X-Vorhalts](https://github.com/Nibbels/Repetier-Firmware/blob/5747ce99a8f34c9f0583eede13a264d777c06e8a/research/task0032-ports/joint/wait_limit.md) aus. Er könnte spätestens
bei −1.833 gewählt werden, benötigt wird er frühestens bei −1.785.
Diese Grenze setzt den intakten primären Zeitanker und unveränderte
E-Grundbuchungen voraus.

Die [6.720 Kombinationen aus Z-Stufe und Zeit](https://github.com/Nibbels/Repetier-Firmware/blob/5747ce99a8f34c9f0583eede13a264d777c06e8a/research/task0032-ports/joint/wait_phaselevel.md)
prüfen die Sendephase separat. Für die letzte Öffnung wäre bei
sonst gleicher Belegung −483 nötig. Der geänderte Vorlauf erlaubt
frühestens −480. In der [durchlaufenden Gegenprobe](https://github.com/Nibbels/Repetier-Firmware/blob/5747ce99a8f34c9f0583eede13a264d777c06e8a/research/task0032-ports/joint/wait_handoff.md)
beginnt die Heizfunktion bei +6. Timer1 trifft bei `0xe408` ein,
sechs eigene Takte vor `0xe438`. Beide angenommenen Reihenfolgen
am gleichzeitigen COMPB-Flag ergeben denselben Befund. Die reale
Reihenfolge bleibt offen.

| Vorbereitung je X44-Programm | FIFO beim Start von N21-Byte fünf | Was mit Byte vier geschieht |
|---|---|---|
| 22 von 80 Originalfällen | Byte zwei und drei | Aus dem Schieberegister verworfen |
| 58 von 80 Originalfällen | Byte drei und vier | Gelesen |
| 2.520 Fälle mit geänderter Z-Folgestufe | Nur Byte vier | Anschließend in den Ring übernommen |

Die [Empfangsprüfung](https://github.com/Nibbels/Repetier-Firmware/blob/5747ce99a8f34c9f0583eede13a264d777c06e8a/research/task0032-ports/joint/wait_suffix.md) endet vor Abschluss
von Byte fünf. Die Fallzahlen beschreiben gezielt vorbereitete
Modellzustände. Die Firmware blieb unverändert. Die
[gemeinsame Wiederholung](https://github.com/Nibbels/Repetier-Firmware/blob/5747ce99a8f34c9f0583eede13a264d777c06e8a/research/task0032-ports/joint/wait_closure.md) stimmt auf
Arduino #2995 und #3000 sowie Native #1431 und #1436 überein.
Alle 357 Tests der Wartepfade bestanden. Die abschließende JSON-Zeile
hat SHA-256 `d7fcce3d37c3df2f1e51a6316a04d6094c861058c07911bdc92ca78faf563d8a`.

### Neue E-Buchungen und leere Queue

**Nachfüllen allein bucht keinen E-Schritt.** Maßgeblich ist der
letzte reguläre stehende Abschluss einer produktiven Fahrt vor dem
inaktiven Zielaufruf. Die [Quellprüfung](https://github.com/Nibbels/Repetier-Firmware/blob/81979c7b350260e92ab263ffae9eea741008c435/research/task0032-ports/joint/wait_writers.md)
unterscheidet 41 mögliche Belegungen bei inaktivem Platz. Die
[vier IRQ-Graphen](https://github.com/Nibbels/Repetier-Firmware/blob/81979c7b350260e92ab263ffae9eea741008c435/research/task0032-ports/joint/wait_owners.md) bestätigen auch bei
leerer Queue, dass Timer1 im echten Z-Warten weder den Zähler der
Queue liest noch den E-Auftrag ändert. Das gilt ebenfalls beim
reinen Zwischenvergleich. Für den Leerlauf unterhalb der Schwelle
muss der Vorhalt bereits null sein.

**Ein neu aktivierter Platz** startet bei Ruhe mit Eintritt null.
Die [288 Aktivierungen je Bild](https://github.com/Nibbels/Repetier-Firmware/blob/81979c7b350260e92ab263ffae9eea741008c435/research/task0032-ports/joint/wait_activation.md) beziehen
auch vorbereitetes positives `vStart` ein. Bei der primären
Beschleunigung bis 914.280 Schritte/s² und intaktem Zeitanker
vergehen bis zum ersten produktiven Termin mindestens 23.669 Takte.
Das übersteigt die 18.006 Takte zwischen den Vergleichen 11 und 17.
Ein früherer Start oder eine Verkettung braucht eine eigene Prüfung.

**Letzter produktiver Schritt.** Bei N X-Schritten und e < N
E-Grundbuchungen fehlt im letzten Slot bereits die Grundbuchung
für einen ECMP-Übertrag. Die [Rechnung über die letzten 16 Abstände](https://github.com/Nibbels/Repetier-Firmware/blob/81979c7b350260e92ab263ffae9eea741008c435/research/task0032-ports/joint/wait_lastbook.md)
lässt bei I = 36 unter den dortigen Last- und Bewegungsbedingungen
drei X je E mit ECMP bis 1.684.808 / 8.388.608 zu. Bei fünf X je E
darf das Verhältnis bis eins reichen. Bei e = N gewinnt E die
Primärachse. Der letzte Schritt kann dann zwei Vorwärtsschritte
buchen, auch wenn die Queue anschließend leer ist. Die Zeitrechnung
für X gilt hier nicht.

**Leere Queue mit offenem Z.** Bei aktivem Ausgleich, freier
Heizprobe, anfangs leerem RX und den [geprüften Eintrittsbedingungen](https://github.com/Nibbels/Repetier-Firmware/blob/81979c7b350260e92ab263ffae9eea741008c435/research/task0032-ports/joint/wait_vacant.md)
auf den 10.196 gemeinsamen Phasen gelten folgende Obergrenzen ab TX
bei höchstens 84 Takten Sendedienst. Der erste Abschluss x liegt
im TX. Das nächste Byte folgt frühestens nach 640 Takten.

| Ablauf unterhalb oder an der Warteschwelle | Lesen RX1 bis | Strenge Grenze ab x | FIFO-Modell ab x |
|---|---:|---:|---:|
| Nach Z-Puls ohne E-Dienst | 1.278 | 1 | 1 |
| Mit aufgeteilter Restzeit ohne E-Dienst | 1.310 | 31 | 1 |
| Mit frühem E-Puls und neuem Timer1 frühestens bei 1.473 | 1.337 | 58 | 26 |

Für die letzte Zeile genügen TCNT1 bis 1.523 sowie die Summe aus
Z-Zeitbasis und Zähler bis 4.525 bei TX. Es gelten jeweils auch
die Voraussetzungen an die Z-Probe und an die alte Rückkehr.
Die 936 vorbereiteten Timer1-Aufrufe je Programm umfassen 288
Aufteilungen. Die Fristen gelten bis zur ersten Empfangslücke.

**Die Wartegrenze im durchlaufenden N21-Modell.** Bei 322 offenen
negativen Schritten vor dem Z-Puls bleiben 321 übrig. Damit wartet
Timer1 unabhängig von der Queue. Bei 321 bleiben 320, und die leere
Queue führt über den Leerlauf. Die [beiden benachbarten Fälle](https://github.com/Nibbels/Repetier-Firmware/blob/81979c7b350260e92ab263ffae9eea741008c435/research/task0032-ports/joint/wait_crossing.md)
verwenden dieselben Eingangsdaten und drei Stände des
Entspannungszählers. Bei 322 fallen jeweils 22 von 80 Fällen aus.
Bei 321 bleiben alle vier N21-Bytes in allen 80 Fällen erhalten.
Mindestens 19 Takte bleiben bis zum erkannten fünften Start.
Die strengere Frist vor Abschluss von Byte vier ist bei schon
negativer Richtung verfehlt. Die Firmware blieb unverändert.

**Leerlauf unterhalb der Schwelle.** Bei intakter Heizfreigabe
und den regulären [Übergängen des Vorhalts](https://github.com/Nibbels/Repetier-Firmware/blob/b17fa593287b1ae091eb60883b0a2da41dae9563/research/task0032-ports/joint/wait_relax.md)
erreicht die leere Queue den Leerlauf mit Vorhalt null. Ein
abgelaufener Heizvergleich kann Vorhalt hinterlassen. Die
Fehlermarkierung verhindert dann die neue E-Freigabe. Bei einem
[offenen Rest von 1 bis 320](https://github.com/Nibbels/Repetier-Firmware/blob/b17fa593287b1ae091eb60883b0a2da41dae9563/research/task0032-ports/joint/wait_below.md) bleiben
in 6.899 vorbereiteten Abläufen je Programm die ersten vier
N21-Bytes erhalten. Das Raster umfasst alle 640 vorzeichenbehafteten
Abstände. In 3.120 Läufen kommt der zweite E-Puls vor dem Z-Puls.

**Früher E-Puls bei Kanal 0.** Unter den obigen Bedingungen
für die letzte Tabellenzeile begrenzt der [Hotend-Pfad](https://github.com/Nibbels/Repetier-Firmware/blob/b17fa593287b1ae091eb60883b0a2da41dae9563/research/task0032-ports/joint/wait_hotonly.md)
bei bisher ausgeschalteter Bettanforderung den Heizabschnitt auf
368 und den alten Timer1-Rest auf 593 Takte. Für TX bis 84 folgt
RX1 bis 1.311. Damit reicht das Startmodell für alle x, im
knappsten Fall mit zwei Takten Reserve. Die strenge Frist gilt
ab x = 32. Bei beliebiger Bettanforderung und bisher inaktivem
Hotend genügen im Leerlauf sogar 1.277 Takte. Bei beiden aktiven
Anforderungen reicht die allgemeinere Grenze von 1.324 erst ab
x = 13 für das Startmodell. Diese Aussagen enden an der ersten
Empfangslücke.

**Neue Buchungen im letzten Schritt.** Für das stehende X-Ende
bleiben unter den [geprüften Dichte- und Dienstbedingungen](https://github.com/Nibbels/Repetier-Firmware/blob/b17fa593287b1ae091eb60883b0a2da41dae9563/research/task0032-ports/joint/wait_density.md)
für die bisherige E-Phase 48 und 37 Takte Reserve, auch bei
der gesonderten Erweiterung des Vorhaltfaktors von 152 auf 189.
Bei [zwei Linien mit X = E = 1](https://github.com/Nibbels/Repetier-Firmware/blob/b17fa593287b1ae091eb60883b0a2da41dae9563/research/task0032-ports/joint/wait_singleline.md)
hält die erste einen positiven E-Schritt gegen die alte Richtung.
Die zweite kann mit ECMP zwei weitere buchen und die Richtung
noch vor der X-Flanke umschalten. Diese Quelle ist damit belegt.

**Vergleichswerte und Z-Uhr.** Mit Z-Stufe 15 und anfangs 322
negativen Schritten verliert der [vorbereitete Regler](https://github.com/Nibbels/Repetier-Firmware/blob/b17fa593287b1ae091eb60883b0a2da41dae9563/research/task0032-ports/joint/wait_compare.md)
für jeden alten OCR0A-Wert von 184 bis 200 bei bereits negativer
Z-Richtung in 22 von 40 Zeitlagen das vierte N21-Byte. Bei 183
und 201 bleibt es erhalten. Eine alleinige Prüfung der ursprünglichen
E-Phase genügt daher nicht. Die [Folgen mit Z-Flanken](https://github.com/Nibbels/Repetier-Firmware/blob/b17fa593287b1ae091eb60883b0a2da41dae9563/research/task0032-ports/joint/wait_age.md)
liefern unter vorgegebenen Zielwechseln die Stufen 10, 11 und 14.
Damit verschiebt sich der Heizbeginn um sechs Takte. Timer1 trifft
`0xe408`. Alle [4.200 Gegenproben je Bild](https://github.com/Nibbels/Repetier-Firmware/blob/b17fa593287b1ae091eb60883b0a2da41dae9563/research/task0032-ports/joint/wait_align.md)
behalten die vier Bytes. Stufe 11 ist eine Projektion gleicher
Gutschrift. Der konkrete direkte Vorgänger endet bei −3.031 und
ist somit bei −3.090 noch aktiv.

**Warum der Vorlauf scheitert.** Für die [späte Rücksetzung auf
Stufe 15](https://github.com/Nibbels/Repetier-Firmware/blob/b17fa593287b1ae091eb60883b0a2da41dae9563/research/task0032-ports/joint/wait_publish.md) könnte die Veröffentlichung
des neuen Z-Ziels allein noch in die 463 Takte passen. Gemeinsam
mit dem Regler fehlen nach RETI mindestens 1.646 Takte bis zum
vorbereiteten Einstieg. Für alle neun geprüften Wege bis zum
Heizbeginn fehlen unter den dortigen Wartebedingungen mindestens
1.038. Unabhängig davon verlangt der [Fünf-Paket-Betrieb](https://github.com/Nibbels/Repetier-Firmware/blob/b17fa593287b1ae091eb60883b0a2da41dae9563/research/task0032-ports/joint/wait_outlay.md)
bei den geprüften Preisen für PWM, Überlauf und RX, einer
Richtungswahl und höchstens einem Puls einen früheren Start von
CR aus ACK16. Mit höchstens 1.716 + 1.570 + 1.405 eigenen
Timer1-Takten ist spätestens −3.433 möglich. Zur Vorbereitung
bei −3.090 fehlen 343 Takte. Bei drei vollen E-Diensten reicht
diese letzte Abschätzung nicht.

**Bettanforderung aktiv.** Die [Gegenprobe mit beiden Kanälen](https://github.com/Nibbels/Repetier-Firmware/blob/3a8bfe298909722aef0b95645b9234e8e9b31305/research/task0032-ports/joint/wait_bed.md)
erhöht den Heizabschnitt von 368 auf 381 Takte. Bei 321 offenen
Schritten bleiben alle vier N21-Bytes in 1.933 Fällen je Programm
erhalten. Im Grundraster bleiben mindestens sechs Takte Reserve.
Bei 322 und Bettanforderung 91 verlieren je E-Richtung und
Entspannungszähler 40 von 80 Zeitlagen Byte vier. Alle 40 liegen
bei bereits negativer Z-Richtung. Schaltet der Bett-Ausgang bei
PWM-Stand 12 ab, dauert COMPB drei Takte länger. Timer1 trifft
jetzt `0xe432`. Alle 162 Kontrollen mit fallender Flanke je
Programm behalten die vier Bytes. Diese Ergebnisse betreffen
vorbereitete Zeitlagen. Die gemeinsame Entstehung der Vorgaben
ist offen.

**Wiederholung.** Der [gemeinsame Prüfer](https://github.com/Nibbels/Repetier-Firmware/blob/3a8bfe298909722aef0b95645b9234e8e9b31305/research/task0032-ports/joint/wait_renew.md)
bindet 17 Berichte und den vorherigen Abschluss. Die fünf Raster
umfassen zusammen 18.965 teilweise überlappende Ausführungen
je X44-Programm. Die gemeinsame JSON-Zeile hat SHA-256
`6cf71670080f610541a2844c37d5ec2a6a294ef278e67a1c016eea68a6a2b46b`.
Die vorherige Prüfung der 16 Berichte ohne Bett-Gegenprobe ergab
auch bei gezielter Wiederholung von vier Einzelprüfungen dieselbe
[damalige Abschlusszeile](https://github.com/Nibbels/Repetier-Firmware/blob/b17fa593287b1ae091eb60883b0a2da41dae9563/research/task0032-ports/joint/wait_renew.md).
Die erweiterte lokale Suite besteht alle 440 Tests.

**Offen.** Für eine vollständige Druckfahrt müssen insbesondere
die Dienstgrenzen mit den tatsächlich veröffentlichten Z-Zielen,
der E-Phase und der Ausgabehistorie zusammenpassen. Andere
produktive Bewegungen, weitere Heiz- und PWM-Phasen, zusätzliche
Ausgaben und Sonderaufträge bleiben zu prüfen. Die allgemeinen
273 bzw. 214 Paare bleiben bestehen. Der Druckertest bleibt
zurückgestellt.

### Sendering bei zwei aktiven Heizungen

**Auch bei leerer Queue kann der vorbereitete USART das dritte Byte
verlieren.** Der [neue Versuch](https://github.com/Nibbels/Repetier-Firmware/blob/6a7817aee06eaba61af37de75f8a09f8e8b2f05b/research/task0032-ports/joint/wait_powered.md) startet mit zwei
aktiven Heizanforderungen, noch 15 Schritten nach unten nach dem
Z-Puls, Entspannungszähler null und einem E-Puls vor der ersten Lesung.
Ab der zweiten TX-Auswahl mit 74 Takten liest das Hotend bei 1.314,
das Bett bei 1.325. Am Hotend geht Byte drei bei x = 1 verloren, am
Bett bei x = 1 bis 12. Jeweils die folgende Lage hängt von der
Ereignisreihenfolge ab. Die [frühere Grenze](https://github.com/Nibbels/Repetier-Firmware/blob/6a7817aee06eaba61af37de75f8a09f8e8b2f05b/research/task0032-ports/joint/wait_hotonly.md)
von 1.311 setzt Kanal null und ausgeschaltete Bettanforderung voraus.
In 296 Gegenproben mit späterem E und 2.560 Kontrollen mit vorigem
Timer1 blieben die Bytes erhalten. Alle vier X44-Bilder stimmen
bei je 9.456 Ausführungen überein. Das sind vorbereitete Ausschnitte.

**Wann der Sender bereits leer ist.** Der [Parser](https://github.com/Nibbels/Repetier-Firmware/blob/6a7817aee06eaba61af37de75f8a09f8e8b2f05b/research/task0032-ports/joint/wait_ackgap.md)
braucht für die regulären binären G1 von N16 bis N21 genügend Zeit,
um jeweils bis zu sieben alte Softwarebytes vor Veröffentlichung
der nächsten Antwort abzubauen. Bei höchstens sieben vor N16
bleibt der Bestand damit unter den geprüften Bedingungen bei höchstens
sieben. Die Rechnung umfasst je Paket alle 2.097.152 Aufteilungen
der 22 Bytes. Sie verlangt die geprüften Aufrufwege, freien
Befehlsplatz und reguläre Ausgabe ohne Nachfüllung. Im weiteren
Dienstbudget brauchte die erste Rechnung für N20 und N21 die
engere Schieberegel mit 566 statt 608 eigenen Takten. Die
[direkte Zählung](#erste-aktivierung-von-n17-mit-statusmeldung)
kommt bei regulären Timer1-Eintritten auch mit 608 aus.

Bei höchstens sieben Softwarebytes am Reglereintritt ist nach der
[Auswahlrechnung](https://github.com/Nibbels/Repetier-Firmware/blob/6a7817aee06eaba61af37de75f8a09f8e8b2f05b/research/task0032-ports/joint/wait_column.md) unter beiden Dienstbudgets
UDRIE0 schon vor allen neun untersuchten regulären Heizfreigaben
aus. Mit 14 Bytes gilt das für die drei Bettfreigaben und der
spezielle vorbereitete Hotendeintritt mit acht Restbytes bei
`0x3ba38` entfällt ebenfalls. Kein Nachfüllen bis zur betrachteten
Stelle. Eine zusätzliche Statuszeile, erneute Veröffentlichung nach
Platzmangel und andere Reglerpfade brauchen eigene Prüfungen.

**E-Schritt und Z-Ziel.** Der [Mesh- und SenseOffset-Abgleich](https://github.com/Nibbels/Repetier-Firmware/blob/6a7817aee06eaba61af37de75f8a09f8e8b2f05b/research/task0032-ports/joint/wait_targetflow.md)
erzeugt die drei verspäteten Zielwechsel durch reguläre Berechnung
mit vorgegebenem Aufrufzeitpunkt. Zwei rechtzeitige Berechnungen
mit Sense-Dienst dazwischen schließen sie aus. Bei gemeinsam
veröffentlichtem Ziel und ECMP 419.430 auf Z = 1.000 und tatsächlichem
Altwert bis 180 µm genügen bereits maximal 281 Schritte Zielabfall.
Unabhängig davon erzwingt [lückenloser Empfang](https://github.com/Nibbels/Repetier-Firmware/blob/6a7817aee06eaba61af37de75f8a09f8e8b2f05b/research/task0032-ports/joint/wait_overlap_rx.md)
in den 16 produktiven Ausgängen mit festen Z-Stempeln mindestens
164 weitere Takte vor der Timerprobe. Dazu fehlen mindestens 48.
Andere Stempel oder Paketpausen ändern die Voraussetzungen.

**Frühere Dienste.** Die [gemeinsame Zählung](https://github.com/Nibbels/Repetier-Firmware/blob/6a7817aee06eaba61af37de75f8a09f8e8b2f05b/research/task0032-ports/joint/wait_stall.md)
schließt den um 31 Takte verfehlten Grenzfall mit drei E-Diensten
und vollständig berechneten Timer1 jetzt mit 190 Takten Abstand aus.
Im Bettweg endet der [ältere COMPB](https://github.com/Nibbels/Repetier-Firmware/blob/6a7817aee06eaba61af37de75f8a09f8e8b2f05b/research/task0032-ports/joint/wait_oldpwm.md) unter seinen
Bedingungen spätestens 132 Takte vor dem Schnitt bei −15.174.
Ohne diesen Überhang reicht die Sendezeit auch bei fünf E-Diensten
und den drei betrachteten Timer1. Bis zum nötigen Beginn von LF16
bleiben separat 132 Takte. Für das warme Timer0-Raster gelten die
Voraussetzungen aus #2995. Keine allgemeine Garantie für alle Dienste.

Die vollständige Neuberechnung der Ausgangstabelle bestätigt
214 Paare bei fortgesetzter Fahrt und 273 im breiten Modell.
Die 741 lokalen Tests im Verzeichnis `joint` bestanden. Reine
Prüfprogramme auf dem Forschungszweig, unveränderte Firmware und
CI-Eingaben. Keine Gerätefreigabe.

### Erste Aktivierung von N17 mit Statusmeldung

**Bei der direkten Übernahme des neu eingereihten N17 sind unter den
geprüften Bedingungen alle 46 Adresspaare dieses Ausschnitts bis zur
ersten RX-Lücke abgedeckt.** Das gilt auch bei der längeren
Timer3-Synchronisierung und einem frühen E-Dienst bis 231 Takte.
Die [gemeinsame Nachprüfung](https://github.com/Nibbels/Repetier-Firmware/blob/3407b720161dbabe71840897e824eff445b1d403/research/task0032-ports/joint/wait_readyline.md)
bindet die [16 vorangehenden Berichte](https://github.com/Nibbels/Repetier-Firmware/blob/3407b720161dbabe71840897e824eff445b1d403/research/task0032-ports/joint/wait_bundle.md).
Sie ändert keine Firmware und keine CI-Eingabe.

**Vom Vorlauf zum Sender.** Der [Übergang von M114 über M110 zu N15](https://github.com/Nibbels/Repetier-Firmware/blob/3407b720161dbabe71840897e824eff445b1d403/research/task0032-ports/joint/wait_firstpump.md)
lässt bei ruhender Bewegung und den angegebenen Auswahlabständen
8.545 Takte Reserve für die alte Ausgabe. Nach ACK15 stehen dann
höchstens sieben Softwarebytes an. Für N16 bis N21 genügt bei
[regulären Timer1-Eintritten](https://github.com/Nibbels/Repetier-Firmware/blob/3407b720161dbabe71840897e824eff445b1d403/research/task0032-ports/joint/wait_directrx.md)
auch im größeren Zeitbudget die lockerere Grenze von 608 eigenen
Takten für alle 2.097.152 Aufteilungen je Paket.

Der [Planer](https://github.com/Nibbels/Repetier-Firmware/blob/3407b720161dbabe71840897e824eff445b1d403/research/task0032-ports/joint/wait_preheat.md)
gibt dem Sender im direkten N17 genügend Zeit, die beiden Antworten
abzuarbeiten. Bei 2.000 ms seit der letzten Statusmeldung kann der
Vordergrund danach 18 Bytes für `busy: processing` veröffentlichen.
Bei 1.999 ms bleibt der Sender in den vorbereiteten Läufen aus.
Die vorherige Bestätigung allein setzt diese Statuszeit nicht zurück.
Die volle Bewegungsqueue und eine wegen Platzmangels zurückgestellte
Bestätigung haben eigene kurze Wege.

**Vom Einreihen zur Aktivierung.** Der [Vergleich mit der vollständigen Tabelle](https://github.com/Nibbels/Repetier-Firmware/blob/3407b720161dbabe71840897e824eff445b1d403/research/task0032-ports/joint/wait_dispatch.md)
findet 41 Paare an fünf Stellen mit eingeschaltetem Sender im Versuch
ohne Timer1. Die sechste Stelle vor der Bettfreigabe bringt bei
vorsorglich zugelassenem TX fünf weitere. Die [gemeinsame CPU-Ausführung](https://github.com/Nibbels/Repetier-Firmware/blob/3407b720161dbabe71840897e824eff445b1d403/research/task0032-ports/joint/wait_joined.md)
bestätigt in 72 Varianten je Bild den unveränderten Vordergrund.
Die 135 verschachtelten Sendedienste treffen 56 verschiedene Stellen,
keine der 14 offenen Timer1-Adressen. Die Zeitrechnung verbindet
die getrennt erfassten Vordergrund- und Timer1-Wege. Der gemeinsame
Lauf dient als Gegenprobe. Die erste Modellschicht kostet
bei der Aktivierung 117 Takte mehr als eine isolierte Übernahme allein
des Bewegungsplatzes. Die [Rechnung mit dem zugehörigen Minimum](https://github.com/Nibbels/Repetier-Firmware/blob/3407b720161dbabe71840897e824eff445b1d403/research/task0032-ports/joint/wait_fresh.md)
verwendet 3.400 für höchstens 3.307 beobachtete eigene Takte.

| Bei TX bis 84 und beiden Heizstellen | Paare |
|---|---:|
| Kombination im Aktivierungsweg nicht erreicht | 23 |
| Erste Empfangslücke noch im laufenden Timer1 | 14 |
| Rückkehr in den Vordergrund genügt auch bei langer Synchronisierung | 5 |
| Sender schon vor den beiden späten Timer1-Stellen aus | 4 |

In der letzten Zeile kreuzen sich `0xe8f6` und `0xe802` mit
`0xe436` und `0xe438`. Die [Zeitrechnung für die längere Sperre](https://github.com/Nibbels/Repetier-Firmware/blob/3407b720161dbabe71840897e824eff445b1d403/research/task0032-ports/joint/wait_slowgrant.md)
allein reicht dort bei COMPA bis 231 Takten nicht aus. Die Rechnung
über alle 18 einzelnen Veröffentlichungen und den Leer-TX lässt bei
105 konkurrierenden Diensten im engsten Fall noch 63 eigene Takte
bis zur letzten verwendeten Öffnung. Dafür ist die fortlaufende
Schieberegel mit 566 nötig. Die 608er-Rechnung genügt hier nur vor
der Bettfreigabe.

**Wann eine leere Queue ausscheidet.** Bei höchstens 18 Bytes im Ring
und ohne spätere Ausgabe genügen ab dem letzten einzelnen Statusbyte
[20 vollständige X-Schritte](https://github.com/Nibbels/Repetier-Firmware/blob/3407b720161dbabe71840897e824eff445b1d403/research/task0032-ports/joint/wait_xdrain.md)
zum Abschalten des Senders. Unabhängig davon endet im
[Fünf-Paket-Host](https://github.com/Nibbels/Repetier-Firmware/blob/3407b720161dbabe71840897e824eff445b1d403/research/task0032-ports/joint/wait_creditflow.md)
bei stehendem Ende von N17 und höchstens 28 Softwarebytes durch LF17
schon N22 mindestens 20.898 Takte vor der letzten X-Flanke von N17.
Eine erst nach vollständigem N17 geleerte Queue kann in dieser
Variante nicht mit den letzten Bytes von N20 oder N21 zusammenfallen.

**Reichweite.** Für die erste Aktivierung gelten der einzelne neue
X30-Platz, die Z-Differenz bis 320 bei der geprüften Z-Uhr, keine
alte Restzeit oder Aufwärmplätze, der anfangs leere Sender mit nur
der einen Statuszeile, die Öffnungen und Dienstbudgets sowie die
10.196 gemeinsamen Phasen. Der vollständige Druckablauf ab Start
ist damit nicht bewiesen. Die allgemeine Rechnung bleibt bei
214 Paaren in fortgesetzter Fahrt und 273 im breiten Modell. Die
[Prüfung der Belegung](#bewegungsqueue-beim-empfang-von-n21)
trennt die volle Queue und die verspätete ACK-Veröffentlichung
für die frühen Antwortfenster. H1 bis H4 und der Druckertest bleiben offen.

### Welche V2-Vorgeschichte ausscheidet

**Der Verlust im Modell lässt sich jetzt über zwei Z-Aufrufe
verfolgen. Der dafür vorbereitete Senderzustand scheidet unter
den unten angegebenen Bedingungen aus.** Der [gemeinsame Prüfer](https://github.com/Nibbels/Repetier-Firmware/blob/298e59eb02f9ed7a262e24294aff09965309a051/research/task0032-ports/joint/wait_history.md)
vergleicht neun Berichte und im gemeinsam geladenen Teil
4.388 Befehlsadressen je X44-Programm. Die lokale Nachprüfung
umfasst 194 Tests. Die Firmware und die bisherigen CI-Eingaben
sind unverändert.

* Ein [E-Rückschritt](https://github.com/Nibbels/Repetier-Firmware/blob/298e59eb02f9ed7a262e24294aff09965309a051/research/task0032-ports/joint/wait_reverse.md) kostet dieselben
  231 Takte wie der Vorwärtsschritt. Nach einem [stehenden X-Ende](https://github.com/Nibbels/Repetier-Firmware/blob/298e59eb02f9ed7a262e24294aff09965309a051/research/task0032-ports/joint/wait_forward.md)
  ist der Vorwärtspuls unter den geprüften Bedingungen ausgeschlossen.
  Der Rückpuls bleibt möglich.
* Mit N18 bis N20 im RX-Ring und dem Anfang von N21 zeigt der
  [vorbereitete Empfang](https://github.com/Nibbels/Repetier-Firmware/blob/298e59eb02f9ed7a262e24294aff09965309a051/research/task0032-ports/joint/wait_packet.md) auch bei
  ausgeschaltetem Bett sechs eindeutige Verluste in 74 Lagen.
  Die siebte hängt vom Gleichstand ab. Bei zwei aktiven Heizungen
  sind es 19 für das Hotend und 30 für das Bett. Das zusätzliche
  vorherige Byte verschiebt den Verlust auf das vierte Byte von N21.
* Zwischen zwei positiven Reglerfreigaben desselben Durchlaufs
  reicht eine einzelne ältere Antwort auf N17 für den vorbereiteten
  Bettfall nicht aus. Bei den [drei Zeitverläufen](https://github.com/Nibbels/Repetier-Firmware/blob/298e59eb02f9ed7a262e24294aff09965309a051/research/task0032-ports/joint/wait_ack.md)
  und der dortigen Timer3-Frist sind bei der Hotend-Erneuerung
  mindestens 14, 15 bzw. 17 Softwarebytes nötig.

Der [Zeitvergleich](https://github.com/Nibbels/Repetier-Firmware/blob/298e59eb02f9ed7a262e24294aff09965309a051/research/task0032-ports/joint/wait_series.md) betrachtet
den negativen Z-Schritt mit vorigem RX, zwei normalen TX, einem
E-Puls als Vorgänger und laufendem PWM-Raster. Ab −2.000 bei
OCR0A = 185 bzw. [−2.100 ohne festen Vergleichswert](https://github.com/Nibbels/Repetier-Firmware/blob/298e59eb02f9ed7a262e24294aff09965309a051/research/task0032-ports/joint/wait_phase.md)
muss der Vordergrund erreichbar sein. Nach höchstens fünf eigenen
Takten ist jeweils die nächste Auswahl möglich. Es gibt keinen
älteren Timer1. COMPB bei OCR0B = 192 braucht ohne Timer3-Synchronisierung
höchstens 651 Takte. Für den Fünf-Paket-Sender mit 640 Takten
Reaktion, bereits veröffentlichter normaler Ausgabe und lückenlosen
Bytes sind die nötigen Zeichenstarts −489 bis −486 ausgeschlossen.
Das schließt die Auswahlzeiten an `0xec24` und `0xec26` ein.
Die [22 Startpositionen](https://github.com/Nibbels/Repetier-Firmware/blob/298e59eb02f9ed7a262e24294aff09965309a051/research/task0032-ports/joint/wait_origin.md) umfassen
x = 1 bis 32 und damit alle Verluste und Gleichstände des geprüften
normalen TX. Bei sechs Vordergrundtakten kann die Rechnung versagen.

**Mit vorigem Timer1.** Im [zusammenhängenden Abschnitt](https://github.com/Nibbels/Repetier-Firmware/blob/298e59eb02f9ed7a262e24294aff09965309a051/research/task0032-ports/joint/wait_prior.md)
von `0x3ba38` im Hotend-Regler bis zur ersten Empfangslücke
belegt der erste Timer1 die beiden früheren Startpunkte. OCR0A
ist anfangs 184. Bei −3.090 beginnt CR der Antwort auf N16,
bei −486 das Leerzeichen von `ok 17`. Die vorangehenden fünf
Bytes von N20, der PWM-Dienst, zwei E-Rückschritte und der
Z-Schritt laufen auf derselben Uhr. Bei bereits negativer
Z-Richtung erreicht TX bei +794 die CLI `0xec26`. Von zehn
frühen Zeitlagen verlieren vier unter allen geprüften Reihenfolgen
das vierte N21-Byte. Bei späterer Auswahl nach Wiederherstellung
von SREG sind es sechs. Der jeweils nächste Fall hängt vom
Gleichstand ab. Ein Z-Richtungswechsel kostet zwölf weitere Takte
und lässt in allen zehn Lagen einen frühen RX zu. Die 80 Fälle
je Programm sind gezielte Versuche.

**Wie alt kann die Antwort sein?** Die [Vorgeschichte von CR](https://github.com/Nibbels/Repetier-Firmware/blob/298e59eb02f9ed7a262e24294aff09965309a051/research/task0032-ports/joint/wait_chain.md)
braucht bei fünf Plätzen mindestens 12.106 Takte zwischen
der vollständigen Antwort auf N15 und dem vorbereiteten Start.
Beginnt der geprüfte Reglerweg innerhalb dieses letzten Zeitfensters,
lassen die 5.051 eigenen Takte und die freien Sendegelegenheiten
den Rückstau nicht zu. Bei früherem Beginn reichen die
angegebenen Interruptgrenzen für höchstens 11.933 Takte.
Das verlangt unter anderem den untersuchten Z-Warteweg,
die Obergrenzen für sämtliche Dienste samt Überhängen und
höchstens je einen E-, PWM- und Überlaufdienst zwischen erster
und zehnter Öffnung jedes der vier früheren Timer1. Diese
Voraussetzungen sind für einen vollständigen Druck noch offen.

**Weiter prüfen.** Die genannten Grenzen im Vorlauf einer
durchgehenden Bewegung verifizieren. Andere Startzeichen,
zusätzliche Ausgaben, erneute E-Freigaben, geänderte
Hostpausen und der Markertreffer brauchen eigene Nachweise.
Die allgemeinen Paarzahlen und die Sperre des Druckertests bleiben bestehen.

### Zwei zusätzliche Öffnungen im Z-Wartezweig

Im [Vergleich auf vier X44-Abbildern](https://github.com/Nibbels/Repetier-Firmware/blob/3b30909107d7152703aeb890d71847159370ea08/research/task0032-ports/joint/wait_slots.md)
nimmt ein früher E-Schritt eine einzelne zusätzliche Öffnung
vollständig in Anspruch. Das erste Lesen verschlechtert sich um
einen Takt. Bei zwei Auswahlen direkt nach bestätigtem Z-Warten
liegt es bei 478 bzw. 488 Takten. Alle 632 vorbereiteten Fälle je
Bild halten dann die strenge Lesegrenze ein. Beim frühen E-Schritt
endet Timer1 um 317 Takte später. Auch die Probe für die neue
Heizfrist verschiebt sich um einen Timer3-Schritt. Diese Zeitlagen
entstehen durch eingefügte Befehlsfolgen im Interpreter.

Die [Zeitrechnung auf Arduino #2995](https://github.com/Nibbels/Repetier-Firmware/blob/3b30909107d7152703aeb890d71847159370ea08/research/task0032-ports/joint/wait_slot_bound.md)
erlaubt bei zwei festen Öffnungen auch TX an beiden neuen Stellen.
Mit freier Timer3-Probe und den dort genannten Fristen reichen
dann 1.252 Takte bis zum ersten Lesen. Die beiden längeren
Heizwege bleiben offen. **Vor jeder Öffnung getrennt auf RXC0
zu prüfen** würde bei aktivem RX-Interrupt diese neuen TX-Stellen
ausschließen. Unter den angenommenen Abfragekosten und bei
höchstens einem E-Dienst reichen dann 501 Takte bis zum Lesen
und 550 bis zur ersten Empfangslücke auf 14.448 warmen Timer0-Phasen.
Die spätere Heizfreigabe liegt außerhalb dieser ersten Lücke.

Diesen zweiten Ansatz am neu gebauten Programm prüfen, falls der
gemeinsame Eintritt im Druck nicht auszuschließen ist. Dabei
die Interruptstellen, die Bewegung, die Heizfristen und die
strengen P0-Prüfungen neu bewerten. Die Ergebnisse sind kein
Nachweis für geänderte Firmware. Die offenen Paarzahlen des
unveränderten Programms bleiben bestehen.

### Welche Zeitgrenzen weiter gelten

Bei [freier Timer3-Probe und belegter Z-Frist](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/wait_window.md)
sowie erster COMPA- und nächster Timer1-Auswahl ab 1.179 ist
das Heizpaar auf den 10.196 gemeinsamen Phasen bis zur ersten
Empfangslücke abgedeckt. Der zweite RX endet spätestens bei 1.260.
Die [Einzelrechnung](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/wait_early.md) lässt für
dieses Paar auch COMPB und Überlauf bereits ab 1.179 zu und umfasst
dann 11.608 von 16.384 Phasen. Der reproduzierte frühe E-Schritt
liegt außerhalb dieser Bedingungen.

| Offene Adresspaare bei TX bis 84 und 10.196 gemeinsamen Phasen | Fahrt | Breit |
|---|---:|---:|
| Ohne zusätzliche Bedingungen zur Vorgeschichte | 214 | 273 |
| Kurze Rückwege, E-Fristen, Z-Warten und sieben gesonderte Fehlerbedingungen | 0 | 5 |
| Zusätzlich jeweils passende Abschaltfristen und Byteabstände | 0 | 0 |

Die [gemeinsamen Bedingungen](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/wait_scope.md) umfassen
unter anderem bis zu 21 Timer0-Schritte zum E-Vergleich, die
[Z-Frist](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/wait_deadline.md) und die
[sieben geprüften Fehlerausgänge](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/wait_fault.md).
Für die [fünf weiteren Abschaltungen](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/wait_finish.md)
reichen bei voller Dauer Timer1 ab 1.499 und Byte drei ab 1.870.
Die Alternative mit Timer1 ab 1.403 und Byte drei ab 1.353 verlangt
den Abbau des Ausgleichs und eingeschränkte Abschaltgründe.
Die Bedingungen sind je Zustand nachzuweisen. Die unbedingten
Ausgangszahlen bleiben bestehen.

### Wiederholung und Abgrenzung

Der [automatische Lauf](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/wait_replay.md#wiederholen)
prüft die vier Programme parallel und vergleicht die Berichte mit
den Einzelläufen. Eine erfolgreiche Wiederholung erfordert die
Reproduktion des Verlustfalls. Die [getrennte statische Rechnung](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/wait_finish.md#wiederholen)
bindet die fünf Abschaltungen an Arduino #2995 und den geprüften
Datumswechsel von Arduino #3000. Sie enthält keine Übertragung auf
einen weiteren Build. Die lokalen Tests liefen auf den archivierten
Programmen. Es gab keinen neuen Firmwarebau.

| Bericht | SHA-256 |
|---|---|
| Vier Bilder, ein und vier Prozesse | `9bd3816e69afaf88a825225d9a8ebad4733ad2ebd7512f54f51ddc8e7c505600` |
| Fünf Abschaltungen, Arduino #2995 | `d5608c7ef5388481183e9c4e5abedfe702c38316fc8796f8007b351107bb77f7` |
| Statisch mit Arduino #3000 | `350485a54d6cea4cf967836de46a487444829d18bebed126ec680b5a753c449f` |

## Heizfreigabe am Z-Test

**Bei direkter Übernahme des Queue-Eintrags sind beide Z-Stellen vor
der Heizfreigabe abgedeckt.** Das betrifft `0xec26 × 0xe438` und auch
alle übrigen Vordergrundadressen an `0xec24` und `0xec26`. Der
[gemeinsame Prüflauf](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/zqueue_run.md#wiederholen)
prüft Arduino #2995 und die statische Übertragung auf Arduino #3000.
Die Tabelle gilt bis zur ersten Empfangslücke bei TX bis 84 Takten
und 10.196 gemeinsamen Phasen. Jede Zeile ergänzt die vorige. Die
Zellen zeigen offene Adresspaare und die Summe ihrer offenen Phasen.

| Voraussetzungen für beliebigen TX | Fortgesetzte Fahrt | Breites Modell |
|---|---:|---:|
| Gemeinsame Rechnung | 214 · 1.800.849 | 273 · 2.213.699 |
| Direkte Übernahme an beiden Z-Stellen | 142 · 1.142.755 | 189 · 1.466.745 |
| Dazu warmer Vorlauf am Schritt und am dritten NOP | 128 · 1.039.268 | 177 · 1.363.160 |
| Dazu E-Aufnahme und gespeichertes Z-Alter ab 114 | 124 · 1.008.351 | 169 · 1.329.919 |
| Dazu freies Flag bei den drei geprüften Kombinationen | 121 · 977.763 | 166 · 1.299.331 |

Am [Z-Test](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/zqueue_entry.md)
genügen eine belegte Queue, ein normaler Eintrag mit QueueTaskId null
und freiem Sperrbit 7 sowie eine ausgeglichene Z-Korrektur. Bei aktivem
Ausgleich genügt auch Ziel null oder ein Restbetrag bis einschließlich
der eingestellten Warteschwelle. Das Aufwärmbit ist beliebig.
Es bleiben sieben Interruptöffnungen im alten Timer1. Für die
[erste RX-Rückkehr](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/zqueue_rx.md)
reichen daher `84 + 171 + 231 + 82 = 568` Takte. Das lässt 72 Takte
vor dem frühesten zweiten Byte. Über alle 16.384 Timerphasen genügen
für diese beiden Stellen zusätzlich ein freies TOV3 und TCNT3 bis
65.529 bei TX-Auswahl unter den geprüften Timer3-Bedingungen.

Ein [konkreter Fall mit SenseOffset](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/zqueue_sense.md)
ist ein gültiger, aktiver Slot 0 ohne Z-Form bei 1.280 Schritten/mm,
Referenz und manuellem Offset null und passenden Anfangswerten.
Bei bis zu 180 µm bleiben Ziel und Stand in 0 bis 230 Schritten.
Damit bleiben mindestens 90 Schritte bis zur Warteschwelle 320.
Bei 250 µm ist die Grenze erreicht. Diese Rechnung setzt eine
unveränderte Konfiguration und eingeschalteten Ausgleich voraus.
Bei tatsächlichem Warten über `0xecda` sowie bei Sonderaufträgen
bleiben die bisherigen Grenzen maßgeblich.

## Heizfreigabe und laufender Schritt

**Das Paar `0x2d216 × 0xe438` ist unter den folgenden Bedingungen
bis zur ersten RX-Lücke abgedeckt.** Timer1 kehrt zum Schritt zurück,
der Vordergrund zur Interruptsperre der Heizfreigabe. Die
[neue Rechnung](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/step_motion.md)
erlaubt auch spätere TX im selben Timer1. Die E-Aufnahme muss eine
angeforderte Buchung zulassen. Das fortgeschriebene Alter der letzten
Z-Flanke muss am Test mindestens 114 Takte betragen. Mit dem frühesten
Zählerstand von 398 ergibt das die erforderlichen 512 Takte. Für ein
gesetztes Vergleichsflag ist der markierte Rückweg separat geprüft.
Eine zusätzliche Wartezeit am Sender ist für dieses Paar dann entbehrlich.

Der [warme Vorlauf](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/step_any.md)
verlangt die bisherigen Timer0- und Timer3-Bedingungen sowie die
autonome E-Uhr mit I = 36 auch für die betrachteten Dienste vor TX.
Es gelten die 10.196 gemeinsamen Phasen, ein leerer Empfänger bei
TX-Auswahl, das erste Byteende während TX und Byteabstände ab 640 Takten.
Die folgende Vergleichstabelle lässt die direkte Queue-Übernahme
offen und isoliert den Beitrag der beiden Schrittstellen.

| Voraussetzungen für beliebigen TX | Fortgesetzte Fahrt | Breites Modell |
|---|---:|---:|
| Gemeinsame Rechnung ohne zusätzlichen Vorlauf | 214 · 1.800.849 | 273 · 2.213.699 |
| Mit warmem Vorlauf | 200 · 1.697.362 | 261 · 2.110.114 |
| Dazu E-Aufnahme und Z-Alter ab 114 | 196 · 1.666.445 | 253 · 2.076.873 |
| Dazu freies Vergleichsflag an drei Stellen | 193 · 1.635.857 | 250 · 2.046.285 |

Die letzte Zeile verlangt das freie Flag bei `0xe796` nur für
`0xe7a8` mit `0xe438`, `0xf08c` und `0x2b4f8`. Dafür reicht unter den
[geprüften Zeitbedingungen](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/step_third_clock.md)
ein vorheriger TOP ab 1.039. So sind bei fortgesetzter Fahrt alle
Paare am dritten NOP und am Schritt abgedeckt. Der [Z-Test](#heizfreigabe-am-z-test)
bleibt in dieser Vergleichstabelle enthalten.

Für die E-Aufnahme [mit Advance](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/step_capacity_clip.md)
reichen bei I = 36 und höchstens 419.431 ECMP-Einheiten von 2²³
drei Primärschritte je E-Grundbuchung, wenn jeder produktive Slot
eine geprüfte Achsenstelle erreicht. Sonst reichen vier. Die
[Rechnung ohne Advance](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/step_capacity_plain.md)
ergibt bei passender Richtung, Rest null und erreichter Achsenstelle
sieben, auch mit ECMP-Doppelschritt. Die jeweiligen Betriebsbedingungen
und die [Prüfung der beiden 256-G1-Muster](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/step_capacity_flow.md)
belegen keine konkrete Ankunftsfolge.

## Gemeinsame Zeitgrenzen

Der [gemeinsame Prüflauf](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/progress.md) schließt bei TX bis 84 Takten
sieben weitere Paare im breiten Modell und fünf bei fortgesetzter Fahrt.
Ein Paar ist die Rückkehrstelle im alten Timer1 zusammen mit der Stelle
des unterbrochenen Vordergrunds. Es bleibt offen, wenn für mindestens
eine der 10.196 gemeinsamen Timerphasen der Zeitnachweis bis zur ersten
Empfangslücke fehlt. Diese Zahlen sind keine gemessenen Byteverluste.

| Bei TX bis 84 Takte | Vorher | Gemeinsamer Lauf | Offene Kombinationen aus Paar und Phase |
|---|---:|---:|---:|
| Breites Modell | 280 | 273 | 2.213.699 |
| Fortgesetzte Fahrt | 219 | 214 | 1.800.849 |

Gegenüber der [vorigen Fortsetzung](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/continuation.md) entfallen
zwei Paare bei der [Übernahme der Einstellungen](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/zmove.md) und
drei beim [Beginn der Sensorauswahl](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/zmove_select.md).
Zwei [Parkfälle](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/zmove_park.md) waren bei fortgesetzter Fahrt
bereits abgedeckt. Die [PWM-Prüfung](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/pwmprice.md) grenzt die
gleichzeitig möglichen Zweige ein. Die [Heizfreigabe](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/grant_clock.md)
bei fortgesetzter Fahrt braucht höchstens 516 statt 520 Takte.
Zusammen entfallen 71.455 bzw. 51.408 Paar-Phasen.

Löscht der einzelne TX den Resend-Marker nicht, genügen
[78 Takte](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/zmove_wait.md). Damit bleiben 268 bzw. 210 Paare.
Das [gemeinsame Taktraster](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/grant_sensor.md) von Timer0 und
Timer3 klärt unter den Modellbedingungen die 20 Restphasen bei
`0xec24 × 0x1f412` auch mit 84 Takten. Dieses Paar ist im
78er-Ergebnis schon enthalten. Der allgemeine Nachweis führt
beide Zusatzbedingungen getrennt. Für den verlängerten Nachweis
gelten die Betriebsbedingungen bis zur ersten Empfangslücke,
längstens bis unmittelbar vor Takt 3.840.

Die Klassen überschneiden sich. Die [Aufschlüsselung des Nachlaufs](#nachlauf-für-die-erste-empfangsfolge) zeigt die zusätzlichen Betriebsbedingungen. Die fortgesetzte Fahrt verlangt unter
anderem regulären ADC-Vorlauf und den zweiten Widerruf.
[Die Kurvenprüfung](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/solo_auto.md#wie-viele-zeitkurven-müssen-wir-wirklich-prüfen)
fasst die hinreichenden Zeitgrenzen für COMPA und den nächsten Timer1
zusammen. Bei gleichen Mindestabständen bestimmt in der fortgesetzten
Fahrt die Kombination aus Z-Warten und Heizprobe die Grenze aller 214
Paare. Werden die Abstände je Timer1-Stelle getrennt nachgewiesen,
sind 13 Zeitkurven maßgebend. Die vollständige Liste pro Paar bleibt erhalten.

Die [Heizprobe](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/solo_auto_ticket.md) nach Z-Warten
braucht auf dem direkten Weg zur ersten Lesung höchstens
84 + 625 + 537 + 33 = 1.279 Takte. Das ist ein Takt unter der
strikten Grenze. Eingeschobene Dienste zählen zusätzlich. Die
[Abschaltung des E-Vergleichs](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/solo_auto_slots.md)
begrenzt die möglichen Stellen für einen solchen Dienst.

Im bisherigen Grundlauf schlossen die
[Zustände beim Scanstart](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/solo_auto_scanentry.md) und
[der gemeinsame Widerruf](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/solo_auto_revoke.md)
jeweils drei weitere Paare im breiten Modell. Bei freiem TX-Marker
entfallen durch die [Fehlerpfade](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/solo_auto_fault.md)
zwei zusätzliche Paare. Die [Analyse des Bewegungsfehlers](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/solo_auto_faultclock.md)
trennt zwei Aufrufe während der Pause von dem Aufruf nach dem
Abschalten der E-Uhr. Das schließt 13 weitere Paare im breiten
Modell bei beiden TX-Grenzen, davon 83.228 Kombinationen aus
Paar und Timerphase bei TX bis 84.

Bei TX bis 84 bestimmt jetzt `0xec26 × 0xe438` auch im breiten Modell
die gemeinsamen Fristen für 261 der 273 Paare. Ein Beispiel sind beide
Dienste frühestens 1.408 Takte nach TX-Auswahl. Bei fortgesetzter
Fahrt genügen für alle 214 jeweils 1.387 Takte. Die tatsächlichen
Auswahlzeiten sind noch zu belegen. Für zwölf Fehlerübergänge
reichen die beiden Fristen im breiten Modell allein nicht aus.
Die [Z-Kalibrierung](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/solo_auto_zlimit.md) bleibt
eine gesonderte Bedingung.

Die [E-Uhr](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/solo_auto_cooldown.md) hinterlässt nach vollständigem
Zurücksetzen bei festem Intervall 36 nur die Wartewerte 0, 36 oder 40.
Der autonome Folgeabstand beträgt unter den bisherigen Timer- und
Besitzbedingungen mindestens 2.470 Takte. Für die reguläre fortgesetzte
Fahrt reicht deshalb beispielsweise eine letzte autonome COMPA-Auswahl
höchstens 1.083 Takte vor TX bei unveränderter Kette, zusammen mit
dem nächsten Timer1 frühestens 1.387 Takte nach TX.

[Die getrennte Rechnung für Warten, Schritt und Richtungswechsel](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/advance/spacing.md)
ermöglicht zwei Zeitstempel. Unter denselben Bedingungen bei Intervall
36 gelten für die COMPA-Grenze von 1.387 Takten folgende Höchstwerte
für die bereits vergangene Zeit bei TX. Es genügt eine der beiden
Zeitangaben. Die Timer1-Bedingung bleibt bestehen.

| Voriger E-Dienst | Ab seiner Auswahl | Ab Ende seines RETI |
|---|---:|---:|
| Warten | 1.083 | 935 |
| Schritt | 1.157 | 934 |
| Richtungswechsel | 1.357 | 1.190 |

Beide Programme der Referenz bestehen je 84 Ausführungen und
zehn Gegenproben. Die [neue Gegenrechnung](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/clock_limits.py) prüft
2.376 Altersgrenzen an 396 Eckpunkten in 188 Gruppen. Vier weitere
Gruppen mit ausschließlich ungeklärten Fehlerübergängen erhalten
keine Grenze. Im Grundlauf stimmen die 930 Vergleiche der Altersgrenzen mit den
einzelnen Zeitkurven für den seriellen RX-Bericht und
beide kombinierten Berichte überein. Die Umrechnung nach RETI
setzt den ungestörten Weg ab der Zählerprobe voraus. Sie
verändert die Zahl der noch offenen Paare nicht.

## Nachlauf für die erste Empfangsfolge

[Prüfbefehl und Eingaben](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/verification.md) ·
[Timer1-Vorgänger](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/timer_phase.md) ·
[Z-Korrektur](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/timer_warm.md) ·
[Queue-Rückgabe](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/timer_retire.md)

Die gemeinsame Prüfung rechnet zwölf Modelle jeweils mit und ohne
zusätzliche Z-Bedingung. Sie vergleicht die Zustandsrechnung mit allen
210 Reihenfolgen. Der Nachlauf prüft nur die betroffenen Paare und
gleicht ihre ursprünglichen Phasen und Zeitgrenzen mit dem Hauptlauf
ab. Die folgende Tabelle hält die frühere, separat geprüfte
Rechnung zur ebenen Fahrt vor der Fortsetzung fest.

| Betrieb bei TX bis 84 | Breit offen | Fortgesetzte Fahrt offen |
|---|---:|---:|
| Ausgang des früheren Nachlaufs | 315 | 251 |
| Ebene Fahrt | 50 | 22 |
| Zusätzlich E-Reserve | 26 | 9 |
| Zusätzlich beide Timer3-Proben frei | 17 | 0 |

**Die letzte Zeile ist eine bedingte Vollabdeckung der ersten
Empfangsfolge bei fortgesetzter Fahrt.** Sie gilt auch für einen
späteren TX desselben Timer1. Die [Bedingungen für ebene Fahrt](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/plane.md)
umfassen unter anderem normale Queue-Einträge nach dem Aufwärmen,
keine nominelle Z-Bewegung und ausgeglichene Z-Korrektur an den erreichten
Tests. Die [Prüfung der 40 Sperrbits](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/faultflags.md) gilt unter
den genannten Besitz- und Speicherbedingungen. Mit aktivem Advance
reichen die [E-Reserven](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/solo_e_reserve.md) der beiden endlichen
Druckfolgen für den Kapazitätstest. Bis zur letzten erforderlichen
Timer3-Probe vergehen höchstens 782 Takte. Bei freiem TOV3 und TCNT3
höchstens 65.531 zur TX-Auswahl kommt der nächste Überlauf frühestens
nach 1.025 Takten. Die Prüfung umfasst alle 256 Teilerphasen.

Alternativ reicht eine passende [Vorgeschichte von COMPA](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/ages.md).
Bei ebener Fahrt im breiten Fall genügen sogar ohne Kenntnis der
Dienstart 1.161 Takte oder weniger seit dem Ende des vorherigen
E-Dienstes bei ungestörter autonomer Kette. Dafür braucht es weder
die zusätzliche E-Reserve noch eine freie Timer3-Probe. Beide
Programme der Referenz bestehen je 84 Proben und zehn Gegenproben
sowie den Abgleich von 204 Altersgrenzen.

Für den [ersten wartenden TX](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/booking.md) mit den dortigen
Flag- und E-Bedingungen ist die fortgesetzte Fahrt abgedeckt.
Bei zunächst belegtem Senderegister klärt die [640-Takte-Grenze](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/late_clock.md)
ab der vorigen Übergabe an UDR drei Stellen. Die
[Heizprüfung](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/heatwait_duty.md) trennt einen Verlust von
M116-Teilnehmern von M109 und M190. Bei TX bis 74 bleiben breit
nach der neuen Prüfung 266 Paare und bei fortgesetzter Fahrt 209.
Im breiten Fall des ersten wartenden TX bis 84 bleibt
`0x2d216 × 0x27812`. Bei einem gespeicherten Z-Alter ab −2.487 oder
ohne Teilnehmerverlust entfällt es ebenfalls. Bei regulärem
[Dispatch und exklusivem Zugriff auf den TX-Ring](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/heatwait_marker.md)
kann beim langen M116-Weg kein Resend-Marker anstehen. Damit ist der
erste wartende TX unter den übrigen Eintrittsbedingungen vollständig
abgedeckt. Im breiten Modell für beliebigen TX sinkt die Zahl bei
dieser Zusatzannahme von 273 auf 272. Der frühere Nachweis für dieses
eine Paar gilt für die weiter verkleinerte Menge.

### Erster TX im Timer1

[Bei bereits wartendem TX](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/ready_age.md) sind an der ersten
Öffnung auch wartende RX- und Timer0-Dienste zulässig. Die folgende
[Tabelle für Arduino #2995](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/ready_grid.md) gilt für
fortgesetzte Fahrt bei TX bis 84. Das RX-Alter bezeichnet das älteste
unbediente Byte, das Flagalter gilt für COMPB und den Überlauf.
Die letzten beiden Spalten beziehen sich auf alle 10.196 gemeinsamen
Phasen. Diese Ausgangswerte gelten vor der Prüfung des Vorlaufs.

| RX-Alter bis | Flagalter bis | Paare ohne weitere Frist | Hinreichende COMPA-Frist ab TX |
|---:|---:|---:|---:|
| 691 | 1.523 | 20 | 1.320 |
| 968 | 1.206 | 16 | 1.319 |
| 968 | 1.024 | 16 | 1.185 |

Die COMPA-Frist ist ein Mindestabstand in Takten. Lief COMPA schon
ab der ersten Öffnung bis vor TX, genügt das allein unter den übrigen
Bedingungen dieser Tabelle.

Die [Prüfung der belegten Öffnungen](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/step_coverage.md)
ergibt für die ersten zwei Zeilen folgende Restmengen. Der TX muss
bereits am ersten NOP angeboten sein. Die letzte Spalte verlangt
zusätzlich zur E-Aufnahme ein nichtnegatives Z-Alter und einen
vorherigen TOP ab 930 unter den geprüften Flagbedingungen.

| Rückstand RX / Flag | Mit Vorlauf | Mit E-Aufnahme | Dazu Z-Alter und TOP |
|---|---:|---:|---:|
| 691 / 1.523 | 6 · 26.352 | 3 · 12.957 | 0 · 0 |
| 968 / 1.206 | 6 · 26.262 | 3 · 12.006 | 0 · 0 |

Für alle sechs Paare genügt alternativ eine erste COMPA-Auswahl
ab 1.040 oder das dritte Byteende ab 1.481 Takten nach TX-Auswahl.
Bei gesicherter E-Aufnahme genügen 260 bzw. 1.426 Takte.
Für das [Heizpaar am Schritt](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/step_run.md)
allein reicht es bereits, einen E-Aufschub bei gleichzeitig fälligem
nominalem Z-Schritt auszuschließen. Ohne diesen Ausschluss genügen
hier die erste COMPA-Auswahl ab 1.040 oder das dritte Byteende ab
1.305. Die Fristen beschreiben hinreichende Bedingungen im Modell.

Bei zunächst [vollem UDR0](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/txforward.md)
bleiben unter der 640-Takte-Bedingung 169 Paare. Für alle genügt
dann ein COMPA ab dem ersten NOP vor TX und [Z-Ausgleich](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/any_order.md)
an den erreichten Vergleichen vor und nach TX im alten Timer1.

### Spätere TX im selben Timer1

[Der erneute TX](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/later.md) hat ein fristgerechtes Angebot, wenn
UDRE0 spätestens 640 Takte nach Ende des unmittelbar vorherigen
UDR0-Schreibens wieder sichtbar ist. Die folgenden Obergrenzen gelten
unter den übrigen Bedingungen des Vorlaufs und der ersten RX-Folge.

| Vorlauf bei TX bis 84 | Breit offen | Fortgesetzt offen |
|---|---:|---:|
| Ein beliebiger früherer TX | 273 | 214 |
| COMPA seit dem letzten TX und fristgerechtes Angebot | 138 | 111 |
| Dazu kein COMPB nach dem letzten COMPA | 37 | 23 |
| Außerdem ausgeglichene Z-Korrektur an den erreichten Vergleichen | 3 | 0 |

Die letzte Zeile lässt COMPB vor dem letzten COMPA ausdrücklich zu.
Die [Ankunftsprüfung](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/later_order.md) nutzt dessen Phasenlage.
Bei der Kombination aus Z-Warten und Heizprobe bleiben dann mindestens
1.880 Takte bis COMPB und 1.295 bis COMPA. In den verbleibenden 8.868
gemeinsamen Phasen reichen 1.238 bis COMPA. Ohne COMPB seit dem letzten
TX genügen die [getrennten Timergrenzen](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/later_again.md).
Bei laufender Z-Korrektur ist für diese engere Klasse ein Vorsprung
von bis zu 806 Takten an der letzten Timer1-Probe hinreichend.

Mit [Z-Ausgleich auch vor TX](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/any_order.md) darf COMPB auch
**nach** dem letzten COMPA laufen. Breit bleiben vier Paare offen,
bei fortgesetzter Fahrt keines. Alternativ genügt ein
[früherer COMPA](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/txolder.md) vor der vorigen TX-Auswahl.
Bei fortgesetzter Fahrt und TX bis 84 sind je nach Fall 298, 423
oder 700 Takte ab seiner Auswahl bis zur vorigen TX-Auswahl
zulässig. Auf 2.668 gemeinsamen Phasen folgt die Zusatzbedingung
für COMPB aus dem Raster.

### Wiederholung und Übertragung

Die beiden früheren Berichte sind mit einem und vier Prozessen bytegleich. Die lokalen
Prüfsummen gelten für die verknüpfte Referenz #2995 und #1431.

- Gemeinsamer Bericht mit Zeitkurven `844b38a835c30a03cb4e68774253ad66cf22ea74f9167e363965e25e01f53b50`.
- Nachlauf mit den Änderungen je Modell `754b77caab553ade7935c6fe388dacf0fe178d92cc37b053796f0ad4bd66d8fa`.

Die [serielle und parallele Fortsetzung](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/continuation.md#wiederholen)
prüft alle 24 Varianten. Ein und fünf Prozesse liefern bytegleiche Berichte.
Die Phasenmasken und Zeitreihen sind als
lokaler Zwischenstand mit fester Prüfsumme wiederverwendbar. Bei
#3000 stimmen alle 204 Firmwaredateien überein. Im geladenen X44-Bild
ändert sich nur die M115-Datumsziffer. Die zusätzliche
[Übertragungsprüfung](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/transfer.py)
bindet die statischen RX-Grenzen an diesen konkreten Arduino-Build.

- Fortsetzung `bfbd9ebcccca89ee76fb5a1cd08dc1c51260e627fbbb0143a661d90c3de6bbeb`.
- Übertragung auf Arduino #3000 `aa462c4819fa9501e2ed8a009e9f6cde9dcce0b2a4e147ad016e31615d84342a`.

Der [gemeinsame Prüfbefehl](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/progress.md#wiederholen) rekonstruiert
die offenen Phasen und prüft die Timergrenzen erneut. Ein, vier und
fünf Prozesse liefern denselben Hauptbericht. Die Wiederholung prüft
auch bei vorhandenem Ergebnis die Eingaben und Vorstufen. Der
[Datumsabgleich](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/progress.md#übertragung-auf-arduino-3000)
bestätigt die statische Übertragung auf Arduino #3000. Der gesonderte
Ausgangsbericht zur Phasenrechnung stammt aus #2995.

- Hauptbericht `26e731864c8fda6edc32a1d8c4ba4e7a7744ce6a7ebd1c22116a8a35de167d34`.
- Statische Übertragung `9cabcce6d0ce95eb986ab4dba5188f76257137d4a4433efa20b922d196684df1`.
- Erster wartender TX `a08455ec2f016344ac0aa5542d9e97a63ada9f5ae8cacba39354d5fa25899ea7`.

Die [gemeinsame Wiederholung für die Heizfreigabe](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/step_check.md#wiederholen)
prüft auch den ersten wartenden TX, den warmen Vorlauf und die
Bewegungsbedingungen. Die statischen Ergebnisse gelten nach dem
[Datumsabgleich](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/step_date.md)
ebenfalls auf Arduino #3000. Die seriellen und parallelen Berichte
stimmen byteweise überein. 262 gemeinsame Tests und 54 Einzeltests
bestanden. Ein veränderter Cachebericht und das falsche Vergleichsarchiv
führten jeweils zum Abbruch ohne Ausgabe eines Ergebnisberichts.

- Bewegung auf #2995 `306508646a6aa87415a54cea7652210055522db1efea41c6da712360ee2d05cd`.
- Mit Übertragung auf #3000 `fd488ebaa29f340be982da4740fc802f52af244db36c1610601190888202dbc1`.

Die [Erweiterung für die Queue-Übernahme](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/joint/zqueue_run.md)
überprüft beide Z-Stellen, das SenseOffset-Intervall und den Abzug
der Paare ohne Doppelzählung. Mit vorhandenen Ergebnissen dauerte
die Wiederholung lokal 3,6 Sekunden, mit erneuter Prüfung der
Datumsänderung 17,9 Sekunden.

- Queue-Prüfung auf #2995 `f7d7684f2b1915ea24666e85b99da92ed85cb190dbca2bcfaf98a8cb19536b89`.
- Mit Übertragung auf #3000 `6f9abbcfd9860a0ba262b82739f5bef2ad08a1d4c7f4ed53bf66681a6fb5195c`.

**Offen für H2** bleiben die tatsächlichen gemeinsamen Vorgeschichten
außerhalb dieser Klassen. Dazu gehören die Z-Wartefälle, erneute
E-Freigaben, weitere Fehlerübergänge, andere Phasen und spätere
Empfangsfolgen. Der Nachlauf überträgt keine Laufhistorie oder
Hardwareabnahme auf andere Programme.

## Advance bei festem E-Intervall

Der [neue Vergleich](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/advance/interval.md) prüft
Arduino #2995 und Native #1431 mit festem E-Intervall von 36 bis 40
Timer0-Ticks. Je Bild bestehen 144 Kalibrierungsfälle, 3.276
COMPA-Übergänge, 63.336 Schwellenprüfungen, 224 gehaltene
Einzelschritte mit Entleerung und zehn Buchungsfolgen mit
Rundungsüberträgen. Die folgenden Grenzen gelten bei mindestens
sieben X-Schritten je E-Grundbuchung, ECMP bis 419.431 / 2²³,
fortbestehendem Bedarf und den dort belegten Dienstbedingungen.

| Intervall | Bis auf einen Schritt | Vollständig bei passender Richtung oder mindestens zwei fehlenden Schritten |
|---|---:|---:|
| 36 | 26.251 | 32.917 |
| 37 | 26.315 | 33.045 |
| 38 | 26.379 | 33.173 |
| 39 | 26.443 | 33.301 |
| 40 | 26.507 | 33.429 |

Die Zeiten sind CPU-Takte. Bei Intervall 40 kann bereits die
20. Buchung den zweiten Zusatzschritt auslösen. In der früheren
Rechnung mit mindestens 7.272 Takten zwischen zwei Buchungen
kostet das 272 Takte zusätzlich. Die sieben nachgewiesenen
Rücksprünge aus Timer1 bringen den Mindestabstand auf 7.307
Takte. Damit gelten die Tabellenwerte auch mit der Rundung.
Bei Vorhalt bis 34 bleibt der Betrag des offenen Saldos bei höchstens
39 Schritten. Für Intervall 41 reicht diese Dichtebedingung
nicht mehr. Für einen gehaltenen einzelnen Gegenschritt ohne
Folgebedarf oder Entleerung gilt weiterhin keine allgemeine Frist.
Die tatsächliche Nachlieferung und die Erfüllung aller Voraussetzungen
unter Dauerlast bleiben offen. Die RX-Prüfung behält ihre eigene
Intervallbedingung.

## Indirekte Speicherzugriffe

Die [gemeinsame Inventur](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/solo_auto_inventory.py) zählt jede
Befehlsadresse einmal. Sie bestimmt alle Zielmengen pro Programm neu
und prüft die Übereinstimmung der beiden Bauwege.
Vorher waren 193 von 1.220 Schreibstellen und 1.448 von 2.677 Lesestellen
über X oder Z offen. Im letzten Stand blieben davon 30 Schreibstellen
und 247 Lesestellen. Jetzt sind pro X44-Programm **alle 3.897 Stellen**
zugeordnet. Es gelten weiterhin die Bedingungen an
gültige Zeiger und Indizes, Register, Stack, Puffernutzung und Lebensdauer.

| Zusätzliche Zuordnung je Programm | Schreiben | Lesen |
|---|---:|---:|
| [Aktueller GCode](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/solo_auto_memory.md) | 4 | 473 |
| [Weitere Schreibziele](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/solo_auto_writes.md) | 38 | 0 |
| [Temperaturregelung](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/solo_auto_thermal.md) | 45 | 118 |
| [Bewegung](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/solo_auto_motion.md) | 18 | 258 |
| [Empfang, Ereignisspeicher und Anzeige](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/solo_auto_rest.md) | 25 | 269 |
| [Weitere Objektgrenzen](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/solo_auto_finalxz.md) | 33 | 83 |
| [Scan und Interpolation](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/solo_auto_scanxz.md) | 10 | 37 |
| [EEPROM](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/solo_auto_eepromxz.md) | 9 | 83 |
| [Bewegungsplanung](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/solo_auto_motionxz.md) | 0 | 61 |
| [Profile, TWI und Messdaten](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/solo_auto_profilexz.md) | 3 | 22 |
| [Bibliothek und Motorströme](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/solo_auto_libxz.md) | 4 | 12 |
| [UART und Display](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/solo_auto_outputxz.md) | 0 | 2 |
| [Messkurven und Profilversatz](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/solo_auto_tracexz.md) | 0 | 10 |
| [Ereignisse und Ausgabe](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/solo_auto_logxz.md) | 3 | 7 |
| [Temperaturregler](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/solo_auto_limitsxz.md) | 1 | 13 |
| Insgesamt | 193 | 1.448 |

Je Programm bestehen 334 Gegenproben und weitere elf für die E-Uhr.
Das Feld `pendingXZ` ist leer. Für die letzten 1.641 Zuordnungen
stimmen die Zielmengen pro Befehlsadresse auf #2995, #1431, #3000
und #1436 überein. Das schließt die Gültigkeit des M117-Textes bis zur
Anzeige ein, auch wenn vorher ein älterer Befehl entnommen wird.
Die Kennung der sortierten Ziele ist
`b52beeab9e4cc0e66d4d4679e2f346e68828ebcdd436108692edfc2a13eb77f7`.
Die Zuordnung ersetzt keine allgemeine Prüfung beliebiger Zeiger.
H3 und H4 bleiben für die endgültigen Programme an ihre Bedingungen
und die gemeinsame Abnahme gebunden.

Der [lokale Wiederholungslauf](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/solo_auto_xzaudit.py)
darf die Inventur nur bei identischen Archivpaaren, Prüferquellen und
Laufzeitversionen übernehmen. Der direkte Inventuraufruf sowie
`--refresh` beim gemeinsamen Prüfer rechnen alles neu. Neue Bilder
brauchen eine eigene Prüfung. P0 und der Native-Vergleich laufen
bei jeder Wiederholung.

## Eingaben und Abgleich

| Originalarchiv | Byte | SHA-256 |
|---|---:|---|
| [Arduino #3000 · 18094033428](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52395578140/artifacts/18094033428) | 90.703.102 | `a8c159c328c84489b84590159efcedd30d77278b408c08a12cb7cafd3b853f6a` |
| [Native #1436 · 18094805850](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52395577794/artifacts/18094805850) | 31.460.900 | `3cdde602ca19e80e4f0a0ffdcacb7f1bbff32007813cf000102b2a58f042adbc` |

ZIP-Prüfsummen, CRC, eindeutige Namen, Maps, 20 Arduino- und zwölf
Native-Bilddateien sowie acht Wiederherstellungsabschnitte geprüft.
Diese 32 Dateien und acht Abschnitte sind zum jeweiligen Vorgänger
[Arduino #2999](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52381727873) und
[Native #1435](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52381727855) bytegleich.
Die ELF- und HEX-Werte unten betreffen die Anwendung ohne Bootloader.

| Board | Bauweg | ELF SHA-256 | HEX SHA-256 |
|---|---|---|---|
| RF1000 | Arduino | `5808a750f995dca0929bcd65f9dd2a5610ae2ad1622feac2e5f3e936ae6b5b4c` | `41fcf8d3e64d18756174fa572013a0a21f654de73e55515e5a0954b4e7d6af7d` |
| RF1000 | Native | `46c43fbf8db92ad550fd435a2998798f346433c854f9eaa87062c70ea885a617` | `903f26f2a4128679d52eb2f65b38d7b3a75b275d5b8e1d71ba8cafa059affc40` |
| RF2000 | Arduino | `62a40948119f4f569beda8e64088ddf0b51c7de20d689fa2317c5a9ea8edc8ca` | `b5f04bde9fc3841fe3586fd56ce5f546ea8b45bb5b9ac5f6a40246a6cae4affe` |
| RF2000 | Native | `93acdf21f5baca9232c5302674d32d62107d908ee297c681973c12babcc26784` | `70023753ab098cc8552f102cefdd392bb2acde23873d9c90c4bd38635a4d37b9` |
| RF2000v2 | Arduino | `626b71d0a00823f4cf0013386b5278252abb73074ac79275cd3fdf680b837ac5` | `ef0483890a4d9173324237234a102eb3177c674635c3e9db78dcd74caad06afd` |
| RF2000v2 | Native | `b58fbb595c24c827101b07a4007c085c7a6e7aa997f86030644815b4c960b8d4` | `06849d2fcebad57a28cbf91e89d98e009bb344b4b26990f475a5b6dba0b94d81` |
| RF2000-X44 | Arduino | `1a8fe4e72721cbf3cc5e54ac4f015d4e6c3c36e6ca6a27d0244fae9ab7183d09` | `3de4a0f144044c5385150710b21f6a1a7e65c8d986fa68a847a01de28314a89c` |
| RF2000-X44 | Native | `ab0c8b875f973f58bbffd356c7d37c1c7d4387ad4ccd1222fb4dbe8ca1c56ae6` | `4805741a9bc46c7045b69656be4b73e8dc7c3e08040b3f5061acf5d00893fc5e` |

Die [strenge P0-Nachprüfung](https://github.com/Nibbels/Repetier-Firmware/blob/c48c392c0f0d8cd2fa074e57079126c48d5ed70c/tools/task0034/global-a73-evidence.py)
läuft zusätzlich zur normalen CI mit verknüpftem Programm und erzwungenem P0-Nachweis.
Bei #2999 fehlte zunächst die Bindung an die geänderte Datumsziffer von M115.
Nach dem Einzelvergleich aller vier Programme wurden die zusätzlichen
Prüfsummen für ELF, Listing und Eigentumsnachweis hinterlegt.
Die bisherigen Werte und alle Einzelprüfungen bleiben wirksam.
Mit diesem Prüfer bestehen #2995 und #2997 mit je 414 Gegenproben,
#2999 und #3000 mit je 417. Alle vier haben 48 von 48 Prüfungen bestanden.

Auf #3000 und #1436 erklärt der Native-Vergleich alle Abweichungen,
in Tabellenreihenfolge 562, 548, 621 und 530 Byte je Board.
Die sechs Gegenproben bestehen. Die getrennten Einzelaufrufe und
der gemeinsame Prüfer liefern dieselben SHA-256-Werte der Standardausgabe.

- P0 auf #3000 mit 48 Prüfungen und 417 Gegenproben ergibt `cf6cab3944436a144a37acdc9db63c64bd90e4547c6a120e5bde0b5f769ddf4d`.
- Bauwegvergleich #3000 mit #1436 ergibt `56cfb189d9e8aca753f2bc2552075bd407e74aaeba5a978d3cf15535174769c5`.

Der kombinierte lokale Bericht zu #3000 und #1436 mit Python 3.12.16
und NetworkX 3.4.2 hat SHA-256
`28906899496ddd7da5bd9a426ad439a5dba1ffb1b7f69c20994dac62ec4bd8d3`.
Die beiden RX-Zwischenstände wurden unabhängig neu erzeugt und
byteweise verglichen. Die abschließende RX-Gegenprüfung der Referenz
ergab mit einem und vier Prozessen denselben Bericht. Alle 54
Python-Einzeltests der Automatisierung bestanden.
Neun Prüfungen vertauschter oder gemischter Archivpaare lehnten die
Eingaben bereits vor dem Start der parallelen Auswertung ab.

Die [dauerhaften Eingaben #2995 und #1431](Task0032-m400.md#task0039-und-reproduzierbare-eingaben)
bleiben die Referenz. Die Nachprüfung kann ausschließlich mit diesen
beiden archivierten ZIPs laufen. Beim erneuten Lauf dieser Referenz
stimmten alle zwölf RX-Modelle einschließlich der zusätzlichen
Z-Varianten und die vollständige Liste der offenen Speicherstellen
mit dem aktuellen Paar überein. Der Referenzbericht hat SHA-256
`301a935e7dfdb7233d1ed3459ee311305cc3594c3ff791512fd388a6ccedfc2c`.
Der gesonderte Abgleich der späteren
Datumsvariante erfordert die tatsächlichen CI-Archive.

### Eingaben für die gemeinsame Abnahme von 0032 und 0039

**31.12.2026.** Für RF2000-X44 verwenden wir das letzte gemeinsam
geprüfte Programmpaar auf `c48c392c0f0d8cd2fa074e57079126c48d5ed70c`
als Abnahmekandidaten. Bis `e69dfc13` änderten sich ausschließlich
acht Aufgabenprotokolle. Die [unabhängige Prüfung](Task0032-solo-audit.md)
der 417 Gegenproben, des Stacks, des neuen CMake-Baus und der
verlinkten Scanentscheidungen benötigt diese beiden Originalarchive.
Die dauerhafte Referenz #2995 und #1431 bleibt für ihre bisherigen
Bewegungsverläufe erforderlich. Sie enthält eine andere P0-Prüfung.
Diese Auswahl ist keine Freigabe und umfasst keine erzeugten Spuren.

Im [Verzeichnisabgleich](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/53036586754/job/164225622329)
war keines der beiden Archive bereits vorhanden. Die folgenden
Einträge liegen unter `Repetier-Firmware-Archive/new-evidence/Task0032/`.
Die Quelle ist jeweils `Nibbels/Repetier-Firmware`. Die vor dem
Schreiben geprüften Größen und SHA-256 stimmen mit der
[Rücklesung und den Originalen](#eingaben-und-abgleich) überein.

| Quelle und Datei | Zurückgelesene Byte und SHA-256 | Übertragung |
|---|---|---|
| [#3000](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52395578140/artifacts/18094033428) · `arduino-3000-c48c392c-artifact-18094033428.zip` | 90.703.102 · `a8c159c328c84489b84590159efcedd30d77278b408c08a12cb7cafd3b853f6a` | [53036703957](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/53036703957/job/164226006140) |
| [#1436](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52395577794/artifacts/18094805850) · `native-1436-c48c392c-artifact-18094805850.zip` | 31.460.900 · `3cdde602ca19e80e4f0a0ffdcacb7f1bbff32007813cf000102b2a58f042adbc` | [53036780970](https://github.com/Nibbels/RFx000-Evidence-Access/actions/runs/53036780970/job/164226261399) |

Die [statische RX-Übertragung](https://github.com/Nibbels/Repetier-Firmware/blob/b7ab2a0c86b96ca1af0c3cf70a25e9ccaed6078f/research/task0032-ports/solo_auto_transfer.md)
prüft insbesondere das zusätzliche EEPROM-Inventar in #3000.
Hostverläufe, physische Abnahme und Freigabe werden nicht übertragen.
