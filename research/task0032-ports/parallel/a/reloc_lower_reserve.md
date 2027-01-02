# H1 · E-Reservierung vor einem flachen XY-Schritt

Stand 02.01.2027, RF2000-X44 Solo, 64cd6eef. Die E-Prüfung vor
dem Schritt kann den [Z-Dienst bei flacher Folgefahrt](reloc_lower_clock.md)
auslassen. Für die [Kontur mit 842 Buchungen](reloc_fan_post.md)
lässt sich genau diese Sperre bei aktivem Advance ausschließen.
Der Zeitpunkt der E-Flanken bleibt eine eigene Frage.

## Wann die Reservierung immer gelingt

B zählt vorzeichenrichtig Grund- und ECMP-Schritte, M die
Motorpulse ab derselben Nullstellung. h ist der Vorhalt von 0 bis
16.383. Saldo p = B + h − M und nominelle Schuld q = p − h = B − M.
Gültige Anfangswerte, keine Löschung, Sperre oder neue Kalibrierung,
keine verlorenen Pulse. Die Bewegung kann unterbrochen werden,
wenn diese Buchhaltung erhalten bleibt.

Bleibt B einschließlich Anfang innerhalb [L,U], so bleibt M bei
Start mit B = M = 0 innerhalb [L,U+16383]. Jede einzelne Flanke
geht um eins auf das ganzzahlige Ziel B+h zu. Ein Richtungswechsel
oder eine Wartezeit bewegt M nicht. Auch eine Änderung des Vorhalts
ändert q nicht. Die Aussage gilt damit für jede Reihenfolge von
Dienst, Vorhalt und Buchungen, solange die genannten Voraussetzungen
gelten. Bei Einstieg mit M0 gilt allgemeiner
[min(M0,L),max(M0,U+16383)].

Für die erste Variante und Spannweite s = U − L folgt
−s − 16383 ≤ q ≤ s. Bis einschließlich s = 16382 liegt q stets
in [−32765,16382]. Damit ist die Reservierung von zwei Schritten
in beiden Richtungen möglich. Das gilt auch bei Rückzug und
Wiedervorschub innerhalb dieser Spanne und bei ausbleibendem
Timerdienst. Maßhaltigkeit und dauerhafter Durchsatz folgen daraus
nicht. Bei größeren Spannen muss die tatsächliche Schuld geprüft
werden. Allein der Endwert von B reicht nicht.

## Größere Spannen und Modus ohne Advance

Für gültiges q in [−32767,16384] bleiben bei Advance nur
vier Sperrwerte. Der [Prüfer](reloc_lower_reserve.py) setzt sie
direkt ein, ohne ihre Erreichbarkeit auf einer Fahrt anzunehmen.

| Angeforderte Richtung | q | p bei beliebigem zulässigem h | Pulse bis frei |
|---|---:|---:|---:|
| vor | 16383 | ≥ 16383 | 1 |
| vor | 16384 | ≥ 16384 | 2 |
| zurück | −32766 | ≤ −16383 | 1 |
| zurück | −32767 | ≤ −16384 | 2 |

Die Richtungswahl ist in allen Sperrfällen erlaubt. Jeder Puls
bewegt q um eins auf −h zu. Bei unveränderter Grundbuchung kann
der Dienst eine freigewordene Reservierung derselben Richtung
nicht erneut sperren, da −h immer in beiden zulässigen Bereichen
liegt. Ohne Advance muss p null werden. Bei höchstens zwei offenen
Schritten aus dem vorigen zugelassenen Slot reichen auch hier
höchstens zwei Pulse, die Richtungswahl ist sofort erlaubt.

Ein einziger gehaltener Gegenschritt bei Advance kann beide
Richtungen zulassen und selbst unbedient bleiben. Wird ein
angeforderter Drain vor der Richtungswahl zurückgenommen, ist
für diesen Puls weiterhin eine wirksame Folgebuchung oder eine
vollzogene Entleerung erforderlich. Ohne einen solchen Termin
gibt es keine allgemeine Frist für die Flanke.

## Bedingte Zeit bis zum nächsten Z-Dienst

Am abgewiesenen Slot kehrt der Executor vor E- und XYZ-Änderung
mit 512 zurück. Für denselben Versuch seien der Timer bereits
wirksam scharf, der übernommene Rest gültig und die
[COMPA-Bedingungen](reloc_timer.md#compa-für-laufende-e-bedienung)
erfüllt. Festes I von 36 bis 40, keine andere Buchung, Sperre,
Neuaktivierung oder Änderung des Auftrags. Bis zu vier Vergleiche
genügen einschließlich eines nahen Altziels mit verbleibender
Wartezeit, einer DIR-Wahl und zweier Pulse. Beim Altziel wird die
Restzeit im ersten Dienst programmiert. Bei bereits laufender
Wartezeit entfällt dieser erste Dienst. Jeder Abschnitt kostet
höchstens 42 × 64 + 4234 = 6922 Takte. Nach höchstens 27.688
Takten ist die Reservierung frei.

Zusätzlich gelten alle [Bedingungen für Timer1 und Z](reloc_lower_clock.md#obergrenze-für-ein-festes-ziel)
auch bei kurzen Wiederholungen. Insbesondere muss bei **jedem**
betroffenen Vergleich der Auswahlverzug plus 404 unter der alten
Periode bleiben. Ab Fälligkeit führt jeder reguläre Besuch zum
Z-Dienst oder scheitert ausschließlich an dieser E-Prüfung für
denselben aktiven XY-Slot. Nach Freigabe bleibt der Slot
zugelassen. Dann reichen bis zur Rückkehr des ersten Versuchs
65.280 + 42.500 = 107.780 Takte. Bei Ablehnung genügen einmal
27.688 für die gesamte Blockade einschließlich weiterer früher
Versuche und erneut 107.780 bis zur erfolgreichen Rückkehr.
Zusammen mit der langsamsten Rampenstufe von 51.017 ergibt das
für n > 0 ab Zielveröffentlichung höchstens

    130815 + 294265 × n CPU-Takte.

Das setzt die angegebenen Auswahlfristen voraus. Ob sie in jeder
solchen Wiederholung erreichbar sind, bleibt offen. Bei sicher
freier Reservierung gilt die engere Rechnung ohne diesen Zuschlag.
Ausgeschöpfte Segmente mit separaten Wartezweigen über 1.000 und
1.280 Takte, Pause, erneute Aktivierung, andere Auslassungen und
geänderte Ziele sind von dieser Zusatzrechnung ausgenommen.

## Prüfumfang und Wiederholung

Beide X44-Bildpaare abgeglichen. Der Hostlauf verwendet die
abgeglichenen Körper von ExtrusionOutput, PhysicalEClock und
HAL.cpp mit C++11 und UBSan. Register, IRQ-Sperre, DIR und
Puls sind modelliert. Der Zähler springt für die Zustandsprüfung
auf den jeweiligen Vergleich. Die Zeitwerte stammen aus der
gesonderten IRQ-Rechnung.

* 4.915.200 Kombinationen mit Advance über alle 16.384 Vorhalte,
  vier Sperrwerte, fünf Anfangszustände, fünf Intervalle und
  drei OCR-Abstände. Bei bereits aktivem Timer entscheidet
  dessen Wartezeit unabhängig vom vorgegebenen Abstand.
  Weitere 300 Kombinationen ohne Advance. Höchstens vier Vergleiche.
* 60 unterbrochene Entleerungen mit anschließendem zweitem
  Gegenschritt oder erneuter Entleerung.
* 240 Mischläufe über 1.440 Teilstrecken und 12.401.280 gebuchte
  Schritte. B pendelt zwischen 0 und 842 oder 16.382. Beobachtetes
  q von −13.190 bis 16.382. Jeder Lauf endet nach Drain bei null.
* Vier Gegenproben verändern die beiden Grenzen, die DIR-Freigabe
  und die Vorhaltbuchung. Alle vier werden verworfen.

Ab research/task0032-ports mit den [Importpfaden des Folgetests](reloc_lower_follow.md)
und aktiven Assertions ausführen.

    python3 -B parallel/a/reloc_lower_reserve.py "$FW" 3006.zip 1442.zip 3007.zip 1443.zip

SHA-256 der Standardausgabe
`b38bfd08f1328ae5aeb9dd0b15bf4089fcae7275808ff8c8096aa48d51fe1c9e`.
