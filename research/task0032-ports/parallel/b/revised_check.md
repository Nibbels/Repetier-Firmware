# Erneute Funktionsprüfung nach Änderung der ECMP-Buchung

[Prüfer](revised_check.py) als Python-Modul `parallel.b.revised_check`
mit Quellstand `28e1858993da11ef2d3a5470f8c3ee63fc26de21`, danach
Arduino #3001 und Native #1437. **Nur Diagnose** nach den beiden
CI-Fehlern. [Archiv- und Programmbindung](revised.py).
Die Nenndaten, Zeitnullpunkte, Voraussetzungen und Grenzen der
einzelnen Versuchsreihen stehen jeweils im verlinkten Beleg.

| Erneute Ausführung pro Bild | Befund |
|---|---|
| [M400](drain.md) mit 474 Folgen | 448 gehaltene Fälle, 5.724 Pulse und 384 Richtungswahlen |
| [Alte E-Uhr und neues Z](drain_mesh.md) | 2.727 eigene Takte im geprüften Mesh-Weg, frisches Ziel bis 192 Takte |
| [Zwei periodische Durchläufe](drain_rounds.md) | 1.305 + 1.452 > 2.688 Takte, bei einem Gegenschritt höchstens vier offene Zugänge |
| [Anschluss ohne Grundbuchung](pressure.md) | Bei Rate 869 keine Pulse, bei 990 zwei vorwärts und zwei zurück |
| [Neustart](restart.md) mit 48 Kombinationen | Grundbuchung nach frühestens 47.338 Takten, ohne Übertrag ausführbar mit Vorhalt nach frühestens 66.946 |
| [Drei Vorgängergeometrien](restart_tail.md) | Jeweils −2 bei DIR vorwärts oder −1 bei DIR rückwärts vor COMPA, Entleerung vor dem nächsten Grundschritt unter den dortigen Dienstbedingungen |
| [Wechselnde Flussgrenzen](v1_flow.md) | 62 + 154 + 80 + 79 = 375 Slots bis zum folgenden positiven Angebot, Faktoren 9, 0, 7, 7, 7 |
| [Geplanter Z-Hub](hop.md) | Weiterhin 35 statt 36 nach früh geplanter E-Rückkehr oben, bei Rückkehr unten wieder 36 |

Die Prüfungen verwenden jeweils die Befehle des betreffenden
X44-Programms. Der Bewegungseinstieg verschiebt sich auf
`0x31364`, die Entleerung auf `0x2ee4a`, die Anzeige auf `0x306c2`
und der Scandienst auf `0x32180`. Die geprüften Zustände, gezählten
Flanken und Mindestwege beider neuer Bauwege stimmen überein.
Für alle Fristen bleiben die Timerannahmen separat erforderlich.
Eine identische Zeitlage im vollständigen Druck ist nicht vorausgesetzt
oder nachgewiesen.
