# Vor dem ersten neuen V1-G1 · Das stehende Ende

**Für A und D** reicht unter den folgenden Bedingungen der erste
Anfahrabstand von 47.338 Takten für alle alten Pulse einschließlich
der leeren Folgebedienung. Am stehenden Abschluss selbst sind mehrere
Zustände möglich. Neben dem einzelnen Rückschritt bei passender DIR
kommt ein **Doppelauftrag bei falscher DIR** vor. Der alleinige
Schluss aus leerer Queue auf die E-Uhr wäre unzulässig.

## Geometrie und Rechnung

RF2000-X44, Arduino #3000 und Native #1436, 16 MHz. Wie bei den
[vier Wiederanläufen](restart.md) bildet N59 sowohl pause als auch
aligned ab. Untersucht wird jeweils der vorherige XY-G1. Er **endet
stehend** mit Ausstiegsenergie null. Zeitnull ist der Abschluss
seiner Vorhaltfreigabe auf null, vor dem nächsten möglichen COMPA.
Der Zeitpunkt der Queue-Entnahme ist davon zu unterscheiden.

| Nächster G1 | Vorgängerachse | N | Grundschritte | Q16 | d nach letzter Buchung | d mit gefordertem h ≥ 2 | Erforderliche Rate |
|---|---|---:|---:|---:|---:|---|---:|
| N59 | +X | 80 | 4 | 71 | 19 | 15 bis 8 | 1.847 |
| N56 | −X | 80 | 4 | 71 | 19 | 15 bis 8 | 1.847 |
| N48 | +Y | 62 | 5 | 92 | 12 | 10 bis 5 | 1.425 |

Es gelten die [Dienst- und Ankerbedingungen](density.md) bei I = 36
bis 40 einschließlich der angerechneten Timer1-Arbeit. Positive
Grundbuchungen mit automatischer ECMP, normalisierter Rest,
kein Besitzerwechsel, keine Störung. Vom Start mit q = h = 0 an
mindestens zwölf Primärschritte je Grundbuchung auf jeder produktiven
Linie, Vorhalt h höchstens 21. Alternativ genügt am Beginn des
Schlussabschnitts und bis zur letzten Buchung −21 ≤ q ≤ 5, mit
q = offener Auftrag p minus h. Die Untergrenze folgt bei rein positiver
Buchung aus dem maximalen Vorhalt. Die Obergrenze liefert die
[Fensterrechnung](density.py) bei 12 × 801 angerechneten Takten
pro Abstand, einmaligem Abzug eines angeschnittenen Slots und ECMP
bis 419.431 Einheiten von 2⁻²³.

d ist die Zahl der noch ausstehenden Achsschritte nach einer Flanke.
Die reguläre Schlussrampe hat G = 457.140 Energieänderung pro Schritt.
Damit ist v(d) = ⌊√(G d)⌋ die obere Rate. Für die Mindestraten in
der Tabelle genügt eine effektive Zielrate nach Skalierung von
mindestens diesem Wert ab d = 23 bei X bzw. 15 bei Y bis zum Schluss.
Wie in der [Rampenrechnung](../../advance/tail.md) erreicht die
Energie selbst aus null nach acht bzw. fünf Schritten mindestens
das kleinere aus Zielquadrat und d G. Bis d = 1 bleibt diese untere
Hülle erforderlich. Flache Profile und abgebrochene Segmente sind
ausgenommen.

## Eingrenzung bis zur vorletzten Flanke

Für die Zeit von d nach d−1 zählen mindestens aufgerundet
32.000.000 / (v(d) + v(d−1)) CPU-Takte. Beginnt das betrachtete
Intervall erst mit einer Vorhaltänderung, entfällt der ganze erste
Abstand. Ein Puls genau an der rechten Grenze zählt noch nicht.
F = 19.585 bis zur ersten bedienbaren Flanke, B ≤ 6.922 für die
nächste, jeweils bei durchgehend ausführbarer Richtung.

1. Ab der Vorhaltänderung bei d = 19 gilt h ≤ 5. Ab d = 4 gilt
   h ≤ 2. War q bereits irgendwann zwischen diesen Änderungen
   mindestens −6, kann es bis d = 4 nicht mehr darunter sinken.
   Bis zur Flanke bei d = 1 reichen 34.653 > F + 2B für drei
   Rückpulse, falls q noch durchgehend höchstens −4 bleibt.
   Andernfalls gilt danach schon q ≥ −3. Blieb q durchgehend unter
   −6 bis d = 4 und anschließend unter −3, wären im ganzen Abschnitt
   mindestens zwei Rückschritte ausführbar. In 153.510 > F + 19B
   Takten würden mindestens 20 Pulse ausgehend von q ≥ −21 dieser
   Annahme widersprechen. Positive Buchungen helfen in beiden Fällen.
2. Von d = 15 bzw. 10 bis unmittelbar vor der Aktualisierung bei
   d = 7 bzw. 4 gilt h ≥ 2. Ohne weitere Buchung kann q nach
   Erreichen von −2 währenddessen nicht mehr darüber steigen.
   Solange q ≥ −1 bleibt, ist die Vorwärtsrichtung ausführbar,
   außer bei q = −1, h = 2, DIR rückwärts. In diesem Fall bleibt
   sie gesperrt. Der ganzzahlige Vorhalt kann nach dem ersten
   Prüfpunkt drei nicht mehr erreichen. Unbekannte DIR scheidet
   bei negativem q wegen bereits ausgegebener Vorwärtspulse aus.
3. Ist q beim ersten dieser Prüfpunkte noch mindestens zwei, läuft
   der Vorwärtsbedarf seit der letzten Buchung. Ab deren Achsflanke
   bleiben bei X 81.102 und bei Y 69.315 Takte. Für sieben Pulse
   aus q ≤ 5 reichen F + 6B = 61.117. Sonst gilt q ≤ 1 und ab
   der Veröffentlichung bleiben 51.880 bzw. 47.346 Takte für
   höchstens drei notwendige Pulse. Am Schnitt gilt also q ≤ −2
   oder q = −1 mit DIR rückwärts.
4. Ab dem Schnitt ist der ganzzahlige Zielvorhalt höchstens eins,
   bis d = 2 noch genau eins und bei d = 1 null mit positivem
   Bruchteil. Aufrunden erfordert altes h über dem ganzzahligen
   Anteil und p ≤ 0. Bei q = −1 und altem h = 2 ist p positiv,
   daher fällt h auf eins. Bei h = 2 kann ein Rückpuls q höchstens
   auf −2 heben. Die Vorwärtsrichtung kann bei q = −1 und DIR
   rückwärts nicht neu gewählt werden. Somit steht bei d = 2
   für q = −1 zwingend h = 1. Bei der Veröffentlichung d = 1
   wird für alle übrigen Zustände ebenfalls h = 1 erreicht.
   Der [Prüfer](restart_tail.py) kontrolliert die Richtungswechsel
   und alle möglichen Pulsfolgen ab dem Schnitt zusätzlich diskret.

## Was bis zum neuen Auftrag übrig bleibt

Ohne weitere Verzögerungsannahme ergeben sich direkt vor der
Freigabe auf h = 0 die Paare (q, DIR) aus (−3, ±), (−2, ±),
(−1, rückwärts). Das ist eine Obermenge. **Kein gehaltener
Gegenschritt nach Freigabe.** Alle alten Schritte sind entweder
sofort oder nach DIR ausführbar. Nach F + 2B ≤ 33.429 Takten sind
die Pulse, nach F + 3B ≤ 40.351 auch der leere Folgedienst erledigt.
Bei anschließendem regulärem Neustart aus Ruhe, ohne Zwischenauftrag
und ohne Uhrreset bleiben somit wenigstens 6.987 Takte bis zur
[ersten neuen Grundbuchung](restart.md). Dies betrifft die Trennung
der beiden E-Aufträge. Ein RX-Byte **während** des alten Nachlaufs
ist damit nicht bewertet.

Liegen von der vorletzten Achsflanke bis zur Veröffentlichung bei
d = 1 höchstens 20.830 Takte, bleiben von 47.338 mehr als F + B.
Dann reichen zwei Pulse, um bei h = 1 jeden ausführbaren Rückstand
zu bedienen. Genau zwei Fälle bleiben für die Freigabe auf null.

| Bei d = 1 nach Bedienung | Bei Freigabe p, h, DIR | Nächster Bedarf |
|---|---|---|
| q = −2, einzeln gehalten | −2, 0, vorwärts | DIR, zwei Rückpulse |
| q = −1, ausgeglichen | −1, 0, rückwärts | ein Rückpuls |

Die 20.830 Takte sind eine hinreichende **Anforderung** an die
gekoppelte Zeitrechnung. Ein alter Wartewert ist gegebenenfalls
zusätzlich innerhalb von F zu berücksichtigen. Keine Gleichsetzung
mit der Laufzeit eines anderen Builds.

## Verknüpfte Gegenproben

Das Modul `parallel.b.restart_tail` erwartet die [drei Eingaben
von restart](restart.md). Je Originalbild und Vorgänger werden
zwei leere Planer mit passenden logischen Koordinaten und übertragenem
E-Rundungsrest vorbereitet. Bei zunächst einem verbleibenden
Entspannungstick entstehen 2.212 bzw. 1.607 Schritte/s vMax. Bei
abgelaufener Entspannung mit vier Aufwärmeinträgen sind es 6.947
bzw. 5.619. Beide Gruppen durchlaufen die echte Planung, alle
Achsflanken und den Folgebefehl. Die erste Gruppe liefert jeweils
die erste Tabellenzeile, die zweite Gruppe die zweite. Bei Freigabe
ist in diesen sechs Fällen COMPA an und das Restwort null. Nach
der E-Bedienung erreicht der Folgebefehl ohne ECMP-Übertrag erst
p = 1, h = 0, dann p = 2, h = 1 im zweiten inneren Schritt.

Hier wird COMPA nach jeder Bewegungsausführung seriell bis zur
Abschaltung bedient. Die Probe ändert die Vorgeschichte und bildet
keine bestimmte frühere Byteankunft nach. Insbesondere belegt sie
keinen zweiten Puls in den [vier bisherigen Zeitspuren](../../joint/solo_restart_idle.md).
Für einen fortlaufenden Anschluss ohne Stillstand gelten diese
Schlussgrenzen nicht.
