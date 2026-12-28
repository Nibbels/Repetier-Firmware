# Solo X44 · Rahmenzeiger und Nullregister im Vordergrund

**Die Stackrechnung beider Programme ergibt weiterhin 1.734 Byte im Vordergrund und 720 Byte bedingte SRAM-Reserve.** Der [Prüfer](solo_qual_frame.py) überprüft jetzt die für diese Rechnung benötigten Eigenschaften von Y und r1 an den tatsächlichen Aufrufen. Zwei interne Rechenhilfen dürfen Y verändern. Bei einem internen Aufruf darf r1 ungleich null sein. Die Aufrufer berücksichtigen diese Ausnahmen.

Der Prüfer liest die X44-Anwendungen aus [Arduino #2997 und Native #1433](solo_irq_preserve.md) vom Stand `22defc3618ba3445c4eafe324529fe8e9aa73f17`. Die dortigen sechs SHA-256-Werte binden die beiden Archive und die jeweiligen ELF- und HEX-Dateien. Mit Python ab 3.11 und aktiven Assertions aus diesem Verzeichnis ausführen.

```sh
python3 -IB solo_qual_frame.py 2997.zip 1433.zip
```

## Welche Werte muss ein Aufruf erhalten?

Der zweite Durchlauf verwendet den HEX-Kontrollfluss der [Vordergrundprüfung](solo_native_stack.md). Für jede der 647 Eintrittsadressen verfolgt er beide Zweige jeder Verzweigung und zählt jeden lokalen Stackplatz einzeln. Er kennzeichnet die beiden ursprünglichen Y-Bytes und die Sicherungen auf dem Stack. Ein POP stellt nur dann ein Y-Byte wieder her, wenn genau dieses Byte dort noch gesichert ist. Ein Rückweg darf keine lokalen Stackplätze zurücklassen. Beim abschließenden Sprung der LCD-Zeile gelten die gleichen Registerbedingungen vor dem Übergang zur Texterweiterung. Die lokal geprüften Ein- und Austrittsbedingungen gelten damit auch für beliebig geschachtelte, endliche Rückkehrfolgen. Für die maximale Tiefe bleiben die früheren Wiedereintrittssperren erforderlich.

- Die beiden Hilfen bei 0x3c3d6 und 0x3c45a dürfen Y nach dem Aufruf unbestimmt hinterlassen. Das betrifft vier Aufrufe der Multiplikation und einen der Division. Alle betroffenen äußeren Routinen stellen Y wieder her.
- Nur beim Aufruf von 0x3bc44 bei 0x3c378 ist r1 nicht schon nachweislich null. Der Prüfer lässt für jeden Eintritt bei 0x3bc44 einen beliebigen Wert zu. Auch dort ist r1 bei Rückgabe null.
- Bei den beiden Divisionsschleifen bedeutet der Ausstieg über BRNE direkt nach DEC r1, dass r1 null ist. In `sqrt` verschiebt die geprüfte Folge die Maske in r26, r1 und r0 von 0x600000 bis zum ersten gesetzten Übertrag. Nach 22 Verschiebungen steht dort 0x000001. Damit ist auch hier r1 wieder null.

In beiden Programmen führen je 89.940 Befehlsadressen zu 105.346 Zuständen. Alle 4.678 direkten Aufrufstellen und 712 RET-Adressen sind erfasst. Der Prüfer bestätigt alle 204 Rückschreibungen des Stackpointers und die Null in r1 an allen 23 für die Rahmenberechnung verwendeten `SBC r29,r1`. Für alle 647 Rahmen und alle 5.415 Kombinationen aus Rahmen, Aufrufstelle und Ziel stimmen die Kosten mit der bisherigen Rechnung überein.

## Speicherzugriffe mit konstantem Abstand zu Y

| Befehlsadressen je Programm | Lokale Bytes | Argumente beim Aufrufer | Andere Verwendung von Y |
|---|---:|---:|---:|
| ST und STD | 3.211 | 0 | 253 |
| LD und LDD | 3.548 | 14 | 281 |

Bei bekanntem Abstand zum Stackpointer liegen alle lokalen Zugriffe außerhalb der Rücksprungadresse und der geschützten Registerablagen. Die 14 übrigen Zugriffe mit bekanntem Abstand lesen jeweils zwei oder vier Argumentbytes oberhalb der Rücksprungadresse. Für alle elf Aufrufstellen dieser fünf Routinen prüft der Rückwärtslauf die zugehörigen 28 PUSH-Befehle ohne dazwischenliegenden Aufruf oder Stackabbau.

Elf Gegenproben im Native-Bild nach der Eingangsprüfung scheitern jeweils an der vorgesehenen Bedingung. Darunter sind ein Schreibzugriff auf das gesicherte obere Y-Byte, ein Lesezugriff in die Rücksprungadresse, ein fehlendes Argumentbyte, Änderungen an der Nullbildung und fehlerhafte Registerrückgaben.

Die anderen Verwendungen von Y, Zugriffe mit Zeigerfortschaltung sowie indirekte Zugriffe über X und Z setzen weiter gültige Objekte und Zeiger ohne fremde Änderungen an Registerablagen, Systemregistern oder Rücksprungadressen voraus. Es gelten weiterhin der geprüfte Startzustand, die Tabellen- und Wiedereintrittsbedingungen, der [Registererhalt in Interrupts](solo_irq_preserve.md), die [Speicherbedingungen der IRQs](solo_irq_objects.md) und die [Timer1-Selbstsperre](solo_irq_mask.md). Gemeinsame Zeitgrenzen und die abschließende unabhängige Abnahme bleiben offen. `releaseProof=False`.
