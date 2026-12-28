# Solo X44 · Welche Gruppen passen zum PWM-Raster?

**Bei unveränderten Pfadstücken aus #2995 scheitern alle festen Gruppenbreiten von 1 bis 15 am lückenlosen 1.072er-Raster.** Selbst eine kostenlose Profilrechnung reicht dafür nicht. Bei variabler Breite und voller Profilrechnung spätestens alle zwei X braucht man für einzelne PWM-Dienste mindestens vier X pro Aufruf. Ob eine solche Gruppe alle Pflichten erfüllt, bleibt offen.

## Modell

Für die [80-mm-Gerade mit E](solo_group_long.md) bei F5880 zählen die 10.190 Abstände von X[1000] bis X[11190]. Jeder Abstand ist mindestens 1.072 Takte lang. Es gibt keinen Ausgleich durch kürzere Abstände. Ziel der Rechnung sind exakt 10.923.680 Takte. Je Timer1-Aufruf entstehen bis zu g aufeinanderfolgende X-Flanken. Ein Wechsel liegt im Abstand vom letzten X eines Aufrufs zum ersten des nächsten.

Die Rechnung behält die folgenden Stücke der verknüpften RF2000-X44-Pfade bei. Der [Prüfer](solo_cadence_joint.py) minimiert die Teilstrecken zwischen den angegebenen Maschinenstellen im Aufrufgraphen getrennt. Dadurch dürfen sogar unvereinbare Kontexte miteinander kombiniert werden. Die Auswahl der Wegpunkte ist Voraussetzung für das jeweilige Stück.

| Arbeit im X-Abstand | Mindesttakte |
|---|---:|
| Nach dem ersten X bis vor den Advance-Aufruf, einschließlich Z-Prüfung | 212 |
| Ab Öffnung in performMove vor dem nächsten X bis einschließlich STEP | 252 |
| Volle Profilrechnung mit Advance und Wiederverwendung des Intervalls | 284 |
| Bei Wechsel ab Ankeraddition bis einschließlich RETI | 140 |
| Bei Wechsel ab erneuter Auswahl über die Warteschlange bis zur Öffnung in performMove | 267 |

Vorausgesetzt sind positive X- und E-Richtung, aktive Ausgabe ohne Überlauf, freie Endschalter, gültiger X-Anker, wache Achsen, reguläre Z-Prüfung, keine Bremsung, kein Stopp und kein Wechsel des Eigentümers. Für die volle Profilrechnung gelten unveränderte Rate und Skalierung, Vorhalt 21 und nicht ganzzahliges Q16-Produkt. Jeder Abstand kostet mindestens 464 Takte, jeder Wechsel zusätzlich 407. Der komplette Profilpfad darf für diese Untergrenze entfallen. Schleifen, Wartezeiten, zusätzliche E-Buchungs- und Z-Arbeit, COMPA, Überlauf, UART und Vordergrund kosten im Modell null.

Für Timer0 gelten die [Raster- und ADC-Bedingungen](solo_steady_timer0.md) einschließlich des vorherigen Taktes am linken Schnitt. Alle 4.096 Takte wird COMPB fällig. Der Dienst ist unteilbar und kostet mindestens 232 Takte. Ein vor dem letzten X einer Gruppe fälliger, noch wartender B-Dienst muss vor dem ersten X der nächsten Gruppe erledigt sein. Vorausgesetzt ist dafür die beibehaltene erste Timer1-Öffnung mit drei offenen Befehlsgrenzen und höchstens einem dort vorgezogenen COMPA. Für neue Gruppen wäre dieser Zugang gesondert nachzuweisen. Es wird keine Öffnung vor jeder inneren X-Flanke unterstellt.

## Warum feste Breiten scheitern

Wird B **1 bis 231 Takte vor X** fällig, kann er vor X nicht mehr fertig werden. Wäre der folgende Abstand ein Wechsel, müssten dort mindestens 464 + 407 + 232 = 1.103 Takte liegen. Diese Wechselposition kostet mindestens 31 zusätzliche Takte.

Für feste Breite g liegen die nominellen Wechsel um g × 1.072 auseinander. Der Prüfer sucht die kleinste Anzahl m aufeinanderfolgender Wechsel, die für jede der 4.096 Startphasen mindestens einen Treffer im engeren Fenster von 1 bis 201 Takten vor X garantiert. Sind im Block bis dahin höchstens 30 Takte zusätzlich vergangen, bleibt der Treffer im Fenster bis 231. Andernfalls sind bereits mindestens 31 Takte verloren. Jeder disjunkte Block kostet daher mindestens 31 Takte, auch bei veränderlicher Verspätung. Das gelingt für g von 1 bis 15. Die Gegenprobe bei g = 16 lässt eine Phase ohne solche Treffer zu.

## Wie oft der volle Profilpfad entfallen oder billiger werden muss

Bei genau 1.072 Takten pro Abstand sind die genannten Wechselpositionen ausgeschlossen. Für jede Startphase setzt der Prüfer den nächsten Wechsel auf die späteste erlaubte Position innerhalb von g Abständen. Ein früherer Wechsel kann die Reichweite für den nächsten nicht vergrößern. Beide Randschnitte bleiben frei. Weil 1.072 und 4.096 durch 16 teilbar sind, kann Aufrunden der Startphase auf das 16er-Raster nur verbotene Positionen entfernen. Der Prüfer kontrolliert das für alle Restklassen und vergleicht den Algorithmus auf kleinen Fenstern mit einer vollständigen dynamischen Rechnung.

Mindestens 2.665 vollständige B-Dienste enthalten bei jeder Phase mindestens 666 vollständige Paare aufeinanderfolgender Tastenscans. Zwei ADC-Ausfälle hintereinander sind ausgeschlossen, weil 4.032 + 1.567 + 14 × 128 kleiner als 8.192 ist. Somit kosten mindestens 666 unterschiedliche Dienste je mindestens 232 + 69 + 29 = 330 Takte. Jeder braucht einen eigenen inneren Abstand. Zwei solche Dienste benötigen zusammen mit der Grundarbeit 1.124 Takte. Schon einer benötigt mit vollem Profil 1.078 Takte. Ein Wechsel mit vollem Profil benötigt allein 1.155 Takte. Damit addieren sich die beiden Anzahlen zwingend.

| g | m bei fester Breite | Mehrtakte mindestens, fest | Wechsel mindestens, variabel bei Zielzeit | Abstände mit nötiger Entlastung, variabel bei Zielzeit |
|---:|---:|---:|---:|---:|
| 2 | 23 | 6.851 | 5.333 | 5.999 |
| 3 | 65 | 1.612 | 3.423 | 4.089 |
| 4 | 22 | 3.565 | 2.666 | 3.332 |
| 5 | 55 | 1.147 | 2.069 | 2.735 |
| 6 | 93 | 558 | 1.711 | 2.377 |
| 7 | 101 | 434 | 1.459 | 2.125 |
| 8 | 32 | 1.209 | 1.293 | 1.959 |

Darf höchstens ein Abstand in Folge ohne volle Rechnung bleiben, braucht der innere Abstand mit schwerem Dienst **auf beiden Seiten** je einen vollen Profilabstand vor der nächsten Gruppengrenze. Das verlangt vier X. Bei g = 4 kann jede Gruppe nur einen solchen Dienst aufnehmen. Selbst nach Abzug der beiden Randgruppen bleiben mindestens 664 vollständige Vierergruppen. Bei höchstens zwei bzw. drei aufeinanderfolgenden Auslassungen sinkt die örtlich notwendige Breite auf drei bzw. zwei.

Bleibt hingegen jeder Profilpfad voll, fallen unabhängig von der Phase mindestens 83 × ⌊10.190 / g⌋ + 6 × 666 + 107 × 41 zusätzliche Takte an. Mindestens 1.332 erfolgreiche Proben erfordern mindestens 41 Veröffentlichungen. Deren Mindestkosten von 431 Takten ergeben 107 Takte Mehrzeit. Treffen Veröffentlichung und erfolgreicher Tastenscan zusammen, decken 500 Takte beide Zuschläge. Jeder weitere Dienst im selben Abstand kostet mindestens seine Zuschläge. Diese Rechnung und die für feste Breiten dürfen nicht addiert werden.

Für eine feste Breite bis 15 muss die unveränderte Grund- und Wechselarbeit an einem Konflikt um mindestens 31 Takte sinken, selbst ohne Profil. Für anders aufgeteilte Arbeit, insbesondere vorgezogene Berechnung, gelten die Stückkosten neu. Ausgelassene Rechnung bedeutet hier ausschließlich eine Kostenuntergrenze. E-Führung, Profiltreue, Freigaben und Stoppverhalten bleiben nachzuweisen. Keine Firmwareänderung, kein Hardwareversuch, `releaseProof=False`.

## Prüfung

Python 3.11 oder neuer mit aktiven Assertions und NetworkX 3.4.2. Neben den vorhandenen Prüfern benötigt das Skript als erstes Argument den Checkout mit dem unveränderten Interruptprüfer aus `22defc36` (hier getestet an `518041de`) und als zweites das unveränderte Arduino-Archiv #2995. Der Prüfer bindet die SHA-256-Werte von ZIP, ELF-Text und Maschinenlisting über [solo_steady_timer0.py](solo_steady_timer0.py). Es werden keine neuen Fahrspuren benötigt.
