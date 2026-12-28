# Solo X44 · Aufruferpuffer und aktiver Bewegungseintrag

**Acht weitere Schreibstellen und 14 Lesestellen sind in beiden Programmen eingegrenzt.** Der [Prüfer](solo_qual_motion.py) verwendet die vollständigen Archive #2997 und #1433, die [Rahmenprüfung](solo_qual_frame.md), die [Aufruferpuffer](solo_qual_offset.md) und die [IRQ-Objektprüfung](solo_irq_objects.md). Die Aussagen gelten bei intakten Objekten, unveränderten Registerablagen und ohne fremde indirekte Änderungen an den untersuchten Zeigern, Indizes und gesicherten Adressen.

| Bereich | Schreiben | Lesen | Erreichter Bereich |
|---|---:|---:|---|
| BedMesh | 4 | 4 | Je vier lokale Bytes des Aufrufers |
| Rundung der Schrittzahl | 4 | 0 | Vier lokale Bytes oder ein Element der vier Einträge ab Y+53 |
| XY-Referenzfahrt | 0 | 4 | 0x027e bis 0x0285 |
| Aktiver Bewegungseintrag | 0 | 6 | Byte 2 und Bytes 60 bis 63 eines der 40 Einträge |

## Rundung und Achsen

Drei Aufrufer von 0x23640 übergeben direkt die Adresse Y+1. Bei zwei weiteren Aufrufen liegt der Zeiger im übergeordneten Rahmen bei Y+14 und Y+15. Die Übergabe erfolgt ab 0x22d20 über r4 und r5, r18 und r19 sowie X. Der Rahmen des äußeren Aufrufers enthält 111 lokale Bytes. Die Schleife beginnt bei Y+53 mit Index null und erhöht die Adresse bei jedem Durchlauf um vier. Bei Gleichheit mit vier endet die Wiederholung. Beide Verzweigungen jeder übrigen Entscheidung bleiben zulässig. Selbst das letzte Byte liegt damit höchstens bei Y+68.

Die [Registerprüfung](solo_qual_ui.md) verfolgt r4 bis r7 über die aufgerufenen Hilfsroutinen. Zwischen Ablage und erneutem Laden im inneren Rahmen bleiben die beiden Zeigerbytes erhalten. Die drei vier Byte breiten Zugriffe ab 0x8a50, 0x8572 und 0x2365e behalten ihren jeweiligen Bezugspunkt.

Beim XY-Homing setzen alle drei Aufrufer die Achse auf null oder eins. Beide Aufrufe vor der Übernahme in Y erhalten r15. Nach zweimaligem Verdoppeln folgt die Addition von 0x027e. Die vier Lesestellen bleiben in den ersten acht Bytes des 16 Byte langen Achsenfelds.

## Kein gemischter Queue-Zeiger

Die Interruptprüfung bindet jede direkte Änderung des aktiven Zeigers durch Timer1 an null oder eine der 40 Adressen ab 0x0c63 mit Abstand 65. Die Initialisierung und das Leeren der Queue setzen beide Bytes auf null. Die vier Vordergrundaufrufer lesen den Zeiger innerhalb ihrer jeweiligen Interruptsperre. Der eingeschobene Aufruf bei 0x206b2 stellt seinen eigenen SREG-Wert wieder her.

Ein Nullzeiger führt in der Prüfung bei 0x20a2e zum Rückgabewert null. Die sechs untersuchten Lesestellen setzen alle einen positiven Rückweg aus der jeweiligen Prüfung voraus. Die abschließende Feldgrenze liegt bei Byte 63. Diese Aussage über die Adressen lässt den Zeitbedarf und die fachliche Gültigkeit der Feldinhalte offen.

Zehn Änderungen nach der Eingangsprüfung werden je Programm abgewiesen. Mit aktiven Assertions ausführen. `releaseProof=False`.

```sh
python3 -IB solo_qual_motion.py 2997.zip 1433.zip
```
