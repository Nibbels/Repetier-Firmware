# H1 · Unterbrochene Entleerung im laufenden M400

Stand 02.01.2027, RF2000-X44 Solo, 64cd6eef. Beim letzten
XY-Schritt kann nach dem Freigeben des Vorhalts noch ein
E-Gegenschritt ausstehen. Kommt eine Z-Korrektur hinzu,
unterscheidet sich die Wirkung des Widerrufs je nachdem,
ob der Timer die neue Richtung bereits gesetzt hat.

## Zusammenspiel der beiden Dienste

[Der kombinierte Hosttest](reloc_lower_resume.py) verwendet die
[Fixture für die Folgefahrt](reloc_lower_follow.md), diesmal mit
den tatsächlichen Timerfunktionen aus HAL.cpp anstelle der
einfachen Aktivierung. Der letzte XY-Schritt bucht vorwärts,
dazu kommt ein vorgegebener Schritt Vorhalt. Der E-Dienst
führt beides aus. Beim Eintritt in M400 ist Z ausgeglichen,
p = 0 und h = 1. Das erste drain gibt den Vorhalt frei,
p wird −1. Die periodische Bedienung veröffentlicht im ersten
Besuch eine veränderte Endhöhe und verarbeitet danach ein
tieferes Minimum. Eine weitere Veröffentlichung übernimmt den
gelöschten SenseOffset.

| Eingesetzter Zeitpunkt der ersten Z-Änderung | Fälle | Beobachtete Fortsetzung |
|---|---:|---|
| Vor DIR | 960 | Der nächste nicht freigegebene Vergleich schaltet ab. Die Entleerung wird nach dem Z-Ausgleich erneut scharf. |
| Nach DIR, vor E-Flanke | 480 | Der Schritt hat schon die richtige Richtung und wird trotz Widerruf ausgegeben. |
| Nach E-Flanke | 480 | Nur die Nachlaufzeit bleibt. Kein zusätzlicher Impuls. |

In 480 der ersten 960 Fälle liegt die zweite Veröffentlichung
erneut zwischen Freigabe und DIR. Auch nach zwei Widerrufen
erreicht die Schleife die richtige Richtung und gibt genau einen
Rückpuls aus. In allen 1.920 Fällen stimmen E-Netto, Z-Motorzähler,
gezählte Z-Pulse und Endziel überein. Kein offener Saldo am
Ausgang, kein zusätzlicher Puls nach dem letzten Abklingen.
Bis zu 721 vorgegebene Besuche. Drei Gegenproben erkennen einen
fehlenden Widerruf, eine unterlassene Wiederfreigabe und eine
falsche Rückbuchung.

## Reichweite

Fünf feste Timerintervalle von 36 bis 40, alte OCR-Abstände
0, 1, 2 bei ausgeschaltetem Timer oder noch aktiver Nachlauf,
13, 25, 100, 180 µm, vorgegebener Meshwechsel von null auf
−8 oder +9, Z-Gelegenheit bei jedem oder jedem dritten Besuch.
Bei aktivem Nachlauf ist die alte OCR-Vorgabe für die erneute
Freigabe ohne Einfluss. Die IRQ-Reihenfolge, die Meshwerte,
der Vorhalt und die Dienstgelegenheiten sind Testeingaben.
Register, Pins und IRQ-Sperre sind modelliert. Die Prüffälle
belegen das Verhalten der Funktionen bei diesen Reihenfolgen.
Ob der AVR eine weitere Warteprüfung noch vor DIR erreicht,
hängt von seinen tatsächlichen Befehlszeiten ab.
[Die Auswertung auf beiden Bildern](reloc_lower_dir.md) trennt
den erneuten Start von einer noch offenen Nachlaufzeit.

Bei bereits wartendem M400, endgültig stabilem Ziel, leerer
Queue und ausbleibendem Schutzablauf gelten unter den
[Restarbeitsbedingungen](reloc_drain_bound.md) nach dem letzten
Z-Puls bis zu 6.400.512 Takte bis zum erneuten Besuch und ab
drain bis zu 18.530 für den noch offenen Puls. Ohne M400 oder
wirksame Folgebuchung gibt es daraus keine Freigabefrist.
Die Statusabfrage des Hosts allein reicht dafür nicht.

## Wiederholung

Wie beim Folgetest mit C++11, UBSan und aktiven Assertions.
Die beiden X44-Archivpaare, die 20 Quelldateien der Restprüfung
sowie MachineInactivity.h und PhysicalEClock.h werden abgeglichen.

    python3 -B parallel/a/reloc_lower_resume.py "$FW" 3006.zip 1442.zip 3007.zip 1443.zip

SHA-256 der Standardausgabe
`52cdc04f0ca5f4df14d591f5c0ea0143df1f79a99ddd1adf4670823344817096`.
