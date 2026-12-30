# X44 · Timer0 und ADC bis zur ersten möglicherweise verspäteten ASCII-Lesung

**Nur B25472 kann im zweiten ASCII-Block eine ADC-Serie abschließen.**
Dort ist der alte Heizungszähler 254. Beim folgenden Rahmen B25473
hat die nächste Serie gerade begonnen. Der [Prüfer](wait_rxpoll.py)
benötigt dafür keine Annahme über die Dauer von Timer1 oder über die
Pünktlichkeit der gerade untersuchten Lesung. Deren Frist muss die
gemeinsame Zeitrechnung noch nachweisen.

## Schnitt und Vorgeschichte

Arduino #2995, RF2000-X44. Die vier [Referenzfahrten](wait_activesample.md)
für 0, 200, 275 und 500 ms enthalten denselben Vorlauf. Die Eingaben sind
über die [SHA-256-Werte](wait_actual.py) gebunden. Takt 0 ist das erste
Byteende von `M104 S210` bei 114.638.895. Der [Host](wait_activeascii_host.md)
sendet bis einschließlich LF von N14 insgesamt 64 Zeichen mit je
640 Takten Abstand. Die Rechnung verwendet die späteren Lesezeiten und
Dienstzeiten dieser Fahrten nicht.

Der letzte COMPB-Dienst B25463 ist von −623 bis −290 vollständig
abgeschlossen. OCR0B wurde bei −540 fortgeschrieben. Der vorherige
Überlauf O6994 ist ebenfalls erledigt. Der Prüfer kontrolliert beide
Raster bis dahin, die Rückschreibung vor dem nächsten Vergleich,
die bisherigen Veröffentlichungen und die Eigenzeiten der Überläufe.
Auf die letzte Veröffentlichung B25440 folgen bis B25463 genau 23
Dienste. Von jedem vorigen RETI bis zur nächsten Fälligkeit bleiben
mindestens 3.247 Takte. Der warme ADC braucht selbst bei ungünstigster
Startphase höchstens 14 × 128 = 1.792. Damit ist der Serienstand 23
für den ersten folgenden Aufruf begründet.

## Warum ein älteres Byte genügt

Sei i von 0 bis 63 die mögliche erste verspätete Lesung. Der Schnitt
liegt einschließlich bei 640 i + 1.279. Nur für k < i gelte, dass
das zugehörige Byte in FIFO-Reihenfolge bis 640 k + 1.279 tatsächlich
aus UDR0 gelesen wurde. Wähle zu einer Timerfälligkeit f das erste
Byteende 640 k **streng nach** f. Ein Gleichstand dient nie als Zeuge.

Wenn k < i ist, konnte RX dieses Bytes frühestens nach f gewählt
werden. Beide Timer0-Vektoren B und O haben Vorrang vor RX und lassen
selbst keinen Interrupt zu. Folglich war der betreffende Dienst bei
dieser RX-Auswahl schon bis RETI beendet. Das ergibt ab f höchstens
640 + 1.279 = **1.919 Takte einschließlich des Dienstes**. Der Rückweg
zur ersten erneuten Interruptauswahl kann diese Aussage nur verstärken.
Weder ein Abzug der UDR-Lesezeit noch ein Ansatz für die B-Kosten
ist nötig.

Für jeden weiteren im Schnitt möglichen B gilt f + 4.096 ≤ 640 i + 1.279
für seinen Vorgänger. Daher liegt dessen Zeuge sicher vor i. Die
Rückschreibung bei `0xdeec` liegt spätestens bei f + 1.919, also vor
dem nächsten Gleichstand bei f + 4.032. Das neue Flag folgt exakt bei
f + 4.096. Vom ADC-Neustart vor RETI bis zur nächsten Probe bleiben
mindestens **2.177 Takte**, 385 mehr als erforderlich. Das gilt auch
direkt nach einer Veröffentlichung. Für Überläufe gilt derselbe
Vorrang bei 16.384 Takten Abstand. So folgt das Raster schrittweise
aus der Vorgeschichte, ohne vorauszusetzen, dass im betrachteten
Abschnitt kein Vergleich verloren ging.

Beim letzten möglichen Dienst kann ein älteres Byte fehlen. Die
Ausgabe markiert das mit `before = null`. Sie verlangt dann weder seine
Auswahl noch seine Rückkehr bis zum Schnitt. Falls er beginnt, gilt
sein zugeordneter Preis. Ohne die vorherigen warmen Proben wäre ein
einziger Ausfall ausreichend, die Veröffentlichung auf den nächsten
Heizungsrahmen zu verschieben.

## Fälligkeiten und Eigenzeiten

Die Tabelle zeigt den spätesten Schnitt bei 41.599. Kürzere Präfixe
erhalten nur die bis dahin fälligen Dienste. Die Preise enthalten
acht Takte Eintritt mit JMP und fünf für RETI. Der [Graph](wait_activequota.md)
mit 17.013 B-Zuständen liefert die Maxima vollständiger Pfade.

| Dienst | f | alter PWM-Zähler | ADC vorher | Ereignis | Takte | ruhende Tasten und X24 aus |
|---|---:|---:|---:|---|---:|---:|
| B25464 | 3.473 | 238 | 23 | Probe | 322 | 286 |
| B25465 | 7.569 | 240 | 24 | Probe | 322 | 286 |
| B25466 | 11.665 | 242 | 25 | Tasten | 508 | 355 |
| B25467 | 15.761 | 244 | 26 | Tasten | 508 | 355 |
| B25468 | 19.857 | 246 | 27 | Probe | 322 | 286 |
| B25469 | 23.953 | 248 | 28 | Probe | 322 | 286 |
| B25470 | 28.049 | 250 | 29 | Tasten | 508 | 355 |
| B25471 | 32.145 | 252 | 30 | Tasten | 508 | 355 |
| B25472 | 36.241 | 254 | 31 | Veröffentlichung | 553 | 517 |
| B25473 | 40.337 | 0 | 0 | Heizungsrahmen | 433 | 397 |

O6995 bis O6997 liegen bei 3.409, 19.793 und 36.177. Die alten
Bruchteile 107, 110 und 113 erlauben jeweils 80 Takte. Der bei
`0x0200` mit 62 initialisierte Kompensationszähler wechselt zwischen
62 und 63 Diensten. Nach B25463 fehlen noch 37 bis zur Auslösung.
Die ältere Veröffentlichung B25440 prüft TOV3 und quittiert ein
gesetztes Flag. Sie liegt nach dem Überlauf bei 110.994.688. Bis zum
nächsten bei 127.771.904 bleibt auch bei voller Dauer des letzten
möglichen B genügend Abstand. Synchronisation und Wiederholungszweig
entfallen damit.

## Voraussetzungen und Grenzen

- Normaler laufender Timer0 mit Vorteiler 64 und durchgehend freigegebenen
  B und O, kein fremdes Löschen oder Verändern der Flags und Zähler.
  Sichtbare Flags und Vektorprioritäten wie im Modell von #2995.
  Die CPU ist wach. Timer3 läuft ab dem beobachteten Start mit Vorteiler 256.
- Warmer ADC im Einzelbetrieb, Vorteiler 128, geordnete ADCL- und
  ADCH-Lesung und Neustart nur durch B. Die [Zählerprüfung](../solo_timer_carry.py)
  und die Pfadprüfung binden Probe, Erhöhung oder Rücksetzung und
  Neustart an denselben Aufruf. Reguläre Speicherzugriffe, keine
  fremden indirekten Schreibzugriffe auf den betrachteten Zustand.
- Für die B-Preise kein Heizungsfehlerpfad und kein Stopp einer
  Direktbewegung an den vier [ausgenommenen Aufrufen](wait_activequota.py).
  Für die letzte Spalte zusätzlich X24-Anforderung null, alle elf
  Tasteneingänge HIGH, letzte Tastenaktion null und keine Bremsung
  wie in [adc_phase](../adc_phase.py).
- `calendar(i, first)` erlaubt bei identischem Vorzustand auch eine
  Verschiebung des ganzen 64er-Blocks. `first` ist der Abstand vom
  ersten Byteende bis B25464. Bei 65 bis 3.762 liegt das erste Ende
  strikt zwischen dem vorigen B-RETI und O6995. Bis einschließlich
  639 kann noch B25474 relevant werden. Die Phasenprüfung garantiert
  weder diesen Vorzustand für andere Fahrten noch unveränderte
  Vordergrund- und Timer1-Wege nach einer Verschiebung.

## Wiederholung

Ab `research/task0032-ports` mit aktiven Assertions, NetworkX 3.4.2,
dem Prüferstand `1b16d0320fe91624862b47eaf07987b5c74c0f00`, dem
vollständigen Arduino-Archiv #2995 und den vier `pause-*.json` im
Beobachterverzeichnis.

```sh
python3 -B -m unittest joint.wait_rxpoll_test
python3 -B joint/wait_rxpoll.py "$SOURCE" "$W/2995.zip" "$RUN" | tail -1 | sha256sum
```

SHA-256 der letzten Ergebniszeile samt LF
`b326e8eafba3ff5a5506efc571dc12efe0034de15a73862b85e9566104526a3e`.
Keine Hardwarefreigabe.
