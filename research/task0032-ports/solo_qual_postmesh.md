# Solo X44 · Leseschleife für die Profilprüfsumme

**Der Befehl `LD r20,Y+` bei 0x8a36 liest in allen fünf Aufrufen nur lokale Puffer der Aufrufer.** Die Adresse zählt einmal zur Gruppe mit Zeigerfortschaltung. Die [festen Abstände zu Y](solo_qual_y.md) sind getrennt erfasst.

Der [Prüfer](solo_qual_postmesh.py) verfolgt auf Arduino #2997 und Native #1433 den Aufruf von `BedMeshProfile::appendCrc` bei 0x8a20. Die Abstände in der Tabelle beziehen sich auf den Stackpointer nach der lokalen Reservierung des jeweiligen Aufrufers. Die erste Position ist eins.

| Aufrufstelle | Eingabe | Lokale Bytes im Rahmen | Mögliche Lesepositionen | Anzahl pro Aufruf |
|---|---|---:|---|---:|
| 0x8a62 | Auswahlfeld über 0xa54a oder 0xa634 | 16 oder 17 | 9 bis 12 | 4 |
| 0xa40e | Kopf beim Schreiben | 36 | 19 bis 32 | 14 |
| 0x1f82e | Nutzdaten beim Schreiben | 72 | 1 bis 64 | höchstens 64 |
| 0x1f99c | Kopf beim Lesen | 119 | 65 bis 78 | 14 |
| 0x1fbfe | Nutzdaten beim Lesen | 119 | 1 bis 64 | höchstens 64 |

## Adresse und Länge

Für das Auswahlfeld kommt die Adresse von einem der beiden Aufrufer bei 0xa54a oder 0xa634. Beide reservieren ab Position neun mindestens acht Bytes. Die Prüfung umfasst die Übergabe von r22 und r23 in r20 und r21. Die Prüfsumme benötigt nur die ersten vier Bytes des Felds. Die beiden Kopfaufrufe setzen die Länge in r18 auf 14. Der [Rahmenprüfer](solo_qual_offset.md) berücksichtigt temporäre Verschiebungen von Y auf allen Wegen zur jeweiligen Adressberechnung.

Bei den Nutzdaten vergleichen CP und CPC die verbleibende Länge als vorzeichenlosen 16-Bit-Wert mit 65. Bei einem kleineren Wert bleibt die Länge unverändert. Sonst laden beide Wege 64. Der Prüfer untersucht alle 65.536 Eingangswerte und verfolgt die Null in r1 an beiden Vergleichen zu einem Löschen oder einer geprüften Rückgabe zurück. Die Grenze gilt auch ohne Annahme bestimmter Rasterabmessungen.

Beim Schreiben bleibt die begrenzte Länge bis zur Übergabe in r3 erhalten. Beim Lesen bleibt sie in r12, die Pufferadresse liegt seit 0x1fb14 in r2 und r3. Der Prüfer verfolgt diese Register auf den Zwischenwegen einschließlich der Schleifenrücksprünge. Die [Prüfung der Registerrückgabe](solo_qual_ui.md) erfasst für r2 und r3 zusammen 182 Einsprungadressen, für r12 und r13 beim Lesen 178.

## Abbruch vor dem nächsten Lesen

Ab 0x8a28 übernimmt Y die Anfangsadresse. Das Registerpaar r16 und r17 erhält dieselbe Adresse zuzüglich r18 samt Übertrag. Vor jedem Lesen vergleicht die Schleife beide Adressbytes. Bei Gleichheit springt sie zur Rückgabe. Sonst liest 0x8a36 das aktuelle Byte und erhöht Y um eins. Keiner der 50 erreichbaren Befehle im Helfer bei 0x8694 verändert Y oder das Ende. Für alle 256 unteren Adressbytes und die Längen null bis 64 prüft der Lauf den Abbruch unmittelbar nach der angegebenen Anzahl von Lesezugriffen.

Es gelten intakte lokale Objekte, Registerablagen und Rücksprungadressen, die [Rahmen- und Nullregisterbedingungen](solo_qual_frame.md) sowie der [Registererhalt in Interrupts](solo_irq_preserve.md). Inhalt und Gültigkeit der Profildaten, andere indirekte Speicherzugriffe und Laufzeitgrenzen bleiben außerhalb dieser Adressprüfung. `releaseProof=False`.

## Ausführung

Beide vollständigen Archive mit Python ab 3.11 und aktiven Assertions prüfen.

```sh
python3 -IB solo_qual_postmesh.py 2997.zip 1433.zip
```

Je 14 Gegenproben verändern nach der Bildprüfung unter anderem den Übertrag, die Zeigerfortschaltung, die Längenbegrenzung, den reservierten Platz und die Registerrückgabe. Beide Programme weisen alle Änderungen ab. `verify(code, graph)` liefert für die gemeinsame Auswertung die Menge `{0x8a36}`.
