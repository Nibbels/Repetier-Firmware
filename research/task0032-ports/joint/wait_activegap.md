# X44 · Vom vorigen TX bis zum Folge-Timer1 bei aktiver X-Fahrt

**Bei wiederholtem TX kann der vorherige Extruderdienst die
A-Frist belegen.** Hat COMPB seit dem vorigen TX die Heizprobe
synchronisiert, reicht die Frist sogar bei sofortigem erneutem
Timer1. Fehlt diese Synchronisierung, bleibt unter den neun späten
Sensor- und Heizpaaren nur `0xe802 × 0xe438` offen. Dort genügt bei
fortgesetzter Fahrt und TX bis 84 eine Timer1-Frist von **1.102 Takten**.

## Welcher Vorgänger erfasst ist

Zusätzlich zur [inneren X-Flanke](wait_activepath.md) gelten die
[Bedingungen für den wiederholten TX](later.md#betriebsbedingungen).
P bezeichnet die unmittelbar vorherige TX-Auswahl im selben
Timer1, T die untersuchte Auswahl bei `0xe802` oder `0xe8f6`.
P hat UDR0 beschrieben. Das nächste Angebot ist spätestens 640
Takte nach Schreibende sichtbar. RX hat an beiden TX-Auswahlen
keinen älteren Rückstand. Das Zielbyte endet während T. Die E-Uhr
bleibt ab P autonom mit I = 36 ohne verkürzten Rest, Reset oder
Neufreigabe. Kein zwischenzeitlicher Timer3-Fehlerdienst.

**Die letzte COMPA-Auswahl (A) liegt nach P und an einer der
letzten 24 Öffnungen vor T.** Ein voller Warteabschnitt, eine
Richtungswahl oder ein Puls ist zugelassen. Die Reihenfolge von
A und COMPB (B) bleibt offen. Der nächste Timer1 trifft weiterhin
denselben aktiven Queue-Platz unter den Bedingungen des regulären
Eintritts. Eine positive oder verschwindende Restzeit ist zulässig.

Der [Prüfer](wait_activegap.py) verknüpft zwei verschiedene Ausschnitte
des Timer1-Graphen auf allen vier Bildern.

* Für die gesamte Zeit von P bis T wiederholt er die
  [Rückwärtsrechnung](later.py) ab der oberen Grenze 58.785.
  Die aufeinanderfolgenden Grenzen bei `0xe802` betragen 28.824,
  15.321, 8.005, 3.679, 2.529, 2.212 und 2.129. Bei `0xe8f6`
  genügen ebenfalls 2.129. Bis zum Ende des Ziel-TX ist damit
  für höchstens drei frühere RX seit P Platz.
* Für die Zeit nach A prüft er nur echte Vorgänger nach dem X-SBI
  des inneren Schritts. Die letzten 24 Befehle vor beiden Stellen
  lassen durchgehend Interrupts zu und kosten höchstens **42 eigene
  Takte**. Sie können E nicht neu scharfstellen. Der 25. Vorgänger
  bei `0xe802` erhöht die Grenze auf 44.

## Abstände ab T

Das nächste A kann frühestens 2.321 Takte nach Ende des letzten
[A-RETI](../advance/spacing.md) anstehen. Der Prüfer zieht 42 eigene
Takte, bis zu 3 × 82 Takte für RX und die übrigen Timer0-Dienste ab.
Beim [gemeinsamen Raster](../solo_tx_grid.md) kann ein Überlauf nur
in der ersten PWM-Gruppe mit B auftreten. Deren 739 + 87 passen
in die 850 des teuersten einzelnen B. Ohne Synchronisierung passen
auch 584 + 87 in die 695. Ohne B kann kein Überlauf seit P bedient
worden sein. Dessen B-Flag wäre schon vor dem Ende des Überlaufdienstes
sichtbar und müsste vor TX gewinnen.

| Seit P | B und Überlauf bis | Alter seit A-RETI bis | Nächstes A ab | Nächstes B und Überlauf ab |
|---|---:|---:|---:|---:|
| B mit Synchronisierung | 850 | 1.138 | 1.183 | 1.904 |
| B ohne Synchronisierung | 695 | 983 | 1.338 | 1.904 |
| Ohne B | 0 | 288 | 2.033 | 1.532 |

Bei P war kein B anhängig. Ein B danach setzt das nächste B-Flag
frühestens bei 4.097 − 2.129 = 1.968 ab T. Der Überlauf kann
64 Takte früher liegen. Von den 10.196 gemeinsamen Phasen erfüllen
8.516 die notwendige Bedingung, dass ein B-Flag in dieses Zeitfenster
nach P passen kann. Das belegt keine tatsächliche B-Auswahl.
Die [Tests](wait_activegap_test.py) stellen die zugehörigen
Ereigniszeiten unabhängig auf.

## Warum der Folgeaufruf die Lesung nicht verdrängt

Bei `0xe8f6` gewinnt RX1 bereits an der CLI zwei eigene Takte
nach TX, weil A dann noch nicht fällig ist. Bei `0xe802` verbleiben
höchstens 501 eigene Takte bis RETI. Der nächste reguläre Timer1
braucht bis zu seinen ersten vier Auswahlen höchstens 204, 205, 206
und **409** Takte. Für diese vierte Auswahl ist der weiter aktive
Platz wichtig. Die zusätzliche A-Öffnung an `0xe7ba` bleibt ungenutzt.
Bis dorthin können weder eine Buchung noch eine erneute E-Freigabe
dazwischenkommen.

Hat B seit P synchronisiert, folgt unter den Bedingungen der
[gemeinsamen Timer3-Uhr](../solo_tx_heat_shared.md) für die Freigabe
das Öffnungsprofil 392, 394, 396, 398. Während der unterbrochene
Vordergrund wartet, kann er keine neue Freigabe veröffentlichen.
Zwischen der früheren freien TOV3-Probe und der aktuellen Auswertung
ist für keinen zweiten Überlauf mit fortbestehender Freigabe Platz.
Auch 2.129 + 1.920 + 1.567 + 691 bleiben unter 8.192 Takten.

Selbst bei unmittelbarer Wiederaufnahme durch einen neuen Timer1
gewinnt RX1 spätestens bei 84 + 501 + 392 + 204 = **1.181** vor
dem nächsten A bei 1.183. Die Lesung erfolgt spätestens bei 1.214.
Ein späteres A darf die zweite oder dritte Lesung verdrängen. Die
letzte benötigte Auswahl liegt spätestens bei 1.781 vor 1.904.
RX3 endet spätestens bei 1.863 vor 1.920. Mit 44 statt 42 eigenen
Takten dürfte A bereits bei 1.181 gewinnen. Die Gegenrechnung
deckt dann den ersten Zugriff nicht mehr ab.

Ohne diese frühere Synchronisierung reicht es an `0xe802 × 0xe438`,
Timer1 bis über die erste Vordergrundöffnung hinaus fernzuhalten.
A kann dort ebenfalls noch nicht gewinnen. Alle späteren
Eintrittsstellen von Timer1 bleiben in der Rechnung erhalten.

| Betrieb | TX bis | Timer1 ab | Erste Lesung bis | Letzte Auswahl bis mit B | Ohne B |
|---|---:|---:|---:|---:|---:|
| Fortgesetzt | 84 | 1.102 | 1.134 | 1.704 | 1.472 |
| Breit | 84 | 1.123 | 1.155 | 1.726 | 1.494 |
| Fortgesetzt | 74 | 1.092 | 1.124 | 1.694 | 1.462 |
| Breit | 74 | 1.113 | 1.145 | 1.715 | 1.483 |

Ein Takt weniger bei der Timer1-Frist lässt jeweils genau das
genannte Paar offen. Bei gesondert bewiesenen 392 Takten mit dem
üblichen Öffnungsprofil an dieser CLI darf der Timer1 auch ohne
vorherige Synchronisierung sofort eintreten.

## Reichweite und Nachprüfung

Die 24 Öffnungen sind eine Bedingung an die konkrete Vorgeschichte.
Bei fehlendem A, einer erstmaligen TX-Auswahl, neuer E-Freigabe
oder länger zurückliegendem A gilt dieser Schluss nicht. Ebenso
wenig folgt die Timer1-Frist aus dem Bewegungsauftrag allein.
Die [beobachteten vier Binärfahrten](wait_visits.md) erreichen
keines dieser Heizpaare mit ausgewähltem TX. Die Rechnung begrenzt
weitere Modellfälle und ändert die allgemeine Paarliste nicht.

Ab `research/task0032-ports` mit aktiven Assertions, NetworkX 3.4.2
und den [Eingaben der aktiven Fahrt](wait_activepath.md#nachprüfung)
ausführen.

```sh
python3 -B joint/wait_activegap.py "$W/source" "$W/progress.json" "$W/2995.zip" "$W/1431.zip" "$W/3000.zip" "$W/1436.zip" --cache "$W/bundle"
python3 -B -m unittest joint.wait_activegap_test joint.wait_activepath_test
```

SHA-256 der sortierten JSON-Zeile mit LF ist
`ce6ee780d6209c3baa8f1b867723a41d312e971477565b824b3aec82d1bae846`.
`conditional=True`, `prepared=True`, `firstGapOnly=True`,
`runHistory=False`, `physicalAcceptance=False`, `releaseProof=False`.
