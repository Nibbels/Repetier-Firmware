# X44 · Timer1 bis zur nächsten Auswahl im zweiten ASCII-Block

Im [Zeitfenster nach G28](wait_rxascii.md) bietet jeder neue
Timer1-Aufruf **mindestens zehn Interruptauswahlen** vor dem RETI.
Bleiben bis zu sechs davon durch andere Dienste belegt, erreicht
der siebte Versuch spätestens nach 628 eigenen Takten die Auswahl.
Ein bereits laufender Aufruf kann vorher zurückkehren. Die getrennte
Schranke für diese Rückkehr ist für die anschließende
[Empfangsrechnung](wait_rxbusy.py) wichtig.

## Zeitmaß

Der [Prüfer](wait_rxwarm.py) verwendet die verknüpfte RF2000-X44 aus
Arduino #2995. Die folgenden Werte zählen ausschließlich Timer1-Takte
einschließlich der ausgeführten Befehle, der Verzweigungs- und
Überspringkosten und gegebenenfalls fünf Takten RETI. Ein frischer
Aufruf beginnt mit acht Takten für Eintritt und Vektorsprung.
Bei einem höheren Eintrittspreis ist die Differenz auch beim Anschnitt
im Eintritt aufzuschlagen. Zeiten anderer Dienste, der UDR-Zugriff
und die Wiederaufnahme des Vordergrunds sind separat zu rechnen.

Die Spalten geben die Zahl h der höchstens belegten Stellen an.
RX bleibe durchgehend anhängig und freigegeben. Die erste Tabelle
begrenzt die Zeit bis zur Auswahl, falls der Aufruf sie erreicht.
Die zweite begrenzt den anderen Fall, die Rückkehr nach höchstens h
Stellen. Für einen frischen Aufruf ist dieser zweite Fall bei h ≤ 6
ausgeschlossen. Die Tabellen nehmen keine feste DIR-Lesung an.

| Anschnitt und Fall | 0 | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Frisch mit Rest | 202 | 203 | 204 | 218 | 219 | 220 | 221 |
| Frisch ohne Rest | 170 | 171 | 172 | 233 | 234 | 627 | 628 |
| Beliebig mit Rest | 433 | 434 | 435 | 436 | 450 | 451 | 452 |
| Beliebig ohne Rest | 393 | 394 | 455 | 456 | 457 | 627 | 628 |

| Bis zum RETI bei beliebigem Anschnitt | 0 | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Rest von stepperWait | 497 | 498 | 499 | 932 | 933 | 934 | 935 |
| Leerlauf | 601 | 602 | 603 | 604 | 605 | 998 | 999 |
| Warteeintrag bleibt | 294 | 295 | 296 | 297 | 298 | 691 | 692 |
| Warteeintrag scheidet aus | 552 | 557 | 558 | 559 | 561 | 563 | 565 |

## Abgrenzung der vier Fälle

Es gelten die [Bedingungen für den 64-Byte-Block](wait_rxascii.md)
einschließlich der leeren E-Salden und OCIE0A aus. Bis LF von N14
zuzüglich 1.279 Takten gibt es höchstens eine Warmup-Entnahme und
keinen aktiven nominalen Satz. Bei Blockfreigabe läuft Vordergrund.
Daher stammt auch ein beim ersten Byteende angeschnittener Timer1
aus diesem Profil. Die Uhr und die Register arbeiten wie in #2995.

1. Bei positivem Rest wählen die Tests bei `0xe716` und `0xe7c4`
   die Fortsetzung. Eine Stornierung ist im Profil ausgeschlossen.
2. Sonst prüft Timer1 die Korrektur vor der Queue. Erreicht er keine
   Entnahmefunktion, gilt das Leerlaufintervall von 3.000 Takten.
3. Bei gefüllter Queue findet auch die zweite Prüfung bei `0x313e0`
   mindestens einen Eintrag. Der Vordergrund ist unterbrochen.
   Sowohl die Sperre bei `0x31422` als auch eine ungenügende Füllung
   bei `0x31462` dürfen den aktiven Zeiger löschen und 2.000 liefern.
4. Eine tatsächliche Entnahme über `0x31464` löscht den Zeiger bei
   `0x28472` und liefert 100.000. Die Vergleiche mit 3.000 und
   65.280 in den vier Fällen bleiben an den jeweiligen Rückgabewert
   gebunden. Die Fortsetzung erlaubt weiterhin jeden gültigen Rest.

Bei der Berechnung des nächsten Vergleichs ist der aktive Zeiger
also immer leer. Die Korrektur selbst bleibt möglich. Von den
1.943 Zuständen mit Aufrufkontext ergeben sich folgende überlappende
Teilgraphen für den Fall `origin`.

| Weg | Zustände | Mindestauswahlen frisch | Vollständige Eigenzeit höchstens |
|---|---:|---:|---:|
| Rest | 789 | 10 | 1.153 |
| Leerlauf | 844 | 10 | 1.232 |
| Warteeintrag bleibt | 618 | 10 | 938 |
| Warteeintrag scheidet aus | 917 | 17 | 1.356 |

## Z-Richtung und Bereitschaft

Die engeren Werte setzen eine erfolgreiche Referenzfahrt zum
nominalen Ursprung, das unveränderte gemessene Profil, eingeschaltete
Kompensation und keine Abschaltung der Motoren voraus. Insbesondere
dürfen weder Inaktivitätsabschaltung noch Neustart eintreten.
Die [Schreiberprüfung für die Z-Korrektur](wait_activehome.md)
bindet die erste Freigabe an die Rückkehr der Referenzfahrt.

* Vor dem Setzen der Z-Referenz prüft `0x239a2` Bit 2 in `0x0673`.
  Der Prüfer kontrolliert alle direkten Schreiber dieses Bytes und
  des zugehörigen Wachzustands `0x0672`. Die Übernahme bei `0x30d6a`
  kopiert den Wachzustand. Neue Kanäle können dort nur Bits hinzufügen.
  X-, Y- und E-Abschaltung erhalten Bit 2. Die Gegenprobe mit der
  Z-Abschaltung bei `0x7dd8` löscht es. Es gelten die serialisierten
  Zugriffe von MotorWake und die regulären Speicherannahmen. Das Bit
  belegt den Softwarezustand, keine gemessene elektrische Bereitschaft.
* G28 löscht Sense-Offset, Beobachtung und Korrektur. Kein älterer
  Korrekturauftrag bleibt offen. Der Vordergrund kann zwischen den
  Timer1-Aufrufen keine laufende Queue-Bewegung für die nächste
  Sense-Beobachtung vorfinden. Das feste 11×11-Profil liefert am
  nominalen Ursprung bei manuellem und lebendem Offset null genau
  13 Schritte einschließlich des Nullabstands. Neue G1-Ziele verändern
  die nominalen Koordinaten vor der Ausführung noch nicht.
* Aus Ziel und Ist jeweils null bilden Veröffentlichung, Stillstand
  und jeweils ein Korrekturschritt eine abgeschlossene Menge aus
  15 Paaren. Der Rest liegt zwischen 0 und 13. Die zulässigen
  320 Schritte aus 1.280 Schritten/mm werden nie überschritten.
  Die Rechnungen behalten ausbleibende Impulse und beide Varianten
  des Richtungsabgleichs bei `0x311d4`. 120 vorbereitete Ausschnitte
  im verknüpften Programm prüfen beide Pinwerte, Zeitfreigabe und
  Endschaltergrenze für alle Paare.

Bei zusätzlich durchgehend positiver DIR-Lesung gilt die Ausgabe
`stable`. Jeder vollständige Höchstpreis sinkt um neun Takte.
Ein positiver Rest allein genügt dafür nicht. Ohne die Annahmen zu
Z-Bereitschaft, Ziel und Vorzeichen gilt die weitere Ausgabe `wide`
unter den gemeinsamen Bedingungen der vier Fälle. Die Mindestzahlen
der Auswahlen bleiben gleich, die Rückkehr bei null weiteren
Auswahlen kann im Leerlauf 671 Takte kosten.

## Rechnung und Gegenprüfung

Der Prüfer markiert eine Befehlsgrenze nur dann als offen, wenn auf
jedem eingehenden Pfad das I-Bit gesetzt ist und kein unmittelbarer
Vorgänger SEI war. Er behandelt das Schreiben des Statusregisters
vorsichtig wie eine Sperre. Für jede Instruktion berechnet er rückwärts
den längsten Weg bis zur j-ten folgenden offenen Grenze und gesondert
bis RETI bei genau j vorherigen offenen Grenzen. Am Anschnitt zählt die
ganze Instruktion, auch direkt nach einer verschachtelten Rückkehr.
Die Maxima über alle Anschnitte und die laufenden Maxima je Zeile
liefern die angegebenen Schranken. [Vier Tests](wait_rxwarm_test.py)
vergleichen unter anderem die Rückwärtsrechnung mit expliziter
Pfadaufzählung für alle 32 Öffnungsmuster eines verzweigten Graphen.

Ab `research/task0032-ports` mit aktiven Assertions, NetworkX 3.4.2
und Quellstand `1b16d032`.

```sh
python3 -B -m unittest joint.wait_rxwarm_test
python3 -B joint/wait_rxwarm.py "$W/source" "$W/2995.zip" "$W/Csrc" | tail -1 | sha256sum
```

Der Prüfer verwirft 14 Operandänderungen. SHA-256 der letzten Zeile
mit Kennung und LF
`4ba9b32a236157a8985bb72cb8ee50e310861c5fa0cb90211d4e745918eb10d8`.
Keine eigenständige Empfangsfrist und keine Hardwarefreigabe.
