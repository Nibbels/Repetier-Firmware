# H1 · Laufender E-Nachlauf in M400 bis zur nächsten Sperre

RF2000-X44 Solo, 02.01.2027, 64cd6eef. **Bei tatsächlichem
Mesh-Zugriff im regulären Z-Dienst ist die Richtungswahl vor
dem nächsten Widerruf gesichert.** Das gilt auch für das
laufende Vergleichsziel aus dem letzten positiven Puls.
Die spätere Flanke und die Rückkehr aus M400 haben eigene Fristen.

## Wann gilt das?

Wie beim [ersten Vergleich](reloc_lower_dir.md) gelten intakte
Freigaben, der reguläre Timer1-Eingang und die sieben betrachteten
Interruptquellen. Leere Queue, Z beim ersten Eintritt ausgeglichen,
vorwärts gerichteter Motor, p = 0, h = 1. Der letzte positive Puls
hat I = 36 bis 40 und lässt OCIE0A aktiv, ohne weiteres Stück in
cooldownRemaining. Keine neue E-Buchung, Pause, Störung, äußere
Übernahme oder verschachtelte Wartefunktion. Der reguläre
Processing-Durchlauf nimmt den CMP-Tick und veröffentlicht das
aktive Ziel. Der Vergleich bleibt bis zur Bedienung freigegeben.

Im [Funktionstest](reloc_lower_resume.md) wird die Form bei
unveränderter Nominalposition eingesetzt. Am Gerät folgt die
Form aus Mesh und Koordinaten. Die Rechnung prüft die zeitliche
Voraussetzung für diese Reihenfolge, sie behauptet keine solche
Formänderung bei festem XY. Beide echten Aufrufstellen von
shapeCorrectionAt werden einzeln berücksichtigt. Bei 0 ≤ Z unter
dem Ausblendende und verfügbarem Mesh wird 0xee68 durchlaufen.
0xed96 gehört zur Überquerung des Ausblendendes und kann auch
nur die Extrusionskorrektur beeinflussen.

## Untergrenze am verknüpften Programm

Der [Prüfer](reloc_lower_warm.py) beginnt unmittelbar **nach**
der TCNT0-Probe 0x2b2f8. Die Flanke bei 0x2b2bc und die
Pulsbreite bleiben unberechnet. Das Ziel liegt I + 1 Zählerschritte
voraus. Das Flag erscheint spätestens nach (I + 2) × 64 Takten.
Selbst der späteste Fall liegt bei 2.688.

Die vorherige E-Bedienung muss vor dem ersten CLI bei 0x114a8
zurückkehren. Die Z-Prüfung übernimmt das gesperrte SREG, bei
gleichen Z-Werten gibt es keinen Richtungsaufruf. Bis zum
Verlassen von drain bleibt der Vergleich aktiv. Mit h = 0
steht der Saldo auf −1 und draining ist gesetzt.

| Teilstrecke | Mindestens CPU-Takte |
|---|---:|
| Nach der Probe bis einschließlich RETI | 47 |
| Erstes CLI bis einschließlich Rückkehr aus drain | 126 |
| Rückkehr bis zum Dienstaufruf einschließlich CALL | 55 |
| Dienstanfang bis einschließlich CALL der Z-Berechnung | 332 |
| Z-Berechnung mit 0xee68 oder 0xed96 | 1.606 oder 1.599 |
| Rest des Dienstes ab 0x11394 bis einschließlich Rückkehr | 584 |
| Rücksprung und erste Abfrage bis vor CALL bei 0x1149c | 6 |
| **Summe** | **2.756 oder 2.749** |

Pro Teilstrecke zählt der kürzeste Weg mit AVR-Kosten einschließlich
der Breite übersprungener Befehle. Nur aufgelistete direkte Aufrufe
erhalten eine eigene Untergrenze für den Rumpf. Alle anderen Rümpfe
und die zusätzliche Interruptarbeit dürfen null dauern. Die Kosten
beider getrennt gerechneter Rümpfe sind im Aufrufer ausgenommen.
Eine Achsensuche kostet mindestens 265, ein Tiefenwert 133 und
der gesamte Mesh-Aufruf mit zwei Suchen und drei Tiefenwerten
mindestens 1.150 Takte. Unvereinbare kürzeste Teilwege dürfen
die Untergrenze verkleinern.

Ab 0x1149c stehen noch CALL und mehrere offene Befehle in
commandsBlocked vor dem nächsten CLI bei 0x114a8. Selbst bei
einer vorgeschriebenen ersten Fortsetzung nach RETI bleibt eine
offene Auswahlgrenze. Das Flag ist dann schon seit mindestens
61 Takten fällig oder COMPA war bereits dran. Der reguläre
Timer1 maskiert sich und öffnet für COMPA. Wie bei der
[DIR-Prüfung](reloc_lower_dir.md) ist die Richtungswahl damit
früher als die Sperre bei 0x114ce.

## Grenze ohne Formabfrage

Über alle aktiv veröffentlichenden Z-Pfade bleiben mindestens
251 Takte für die Berechnung und 1.401 insgesamt. Mit zusätzlich
mindestens 1.288 Takten zwischen dem früheren RETI und dem ersten
CLI reicht auch diese Untergrenze. Allgemein genügt ein zusätzlicher
Abstand von mindestens (I + 2) × 64 + 1 − 1.401 Takten.
Ein kürzerer Abstand allein belegt keinen Widerruf. Bei konstantem
Offset und unverändertem flachem Ersatzwert entsteht aus einem
bereits ausgeglichenen Ziel keine neue Differenz. Ein vorher
geänderter Offset und ein noch nicht veröffentlichtes Ziel
sind gesondert zu prüfen.

Für die verbliebenen 240 vorgegebenen Varianten mit einem
Widerruf vor DIR entfällt die Reihenfolge somit bei tatsächlich
gelesener Form. Sie sind kein Nachweis für die Häufigkeit eines
kurzen Wegs ohne Formabfrage.

## Wiederholung

Wie bei [DIR](reloc_lower_dir.md) auf beiden X44-Programmen.
20 negative Kontrollen einschließlich eines verkürzten Epilogs,
entfernter Formabfragen und eines geöffneten Sperrbereichs.

    python3 -B parallel/a/reloc_lower_warm.py "$FW" "$OBJDUMP" 3006.zip 1442.zip 3007.zip 1443.zip
