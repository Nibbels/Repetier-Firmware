# Solo X44 · Welche Y-Zugriffe außerhalb des eigenen Rahmens liegen

**Für weitere 140 Schreibstellen und 79 Lesestellen sind die Adressgrenzen in beiden Programmen bestimmt.** Von den [253 Schreibstellen und 281 Lesestellen mit anderer Verwendung von Y](solo_qual_frame.md) bleiben 113 bzw. 202 übrig. Gezählt sind verschiedene Befehlsadressen im Vordergrund mit konstantem Abstand zu Y einschließlich null. Die Stellen mit Zeigerfortschaltung zählen gesondert.

Der [Prüfer](solo_qual_pointer.py) bindet dieselben Originalarchive von Arduino #2997 und Native #1433 und prüft die Registerbedingungen des Vorgängers erneut. Er vergleicht die Zielmengen je Befehlsadresse. Die Symbolnamen und Objektgrößen stammen aus dem jeweiligen Archiv. Mit Python ab 3.11 und aktiven Assertions im Verzeichnis der Prüfer ausführen.

```sh
python3 -IB solo_qual_pointer.py 2997.zip 1433.zip
```

| Herkunft von Y | Schreiben | Lesen | Erfasste Bytepositionen |
|---|---:|---:|---:|
| ASCII-Kommando | 55 | 31 | 90 |
| Zwei Ergebnisse der BedMesh-Berechnung | 20 | 0 | 20 |
| Acht Messbereiche des Druckverlaufs | 8 | 4 | 64 |
| Feste Adressen in statischen Objekten | 49 | 36 | 77 |
| Feste I/O-Adressen | 8 | 8 | 3 |

## Zwei Kommandoplätze

Der Konstruktor setzt den Schreibindex bei 0x16eb auf null. Die zwei Folgen bei 0x10084 und 0x10284 erhöhen ihn um eins. Bei zwei schreibt der Vordergrund noch vor dem nächsten Aufruf wieder null. Beide direkten Rücksetzungen verwenden das geprüfte Nullregister. Kein erfasster Interrupt schreibt den Index direkt.

Ab der Übernahme in r12 bei 0xf784 bis zur Vorbereitung des ASCII-Aufrufs gibt es 196 Befehlsadressen und zwei mögliche Unteraufrufe. Der Binärtest lässt r12 unverändert. Die Prüfung der ASCII-Hülle sichert r12 als drittes Register und stellt es vor der einzigen Rückkehr wieder her. Durch Multiplikation mit 45 und Addition von 0x1690 erhält der einzige Aufrufer von `parseAscii` entweder 0x1690 oder 0x16bd. Die Zugriffe enden spätestens bei 0x16e9. Die drei Verwaltungsbytes der Queue bleiben außerhalb.

## BedMesh und Druckwerte

`shapeCorrectionAt` reserviert bei 0x1ecc4 zwanzig Bytes. Der erste Aufruf erhält die Adresse Y+11, der zweite Y+1. Beide Schreibfolgen im Unterprogramm verwenden höchstens neun Byte Abstand vom jeweiligen Anfang. Damit belegen sie ausschließlich die beiden lokalen Bereiche 11–20 und 1–10 im Rahmen des Aufrufers.

Die Schleife für den Druckverlauf beginnt bei 0x0950 und erhöht Y achtmal um acht bis 0x0990. Beim Schreiben multipliziert die Firmware den Index bei 0x09d2 mit acht. Die dazwischenliegende Division lässt r15 unverändert. Die Fortschaltung speichert bei acht wieder null. Alle weiteren direkten Schreibstellen auf den Index setzen ihn ebenfalls auf null. Unter der Eintrittsbedingung 0–7 liegen die acht Bereiche zwischen 0x0972 und 0x09b1 innerhalb von `scanPressure`.

Die übrigen festen Adressen gehören zu Scanparametern, Achsmaßstab, SenseOffset, Bewegungsziel und Bettscan oder zu den I/O-Adressen 0x0101, 0x0102 und 0x010b. Sie erreichen weder den Stack noch das Statusregister oder den Stackpointer.

## Voraussetzungen

Es gelten weiterhin der geprüfte Start und die [IRQ-Objektbedingungen](solo_irq_objects.md). Die Analyse setzt gültige Objekte und keine fremden indirekten Änderungen an den beiden Indizes, Registerablagen oder Rücksprungadressen voraus. Die drei neuen Herleitungen ersetzen diese Annahme für die ausgewiesenen Zielmengen. Für übrige Y-Zugriffe sowie indirekte Zugriffe über X und Z bleibt sie bestehen. Die Rechnung setzt keine zusätzliche SRAM-Reserve an.

Sieben Gegenproben verändern unter anderem die Platzgröße, den Umlauf des Kommandopuffers, die BedMesh-Bereichsgrenze und den Abstand der Messbereiche. Der Prüfer weist sie nach der Eingangsprüfung jeweils am vorgesehenen Kriterium ab. `releaseProof=False`.
