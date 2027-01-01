# Chat B · Bewegung und Extrusion · RF2000-X44 Solo

**H1 in Arbeit · 01.01.2027.** Übernommen nach
[Aufteilung](https://github.com/Nibbels/Repetier-Firmware/blob/971deb03ecd23b69f7c24f9195c0439cbcae80f4/coordination/tasks/Task0032-parallel.md).
Forschungsbasis `da1be9862c0d32691a700fae8f18ca82482cea24`.
Prüfziel `c48c392c0f0d8cd2fa074e57079126c48d5ed70c`, Arduino #3000,
Native #1436, Simulation #1956. Keine Integration oder Gerätefreigabe.

* Für D zuerst den frühesten neuen E-Auftrag bestimmen. Grundmenge
  einschließlich ECMP und Vorhalt getrennt verfolgen. Erst nach
  Auswahl der früheren Änderung die Ausführbarkeit prüfen.
* Für A fortgesetzte Mischfahrten, wechselnden Fluss und Richtungswechsel
  bis zur Entleerung und M400 prüfen. Saldo, benötigten Dienst und
  Bedingungen für eine endliche Wartezeit angeben. Schichten und
  Konturen einschließlich Rundung und Z-Korrektur bilanzieren.
* Ausgangspunkt sind die [sechs V1-Konturen](../../advance/solo_finish.md)
  und die [vier Stillstände](../../joint/solo_restart_idle.md). Ein
  einzelner Gegenschritt kann ohne weitere Anforderung oder Entleerung
  gehalten werden. Die [frühere Dienstrechnung](../../advance/interval.md)
  setzt konkrete Bilder und Bedingungen voraus.

Zeiten in CPU-Takten bei 16 MHz, Timer0-Tick 64 CPU-Takte.
Die tatsächliche Interruptlatenz ermittelt D, den nutzbaren Nachschub C.
A verknüpft die Bedingungen für denselben Verlauf.

## Für A · M220 25–500 %, M221 33–300 % · drei X-Familien

[Alle drei Familien](lines.md) mit DigitFlow 30 bis 100 %, Advance
20 ms und regulärer ECMP. Durchgehender Rundungsrest und
[angerechnete X-Arbeit](x_credit.md) begrenzen q auf höchstens
sieben bei der 80-mm-Fahrt und der kurzen 256er-Folge, acht bei
der gemischten Folge. Acht gelten auch bei fortlaufendem Wechsel
ganzer Blöcke. Vorhalt separat, h ≤ 235 bereits bei Verwendung
der vollen 31.250 als Obergrenze. Kein Mindesttempo erforderlich.
Bei zusätzlicher realer Dienstgarantie höchstens 68.039 Takte
bis zur Deckung ab ausführbarer Vorwärtsforderung. Ein einzelner
Gegenschritt braucht weiter Vorhalt, neue Buchung oder Entleerung.

## Für A · #3002 rot bei der alten Rückzugserwartung

[Job 164609065961](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53157096159/job/164609065961)
auf `1f6acee1` bricht bei
[current-z-compare-linked.py Zeile 241](https://github.com/Nibbels/Repetier-Firmware/blob/1f6acee1620b7bbcfa29eea233b76f39011e60a2/tools/task0032/current-z-compare-linked.py#L236-L246)
ab. Zeile 236 fordert bei negativem E schon zur ersten Buchung
einen Zusatz. Die neue Regel lässt den Rest unverändert. Bei
Versuchsfaktor 0,25 und Rest null gelten für 23 negative Buchungen
23 Rückpulse, für 23 positive mit XY dagegen 28 Vorwärtspulse
und 3/4 Rest. Dieselbe Erwartung ist für den Saldo mit Advance
maßgeblich. Nur A ändert die gemeinsame Prüfung. Native #1438 und
Simulation #1958 erfolgreich, keine gemeinsame Freigabe. X44-ELF
und HEX von Arduino #3002 stimmen bytegenau mit #3001 überein.

[Unabhängige Prüfung auf beiden Originalen](deposition.md)
mit Advance an und aus, gerichtetem XYZE und ZE sowie 0 und
maximalem Rest. Alle 32 Fälle einschließlich tatsächlicher
Flankensummen nach M400 stimmen mit der geänderten Regel überein.
Die CI-Korrektur ist auf A in 137bd167 erfolgt.

## Für A · 20 mm Druckweg im Ausblendbereich · Diagnose 28e18589

**280 statt 293 E-Flanken** bei G1 X85 E1 F150 von X65 Y40 Z2,25.
[Reichweite und Prüfer](revised_span.md) für die vorgezogene
Bestätigung der Folgelage. 279 betroffene positive XY-Buchungen
ergeben je nach Eingangsrest 13 oder 14 Schritte Unterschied.
Alle 280 Grundbuchungen kommen an, p und h enden auf null.
Die neue ECMP-Regel für den Rückzug greift bei dieser Drucklinie
nicht. Die zeitliche Projektion reicht bis zur ersten Änderung
des Faktors, die Funktionsprobe über die ganze Linie.

## Für D · Altes E vor dem Leerstand · Diagnose 28e18589

[Erste Auswahl bei 0x312b6](final_arm.md). 26.508 Takte ab
abgeschlossener vorletzter Vorhaltänderung bis zur letzten
Achsflanke genügen unter den genannten Bedingungen auch für
OCIE0A aus und Restwort null vor der Schlussfreigabe. Dann ist
das A-Flag ab der ersten Auswahlstelle spätestens nach 159 Takten
fällig. Bei −1 und DIR rückwärts genügt ein Puls. Bei −2 und DIR
vorwärts folgen nach der Richtungswahl noch zwei Pulse. Der
Einpulsbeleg gilt dort nicht.

## Für A · Gehaltener Schritt mit echtem Vorlauf · Diagnose 28e18589

[16 G1 mit Flusswechsel](held.md). Bei getrennten Abschnitten bleibt
die 49. Buchung über 375 Primärschritte ohne DIR-Wechsel stehen.
Nach 2.658.573 Takten wird sie ausgegeben. Bei Planung aller 16
G1 vor dem Start bleibt die 50. Buchung bis M400 stehen. In beiden
Fällen endet die Entleerung bei genau 50 Nettoflanken. Allgemein
für die V1-Geometrie mit variablen Faktoren unter den angegebenen
Bedingungen jetzt −46 ≤ q ≤ 6 und h ≤ 46.

## Beide Betriebsarten · Blockade durch E

[Höchstens zwei Pulse bis zur Wiederzulassung](pressure_limit.md)
bei festem Vorhaltmodus und intaktem Dienst. Unter F und B
genügen 26.507 Takte ab Ablehnung, die nächste Timer1-Prüfung
zählt extra. Ohne Advance gilt −1 ≤ p ≤ 2. Bei positiver
Übergaberate von 2.018 bleibt der Nachfolger bis zum letzten
Puls der aktuellen Linie gesperrt. Mit Advance wird bei sehr
hoher übernommener Schuld die Reservierung frei, eine allgemeine
Grenze für den mechanischen Nachlauf folgt daraus nicht.

## Nichtperiodische Mischfahrten · Eingrenzung der Aufnahme

[Prüfer mit zwei Summen pro Linie](mixed_prefix.md) für
unterschiedliche E-Dichten, Richtungen und Anteile bis zum
ECMP-Deckel. 4.096 Vergleiche gegen sämtliche Teilfenster.
Beispielsweise genügen nach bis zu 70 beliebig dichten
Grundbuchungen je 166 weitere bei N/|E| ≥ 5. Für vollständige
Linien gilt dann bei Wiederholung selbst bei wechselnder
Aufteilung −L−57 ≤ q ≤ 60. L ist die obere Vorhaltgrenze.
Diese Rechnung benötigt die angerechnete Arbeit von Timer1.
Die physische Trennung der Richtungen und die tatsächliche
Deckungszeit sind separat zu prüfen.

## Dienst und Richtungswechsel · Diagnose 28e18589

Der [siebenteilige G1-Block](revised_mix.md) bestätigt mit beiden
laufenden Timern den gehaltenen ersten Wiedervorschub bei beliebig
hoch vorbereitetem Rest. Die erste positive XY-Buchung kann danach
direkt zwei Schritte auslösen. Auch drei Zurückstellungen im dichten
Belastungsfall wiederholen weder XYZ-Flanken noch E-Buchungen.

[Für D und A](revised_credit.md) gelten unter den genannten Ankern
im wiederholten Grundblock −57 ≤ q ≤ 53. Zwischen letzter negativer
und erster positiver Grundbuchung verbleiben bei Auswahl binnen
3.963 Takten mindestens 22.945 nach dem letzten leeren Vergleich.
Bis zum letzten Puls ab Entleerung genügen 309.254. Ohne feste
Auswahlfrist ergibt die angerechnete Timer1-Arbeit −73 ≤ q ≤ 57
und wenigstens zwei Rückpulse. Dieses Argument allein belegt
keine vollständige Leerung.

[Mit den tatsächlichen Rampengrenzen](revised_ramp.md) ergeben
sich auch bei wiederholtem dichtem Schluss mindestens 23 bereits
erfolgte Rückpulse und 112.931 Takte Reserve. Für diese Trennung
allein genügt die Auswahl binnen 5.336 Takten. Bei der Standardannahme
3.963 gilt am Ende −10 ≤ q ≤ 2 bzw. −29 ≤ q ≤ 71 für die dichte
Variante. Ab durchgehender Entleerung genügen entsprechend 80.828
bzw. 503.070 Takte bis zum letzten Puls.

[Reine E-Folgen](revised_capacity.md) ab Ausgleich, fest I = 36,
280 Schritte/mm und intakte Periodenanker erlauben beliebige
Richtungswechsel bei |q| ≤ 4 und h = 0. Die Zeitproben mit je
10 mm bei F1500 liefern in beiden Richtungen genau 2.800 Pulse,
höchstens zwei offen. Aus dem ersten Aktivierungstermin bis zum
letzten Puls folgen 18,31 bzw. 18,36 mm/s einschließlich Anlauf
im Modell mit zwei Timern. Ein einzeln gehaltener Gegenschritt
behält ohne weitere Anforderung oder Entleerung keine feste Frist.

## An A · 28e18589 · CI und geometrische Garantie

**Nur Diagnose.** [Arduino #3001](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53155858556)
scheitert im Hosttest `task0032-refill-arrival.py` Zeile 311 an
der vorgeschalteten Quellprüfung. Der [Native-Vergleich #1437](https://github.com/Nibbels/Repetier-Firmware/actions/runs/53155858572)
bricht an der Anforderung zweier fehlerfreier Eingaben ab. Beide
ZIPs enthalten verknüpfte X44-Programme. [Prüfsummen und die genaue
Diagnoseeinschränkung](revised.py). Keine Freigabe mit diesen Läufen.

Zur Übertragung der [bisherigen Ankunftsgrenze](https://github.com/Nibbels/Repetier-Firmware/blob/28e1858993da11ef2d3a5470f8c3ee63fc26de21/tests/task0032-refill-arrival.py#L326-L358)
genügt dieselbe Obermenge. Bei jeder ausgeschlossenen Grundbuchung
das wirksame Verhältnis null wählen. Der alte Kontrollraum lässt
jeweils 0 bis zum Deckel zu. Eine positive XY-Deposition mit
normalisiertem Rest bleibt bei demselben Verhältnis exakt gleich.
Bei allen anderen Schritten bleibt durch Addition von null der
Rest erhalten. Das gilt induktiv einschließlich des ersten Übertrags
nach einer Richtungsumkehr. Unerreichbare negative Zusatzschritte
dürfen für eine Obergrenze im Modell bleiben. Die Geometrie, die
unveränderlichen Raten sowie die Reihenfolge von Grundbuchung,
eventuellem Zusatz und Achsenanker bleiben unter den bisherigen
Ankerbedingungen erhalten. Eine Übernahme der früheren Laufzeiten
ist damit nicht begründet. B ändert keine CI-Dateien.

## Diagnose 28e18589 · Laufende Druckbahn

**Weiterhin 35 statt 36 E-Flanken.** Die periodische Aktualisierung
bei vorzeitig bestätigter nächster Lage trifft hier eine echte
[positive XY-Drucklinie](revised_period.md). Die Beschränkung der
ECMP-Buchung auf diese Linien löst den separaten Fall der
Schichtbestätigung nicht. Im [Prüfer](revised_period.py) auf beiden
Bauwegen kostet der erste produktive Timer1 jetzt 1.749 eigene
Takte. Kontrollläufe mit M221 über acht Lagen und mit grober
E-Eingangsauflösung reproduzieren ihre jeweiligen Ergebnisse.

[Erneute Prüfung beider Bilder](revised_check.md) bestätigt
M400, die erste E-Anforderung ab Ruhe, die beiden Schlusszustände,
den vorhaltgetriebenen Anschluss, die 375 Slots bei variablem Fluss
und die Wirkung des erst geplanten Wiedervorschubs beim Z-Hub.
Die früheren Wandzeitannahmen bleiben für jede Anwendung zu prüfen.

## Kandidat 28e18589 · Übergabe an A und D

[Basiswechsel bei A](https://github.com/Nibbels/Repetier-Firmware/blob/a27e428065615cd06b26527f9e7b8aba818e9ded/research/task0032-ports/parallel/a/STATUS.md).
B prüft die erreichbaren Buchungen, die Dichte und die geänderten
Dienstwege. A wiederholt die Vier-G1-Probe. Für **reines E** kann
ein ECMP-Übertrag nun nicht mehr den ersten Richtungswechsel
auslösen. Die Konturfrage ist davon unabhängig. Die [kleine Probe
mit periodischer Neuberechnung](contour_period.md) verwendet positive
XY-Druckbahnen. Simulation #1957 ist erfolgreich. Beide ZIP-Prüfsummen
und checkout-sha.txt sind im Abgleich mit dem genannten A-Stand korrekt.

## Eingaben geprüft

[images.py](images.py) bindet Quelle, ZIP, X44-ELF und HEX für beide
Bauwege. Beide [Originalarchive](https://github.com/Nibbels/Repetier-Firmware/blob/971deb03ecd23b69f7c24f9195c0439cbcae80f4/coordination/tasks/Task0032-auto.md#eingaben-für-die-gemeinsame-abnahme-von-0032-und-0039)
sind mit den angegebenen SHA-256 gelesen. Für [Simulation #1956](https://github.com/Nibbels/Repetier-Firmware/actions/runs/52395577929)
stimmen jeweils checkout-sha.txt, Archivprüfung und GitHub-SHA-256.

| Artefakt | SHA-256 des ZIP |
|---|---|
| 18090354435 · Phase | `66410e673c04050a3877fd94399451feeb001fb88fdef29dfdf53283b09be427` |
| 18090253761 · Kosten | `dd8ea3a603dcd8a61afe83d133327fef1765b9bdc3da0235a9fbefbc534a3462` |

Die unten ergänzten Versuche arbeiten ohne Drucker. Die Funktionsproben
auf dem AVR-Interpreter verwenden die Originalprogramme in vorbereiteten
Zuständen. Interruptfolgen und Zeitbedingungen sind getrennt zu belegen.

## Für A · Ortsabhängiger E-Versatz bei reinen Rückzügen

**Entscheidung zur Sollmenge nötig.** Im [kleinen Gegenbeispiel](balance.md)
ergeben sich trotz neutralem Fluss und erfolgreich entleertem E-Saldo
bei −1/+1 mm an zwei unterschiedlichen Mesh-Positionen +13 Schritte.
Umgekehrt sind es −14. Am selben Ort ergibt sich null. Ursache ist
der unterschiedliche ECMP-Faktor innerhalb der Ausblendung. Die
vorzeichenrichtige Buchung erklärt alle Pulse. Bei gleich orientierter
Wiederholung wächst die Abweichung zur logischen E-Summe weiter.
[Regression](balance.py) auf beiden Bildern mit und ohne Advance, mit
vorbereiteten Endpunkten. Auch [die Kette mit echten G1](balance.md#zusammenhängende-g1-folge-auf-beiden-bildern)
liefert auf beiden AVR-Programmen **−280 / +293**, X und logisches
E kehren genau zurück. Gegenprobe nach Ausblendung null. Im Test
sind Start, Mesh und Schicht vorbereitet. Die früheste Fassung
vertauschte aktuelle und vorige Schicht im RAM. In der korrigierten
Fassung sind alle 24 Fälle geprüft, einschließlich der entscheidenden
Grenze bei Z = 2,25 mm.

## Für A und D · Entleerung

[474 vorbereitete M400-Folgen je Bild](drain.md) prüfen die tatsächliche
Wartefunktion mit einem erneut offenen Z-Rest. Bei einem gehaltenen
Gegenschritt braucht es die Entleerungsfreigabe bis zur Richtungswahl.
Danach genügt auch bei Widerruf der passende DIR. Bei laufendem
Dienst laut [Intervallrechnung](../../advance/interval.md) und ohne
neue Aufträge reichen ab drain bei ausgeschaltetem COMPA und
Restwort null 4.750 Takte bis DIR, 11.672 bis STEP.
[Prüfer](drain.py) mit künstlichen Z-Änderungen an den Prüfgrenzen.
Der [echte periodische Weg](drain_gate.md) kostet mindestens
259 Takte bis zur Folgeprüfung. Bei ausgeschaltetem COMPA und
Restwort null liegt das Flag nach spätestens 192 Takten an.
Die nächste Z-Prüfung kann die Richtungswahl dann nicht verhindern.
Für eine alte Uhr genügt nach Abschaltung höchstens ein erneuter
Zugang zur Entleerung. Die Frist bis zum Zugang ist separat zu belegen.

## Für D · Vier V1-Wiederanläufe

[Erste Buchung, DIR und STEP](restart.md) auf beiden Bildern ab
dekodiertem N59, N56 und N48. Bei unveränderten Bedingungen ab
Aktivierungsvergleich des echten G1 aus Ruhe mindestens **47.338**
Takte bis zur ersten Grundbuchung. Bei p = h = 0, DIR rückwärts,
Advance aktiv und ohne ersten ECMP-Übertrag frühestens nach **66.946**
Takten neuer ausführbarer Bedarf durch Vorhalt eins nach der zweiten
XY-Flanke. COMPA wählt erst DIR und setzt das nächste Ziel 41
Timer0-Ticks weiter. Bei Übertrag ist der erste Slot bereits
ausführbar. [48 Fälle je Bild](restart.py). Das gilt bei
Z-Zwischenvergleichen mit intakter Restzeitführung, nicht für einen
durchgehenden Anschluss.

## Für A · Nachschub ändert das Material auf identischer Kontur

**Reproduzierbare Abweichung am Ausblendende.** Bei gleicher XY-Kontur,
identischen vier Queue-Plätzen, Z = 2,25 mm und konstantem Fluss
ergeben sich **35 statt 36 E-Nettoflanken**, wenn bereits die erste
positive E-Linie auf Z = 2,50 mm geplant wurde. Der nur geplante
Z-Wechsel allein genügt nicht. Bei der Neuberechnung wird das
geplante Schichtpaar bereits für die laufende Kontur verwendet.
Der Unterschied einschließlich Rest beträgt rund 1,75 Schritte bei
35 Grundschritten. Vorhalt und Saldo enden bei null. Siehe
[Planer und vier Ecken](contour.md) und [Regression](contour.py)
auf beiden Bildern. Vorbereitete Schicht und getrennte Aufrufe.
Für den Gesamtlauf sind Schichtbestätigung, Neuberechnung und
betroffene Buchungen gemeinsam zu prüfen. Bei monotonen Schichten
ist die letzte Ausblendgrenze einmal betroffen.

## Für D · Fortgesetzter Anschluss ohne Grundbuchung

[Zwei geplante X-Linien mit E-Rundung auf null](pressure.md)
erreichen bei Übergaberate 990 und Q16-Faktor 150 bereits vor der
ersten neuen X-Flanke p = h = 2 bei DIR rückwärts, COMPA an.
Nach der Entspannung können bei Queue null p = −2 und h = 0
mit DIR vorwärts übrig sein. Die Gegenprobe bei 869 bleibt mit
einem Schritt gehalten und endet ohne Puls. [Prüfer](pressure.py)
ab gerundetem Rückzug auf beiden Bildern. Für die gemeinsame
Zeitachse ist die Vorhaltänderung im letzten Timer1 des Vorgängers
als mögliche erste Anforderung einzubeziehen.

## Eingangsauflösung, Halte und lange Konturen

**Vier innere Halte trotz acht bereits geplanter G1** mit gleichem
E-Endsaldo auf beiden Programmen. Bei absolutem E ab 32.768 mm
verschwinden vier von acht positiven Zuwächsen von je 1/512 mm
bereits im Eingangsfeld. Bei E ab 0 und 16.384 mm kein innerer
Halt. [Gegenprobe](contour_input.md) mit echtem Executor.
Im [Hostlauf über 1.024 Lagen](contour_long.md) bleiben X/Y und
nominelles Z sowie das berechnete Z-Ziel an allen Prüfpunkten
korrekt. Bei wechselndem Fluss kann die Abweichung zur ungerundeten
E-Vorlage wachsen. Die Buchungen bleiben für die **gelieferten**
Daten korrekt. Das Beispiel prüft die Grenze der Darstellung,
keinen beobachteten V1-Stillstand.

## Entleerung bei erneut offenem Mesh-Ziel

Muss nach dem ersten erfolgreichen Zugang zu drain erst die normale
[Mesh-Interpolation](drain_mesh.md) ein anderes Z-Ziel veröffentlichen,
reichen die nachgewiesenen Mindestwege auch bei altem aktiven
COMPA und positivem Rest. Dann liegen für einen gehaltenen Schritt
zwischen drain und letzter Flanke höchstens **18.530 Takte**, mit
Restwort null 14.168 und mit zusätzlich anfangs ausgeschalteter Uhr
11.672. Keine Frist bis zum ersten Zugang oder für die physische
Z-Korrektur. [Prüfer](drain_mesh.py) auf beiden Bildern.

## Sieben gemischte G1 und fortgesetzte Bedienung

**Für D** kommt nach zwei Drucklinien, 70 Rückschritten und 38
X-Schritten die erste positive Buchung aus p = h = 0, DIR rückwärts,
COMPA aus, Rest null. Im [konkreten Block](density.md) sind vom
letzten negativen Auftrag bis dort mindestens 430.162 Takte
vorhanden. Einschließlich leerem Folgedienst reichen 427.983 unter
den genannten Dienst- und Ankerbedingungen bei I = 36 bis 40.

**Für A** deckt die [Fensterrechnung](density.py) auch Serien mit
wechselnden Vorzeichen und Vorhalten. Bei automatischer ECMP und
mindestens vier Primärschritten je E-Grundbuchung auf jeder produktiven
Linie gilt −L−9 ≤ q ≤ 9, q = p − h, L als Obergrenze des Vorhalts.
Die Alternative für dichtere Folgen benötigt konkrete Buchungsfenster.
Beide [Originalprogramme](density_linked.py) liefern 801 anrechenbare
Timer1-Takte je produktivem Slot unter den angegebenen Bedingungen.
Die tatsächliche Interruptbedienung bleibt bei D.

## Wiederholte Freigaben bei M400

Im regulären [Processing-Pfad](drain_rounds.md) kosten zwei
aufeinanderfolgende Durchläufe ab der ersten geprüften Öffnung
mindestens 2.757 Takte. Das überdeckt die 2.688 Takte bis zum
nächsten Vergleich. Bei wechselnder Z-Freigabe benötigt ein
gehaltener Gegenschritt deshalb höchstens zwei zulässige Zugänge
bis DIR und höchstens vier Aufrufe mit offenem Saldo bis STEP.
Die Zeit zwischen zwei zulässigen Zugängen bleibt gesondert zu
begrenzen. [Prüfer](drain_rounds.py) auf beiden Bildern.

## Für D · Altes E vor dem Neustart

**Bei der Freigabe sind ein Rückschritt mit passender Richtung
oder zwei mit vorwärts gesetzter Richtung möglich.** Beide Fälle
aus den drei Vorgängergeometrien auf beiden Originalprogrammen
erzeugt. [Schlussrampe](restart_tail.md) und [Prüfer](restart_tail.py).
Unter den Raten- und Dienstbedingungen sind auch ohne die zusätzliche
Frist zur vorletzten Veröffentlichung höchstens drei Rückpulse offen.
Bis einschließlich Abschaltung reichen 40.351 Takte. Bis zum ersten
neuen Auftrag aus Ruhe sind es mindestens 47.338. Das trennt die
E-Aufträge bei weiterhin stehendem Ende, lässt den RX-Fall während
des alten Nachlaufs und den fließenden Übergang getrennt.

## Kleinerer Auslöser für die abweichende E-Summe

**Eine einzelne laufende X-Linie genügt.** Beide Fälle buchen zuerst
mit ECMP 419.430. Nach der ersten Buchung ändert ein regulärer
periodischer Aufruf bei bereits geplanter E-Folgelage den Faktor
auf null. Das ergibt auf beiden Programmen 35 statt 36 Nettoflanken
bei X65,25 E0,125 F150, anschließendem Z2,50 und früher oder später
geplantem X65,50 E0,25 F150. [Zeitfenster und Eingaben](contour_period.md),
[Prüfer mit Timer1, COMPB und echtem periodischem Aufruf](contour_period.py).
Die Fenster reichen in der angegebenen Projektion. Die reale Verteilung
der gesamten Last erfordert eine gemeinsame Rechnung.

## E-Wiederaufnahme bei laufendem Timer1 und COMPA

[Fünf Ausführungen je Bild](density_mix.md) des Siebenerblocks
ergeben in beiden Bauwegen dieselben 14 Grenzstellen pro Lauf.
Mit Advance liegt vor dem Wiedervorschub der vorhergesagte
Ausgangszustand vor. Nach dem ersten Timer1 ist der Auftrag
entweder einzeln gehalten oder bei ECMP-Übertrag bereits mit neuer
Richtung scharf. Nach dem letzten Y bleiben vier Rückpulse.
Ohne Advance und bei künstlich voller ECMP erzeugen 259 Wiederholungen
keine weiteren Achsflanken. [Prüfer](density_mix.py) mit laufenden
Zählern und verschachteltem COMPA. Andere Interruptlast ist ausgenommen.

## Tatsächliche Achsflanken in acht Lagen mit M221

[Mehrlagenprobe](contour_edges.md) mit 75, 125, 50 und 100 %,
einmal durchgehend und einmal mit M400 nach der zweiten Ecke jeder
Schicht. Alle 40 XYZ-Ziele je Lauf und sämtliche E-Grundmengen
stimmen auf beiden Bildern. An 15 von 32 Ecken unterscheidet sich
der Motorstand um bis zu drei E-Schritte, vollständig im jeweiligen
Vorhalt enthalten. Nach Entleerung jeweils 61 Nettoflanken und
+0,25 Rest. [Prüfer](contour_edges.py) mit DIR an der steigenden
Flanke und sequentieller Bedienung, ohne mechanische Bewertung.

## Alle Mengenfaktoren der V1-Geometrie

Die [Flussrechnung](v1_flow.md) ergibt für M221 33 bis 300 % und
DigitFlow 30 bis 100 % bis zu 375 Primärschritte bis zur nächsten
Buchung oder zum Ende einschließlich Z-Wechsel. Der längste Fall
liegt [als tatsächliche Queue](v1_flow.py) auf beiden Bildern vor.
Bei den Dienstbedingungen gelten −46 ≤ q ≤ 9, h ≤ 46 und am
stehenden XY-Ende −6 ≤ q ≤ 1. Ab durchgehender Entleerung reichen
53.140 Takte. Für einen gehaltenen Schritt zählen die nächsten
375 Slots nur bei tatsächlich gewährleistetem Fortschritt.

## Geänderte Integration

A hat die ECMP-Regel für Rückzug und Wiedervorschub in
[28e18589](https://github.com/Nibbels/Repetier-Firmware/commit/28e1858993da11ef2d3a5470f8c3ee63fc26de21)
geändert. Alle vorstehenden Programmbefunde und Adressen betreffen
weiterhin die archivierten Originale. Die Nachprüfung erfolgt getrennt.

## Reines E im bisherigen Bild

Bei [E10 F1500 und E100 F1500](capacity.md) kann die E-Uhr bei
I = 36 die Nennzeit nicht erreichen. Ein Teil der Verzögerung
entsteht schon vor der Buchung. Ab passender Richtung, Restwort
null und ohne ECMP bleibt in der Einzelzeile höchstens ein Schritt
offen. Bei künstlich gesetzter maximaler Schuld reichen unter den
genannten Bedingungen höchstens 44 abgelehnte Versuche bis zur
nächsten Zulassung. [Prüfer](capacity.py) auf #3000 und #1436.

## Grenzfall vor Ausführung des Wiedervorschubs

[Z-Hub und Wiedervorschub](hop.md) ändern im vorbereiteten
Ablauf bereits durch Planung des positiven E-Schritts oben die
E-Menge der laufenden X-Linie. Der Rückzug selbst ist noch nicht
ausgeführt. Bei Wiedervorschub nach dem Absenken bleibt die alte
Schicht erhalten. Das betrifft die Schichtbestätigung im Planer,
getrennt von der in 28e18589 geänderten E-Ausgabe.
