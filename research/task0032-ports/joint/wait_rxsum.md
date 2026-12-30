# X44 · ADC-Werte bis zur Auswahl des Z-Restaufrufs

**Die acht ADC-Ergebnisse von B25464 bis B25471 dürfen unabhängig
voneinander zwischen 0 und 1.023 liegen.** Für jede feste Folge von
Z-Endschalterabfragen bleiben der Befehlsweg, die Taktzahl und die
UART-Zustände bis zur Auswahl des bei +34.861 fälligen Timer1 gleich.
Die Zwischensumme und vorübergehend einige CPU-Register können
abweichen. Der Befund gilt für Arduino #2995 vom Flag bei −12
(114.638.883) an, falls die zwölfte Abfrage die
[frühe Fortsetzung](wait_rxphase.md) ergibt.

Es gelten das [enge Profil](wait_rxbusy.md), die unveränderte
[Timer0- und ADC-Zeitlage](wait_rxpoll.md), der gebundene Vorlauf
und gültige Speicherobjekte, Zeiger und Stack wie dort. Insbesondere
greift kein fremder indirekter Zugriff auf ADC-Register, Zähler oder
Summe zu. Der Zahlenwert einer Wandlung beeinflusst im Modell weder
ihre Dauer noch das Bereit-Flag. Alle übrigen Eingaben bleiben beim
Vergleich zweier Ausführungen gleich.

## Grenze des Abschnitts

Die vier gebundenen Präfixe liefern B25440 als letzte Veröffentlichung
und B25463 mit RETI bei −290 als letzten Dienst. Der Probenzähler steht
auf 23. B25471 ist bei +32.145 fällig und nach der Erstfehlerbedingung
bis +34.064 beendet. Der nächste Timer0-Überlauf liegt bei +36.177.
Für die Auswahl nach dem Flag +34.861 reichen somit 214 Takte für den
Vordergrund und höchstens 82 für einen laufenden UART-Dienst.
**+35.157 liegt vor B25472 bei +36.241.** Der Probenzähler erreicht
höchstens 31.

## Datenfluss bis zur Rückkehr

Der [Prüfer](wait_rxsum.py) untersucht die direkten Zugriffe im
gesamten verknüpften Programm. Die Zugriffe der Initialisierung liegen
außerhalb des laufenden Vordergrunds. Unter den Interrupts greift
ausschließlich COMPB auf die fünf betrachteten Bytes zu.

1. Ab `0xe022` lädt COMPB ADCL, ADCH und die alte Summe aus
   `0x04ce/0x04cf`. `ADD` und `ADC` bilden die neue Summe in
   r14 und r15. Selbst 31 × 1.023 = 31.713 passt in 16 Bit.
2. `LDS` bei `0xe036` ersetzt r24 durch den unabhängigen Probenzähler.
   `SUBI` und `CPI` überschreiben die von der Addition beeinflussten
   Statusbits. Nur der Zähler entscheidet bei `0xe03e` über die
   Veröffentlichung. Bis einschließlich Probe 31 führt der Sprung
   über `0xe040` zur Speicherung von Summe und Zähler bei `0xe342`.
   Der Neustart bei `0xe138` liest erneut das Steuerregister.
3. Im vollständigen COMPB-Graphen verfolgt der Prüfer jeden Weg ab
   Neustart bis zur ersten Verwendung von r14, r15 und r25. Diese
   erste Verwendung ist jeweils ein vollständiges Überschreiben durch
   `LDS` beim Tastenscan oder `POP` im Epilog. Es gibt keinen
   vorzeitigen Ausgang und keinen Aufruf mit noch offenen Registern.

Damit bleibt vor dem nächsten Dienst als abweichender Zustand in der
Firmware nur die Summe. Die Argumentation wiederholt sich für jede
Probe. Zur Gegenprüfung durchlaufen 16.384 verknüpfte Ausschnitte alle
acht Zählerstände, alle 1.024 ADC-Werte und zwei vorherige Summen.
Von `0xe022` bis vor `0xe142` brauchen sie jeweils 30 Takte. Bei
Eingangszähler 31 erreicht der Kontrollversuch dagegen `0xe042`.
Ab B25472 gilt dieser Unabhängigkeitsnachweis daher nicht mehr.

## Wiederholung

Wie bei [wait_rxphase](wait_rxphase.md) mit aktiven Assertions.
Die [Tests](wait_rxsum_test.py) prüfen die Schnittgrenze und verwerfen
Pfade mit früher Registernutzung oder fehlender Überschreibung.

```sh
python3 -B -m unittest joint.wait_rxsum_test
python3 -B joint/wait_rxsum.py "$SOURCE" "$ZIP2995" "$RUN" | sha256sum
```

SHA-256 der Ergebniszeile samt LF
`6af111310ba632afc6b01c7852c4eed7497442c7139a18e528e13628e0c45958`.
Keine Freigabe am Gerät.
