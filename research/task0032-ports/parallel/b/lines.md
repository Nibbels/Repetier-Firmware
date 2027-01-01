# Durchgehender E-Dienst bei wechselndem Fluss auf den drei X-Profilen

**Bei M221 von 33 bis 300 % sind höchstens acht Schritte der
gebuchten Grundmenge einschließlich ECMP ungedeckt.** Das gilt
für die drei positiven X/E-Familien aus der [bisherigen
Eingangsprüfung](../../solo_e_inputs.md), auch bei wechselnder
Menge und in beliebiger Folge ganzer Blöcke. M220 darf den ganzen
Bereich 25 bis 500 % nutzen. Die Rechnung benötigt keine nominelle
Zeit zwischen zwei Primärschritten.

Grundlage sind die [angerechneten Timer1-Takte](x_credit.md) und
[COMPA-Bedingungen](revised_credit.md). Diagnose auf RF2000-X44,
X44-Programme je Bauweg gleich in [#3001 und #3002 sowie #1437
und #1438](deposition.md). Keine Freigabe mit den fehlerhaften
CI-Läufen. Vorhalt aktiv, 20 ms, festes I von 36 bis 40,
X 152,38 und E 280 Schritte/mm. Positive E-Anforderung, keine
Rückzüge in diesen drei Profilen. Die X-Richtung darf wechseln.
Der separate [Test beliebiger Vorzeichen](mixed_prefix.md) behält
seinen eigenen Geltungsbereich.

## Eingänge und Ergebnis

[Prüfer](lines.py) mit absoluten binary32-Feldern, X und E ohne
zusätzlichen Koordinatenrest oder Wobble, vollständige Linien,
Start bei q = h = 0. Die Wiederholung meint die gleichen Differenzen,
Faktorenbereiche und Geometrien mit fortgesetztem Rundungsrest.
Eine Rückfahrt, veränderte Absolutwerte oder ein Reset sind eigene
Eingaben. In jeder Familie bleiben X primär und alle X-Flanken
ausführbar. Die [Kurzfolge](../../solo_booking.md) beginnt mit
1.402 X rückwärts. Bei der [gemischten Folge](../../solo_block_geometry.md)
wechseln Strecken von 0,2 und 0,05 mm in Blöcken nach dem Vorlauf.
Die [lange Fahrt](../../joint/solo_speed_pair.md) ist eine einzige Linie.

| Familie | X gesamt | Q16 bis | h bis | q höchstens | Slots bis zur nächsten Buchung oder zum Ende |
|---|---:|---:|---:|---:|---:|
| 80 mm | 12.191 | 289 | 138 | 7 | 139 |
| 256 kurz | 9.174 | 458 | 219 | 7 | 1.463 |
| 256 gemischt | 6.392 | 491 | 235 | 8 | 151 |

Die Tabelle betrachtet jede Familie bis zum Ende eines einzelnen
Blocks. Bei Wiederholung der kurzen Folge sind bis zur nächsten
Buchung bis zu 1.464 Slots anzusetzen. Bei beliebigem Familienwechsel
zählen die gemeinsamen Grenzen acht für q und 1.572 Slots.

Die Zahlen verwenden die [allgemeine Geschwindigkeitsgrenze](https://github.com/Nibbels/Repetier-Firmware/blob/1f6acee1620b7bbcfa29eea233b76f39011e60a2/Repetier/StepExecutor.cpp#L642-L667)
31.250 und aufgerundetes Produkt auch beim Abbau. Bei einer
bestätigten niedrigeren Geschwindigkeitsgrenze V genügt für h
der aufgerundete Wert V × Q16 / 65.536. Auf 80 mm bei F5880,
M220 = 100 %, V = 14.939 und maximalem Fluss sind das 66.
Bei positiver Buchung ist q = p − h stets mindestens −max(h),
denn der Dienst kann q nur bis −h abbauen. Die obere Grenze acht
bezieht sich auf q. Die positive Vorverlagerung der Motorausgabe
kann bis zum Vorhaltdeckel gehen. Über alle Familien liegt p
folglich zwischen −235 und +243. Daraus folgt kein zulässiger
mechanischer Fehler.

## Durchgehende Rundung

Der Probenwert w ist die ungerundete Schrittanforderung einer
Linie aus der binary32-Differenz der E-Ziele, multipliziert mit
dem in binary32 berechneten Fluss und 280. Die Multiplikationen
sind monoton für die positiven Eingaben. M221 und DigitFlow
30 bis 100 % dürfen pro Linie andere Werte annehmen. Die obere
Anforderung w⁺ entsteht bei Faktor drei. Die Untergrenze verwendet
0,33 mal (0,30 − 2⁻²⁴), jeweils in binary32. Für den Q16-Faktor
gilt die höhere Schranke aus der ganzen Schrittzahl als Nenner
und der [Sonderprojektion](https://github.com/Nibbels/Repetier-Firmware/blob/1f6acee1620b7bbcfa29eea233b76f39011e60a2/Repetier/MotionPlanner.cpp#L397-L430)
mit höchstens einem angeforderten E-Schritt im Zähler.

Die [Rundung](https://github.com/Nibbels/Repetier-Firmware/blob/1f6acee1620b7bbcfa29eea233b76f39011e60a2/Repetier/ExtrusionPlanner.h#L22-L47)
ergibt für die gebuchte Zahl e und den Rest r

    e + r_neu − r_alt = w + δ,       |δ| ≤ 2⁻²¹.

Bei diesen Eingaben ist die gerundete ganze Zahl exakt darstellbar.
Die erste Differenz zum nächsten Integer ist exakt, der kleine
Summenrest vor der Normalisierung betragsmäßig höchstens eins.
Die Reserve umfasst die Addition und die Korrektur um eins.
Die Differenz der beiden äußeren Reste kostet über **ein ganzes
Fenster** weniger als einen Schritt. Insbesondere kostet eine
Linie ohne Grundbuchung höchstens einen Schritt für w + δ.
Die bisherige Abschätzung mit unabhängigem Anfangsrest für jede
Linie kann z. B. auf einer Siebenerlinie drei Buchungen erlauben.
Sie dürfen nicht unbegrenzt aufeinanderfolgen.

## Prüfung aller Buchungsfenster

Anteil ρ ≤ 419.431 / 2²³ auf positiven XY-Buchungen. Je Folgedienst
werden B = 2.908, für den ersten F = 8.940 angerechnete Takte
angesetzt. Je X-Schritt auf einer E-Linie werden H = 1.048
angerechnet, je Buchung zusätzlich c = 55. Für eine Linie ohne
Buchung sind es H₀ = 920 pro X-Schritt. Jede Linie verliert 54
am Ende. Es sei A = B(1+ρ) − c mit dem größten zulässigen ρ.

Für die Summe über aufeinanderfolgende vollständige Linien
begrenzt die Summe der folgenden Werte zuzüglich **einmal A**
den Überschuss aus benötigtem Dienst und angerechneter Arbeit.

    d = max(A(w⁺ + 2⁻²¹) − H N + 54, A − H₀ N + 54)

Der zweite Ausdruck benutzt die Restsumme der E-freien Linie.
Mit D anfangs null wird D = max(0, D + d) berechnet. Dmax genügt
als Grenze der Summe über jede zusammenhängende Teilfolge. Für
80 mm, kurz und gemischt liefern alle Teilfenster jeweils höchstens
0, 195 und 719. Der erste Beitrag jedes Blocks ist kleiner als
−719. Damit besteht die gemeinsame Schranke auch bei beliebigen
Übergängen. Der Prüfer zählt zusätzlich alle zyklischen Teilfolgen.

Für angeschnittene Linien gilt das [Argument über Anfang und
Ende](mixed_prefix.md). Der erste Suffix mit k Buchungen enthält
mindestens kN/e Slots. Im Präfix oder einem inneren Stück bis vor
die letzte Buchung liegen mindestens (k−1)N/e − 1 Slots.
Ein positiver Überschuss der Randlinie wird durch Einschließen
der ganzen Linie begrenzt, ein negativer durch Weglassen. Die
so ausgewählten Linien bleiben zusammenhängend. Zum vollständigen
Fenster kommen höchstens A + H für das Präfix, c für die letzte
Buchung sowie H + c für den ersten nur teilweise nutzbaren Slot.
Für das erste Suffix wird der Endabzug 54 nochmals als Randreserve
gezählt. Sein Überschuss beträgt höchstens k(A − H N/e) + 54,
also höchstens max(0, e A − H N + 54) + 54.
Mit der [gerichteten Dienstrechnung](density.md#schranken-über-alle-buchungsfenster)
ergibt sich einschließlich Rundung und ECMP-Rest

    q ≤ 1 + ⌈(Dmax + 2 A + 2 H + 2 c + 54 + F) / B⌉.

Die Anwendung ist induktiv. Sie reicht bis zu einer angenommenen
ersten abgewiesenen Buchung. Die angegebene Bilanz lässt die zwei
erforderlichen Reserveplätze frei und schließt daher eine solche
erste Ablehnung wegen E aus. Die Rechnung setzt weder einen festen
Rhythmus des Senders noch einen ungestörten Zeitanker voraus.

## Frist bei weiterem Bedarf und bei M400

Unter den zusätzlichen Zeitbedingungen F_real ≤ 19.585 und
B_real ≤ 6.922 ab ausführbarem Bedarf reichen 68.039 Takte für
acht Pulse. Das sichert die Deckung bei passender Richtung
oder mindestens zwei fehlenden Schritten. Ohne diese Bedingung
bleibt höchstens ein Schritt ungedeckt. Dafür genügen nach der
nächsten positiven Buchung weitere 19.585 Takte. Ist eine Summe
bereits gedeckt, kann sie bei positivem Nachschub und h ≥ 0 nicht
erneut unterschritten werden.

Zur Abstandsrechnung zählt der Suffix der gerade buchenden Linie
mit höchstens ⌈N/max(1,⌊w⁻ − 2⁻²¹⌋)⌉ Slots. Der Prüfer summiert
die anschließenden ganzen Linien nur solange deren angeforderte
Mindestmenge zusammen unter einem Schritt bleibt. Spätestens die
nächste Linie mit Buchungen bucht im ersten Slot. An Übergängen
zwischen den drei Familien genügt die Prüfung aller neun Paare,
da jede einzelne vollständige Familie schon mehr als 72 ungerundete
Schritte anfordert. Damit genügen insgesamt **1.572 Slots**,
einschließlich der langen ersten X-Rückfahrt im kurzen Profil.
Für eine feste Frist sind wie bei [V1](v1_flow.md) zusätzlich
die Zeiten je Slot, Nachschub und Neubeginn zu begrenzen. Ein
Ende ohne weitere Buchung erfordert die [Entleerung](drain_rounds.md).

Bei h = 0 ohne neue Buchung und mit durchgehendem drain ab Eintritt
reichen über alle drei Familien 18.530 + 234 × 6.922 = 1.638.278
CPU-Takte bis zum letzten Puls. Dieser bewusst weite Wert verwendet
den gesamten Vorhaltdeckel vor der Freigabe. Er ist keine gemessene
Wartezeit und setzt keine Frist für die Rückkehr aus M400.

Ab `research/task0032-ports` das Modul `parallel.b.lines` mit aktiven
Assertions und den [Eingaben von deposition](deposition.md) ausführen.
Je Bild 39 echte Planeraufrufe an den Randwerten, außerdem für alle
513 Linien die Geometrie, die stückweise Fensterrechnung und je
Familie sechs expandierte Buchungsfolgen mit verschiedenen Faktoren
und Eingangsresten. Die freie Variation innerhalb der Bereiche
folgt aus der Rechnung. Die Proben allein erfassen sie nicht.
