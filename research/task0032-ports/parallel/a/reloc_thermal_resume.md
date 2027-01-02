# H1 und H2 · Wiederanlauf bis N62 und zweiter Heizdienst

RF2000-X44 Solo, 02.01.2027, 64cd6eef. Sieben
[Sendestarts um B33248](reloc_thermal.md) ab Reset auf beiden
Programmen. In allen sieben ist die Bewegung vor N58 bereits
leer. Bis zum zweiten Reglerdurchlauf und einschließlich N62
gibt es nach der Wiederaufnahme keinen weiteren Leerstand.

## Sendefenster und Wiederanlauf

Der [Lauf](reloc_thermal_resume.py) verwendet S = 146.362.240,
146.400.000, 146.449.093, 146.449.280, 146.449.453,
146.449.454 und 146.472.320. Die kurze Aufnahme und der
Ausschnitt der langen Spur stimmen bei den aufgezeichneten
Interrupten, Buchungen, Temperaturdaten und Übertragungen
überein. Das Ende bei N59 wird vor der Fortsetzung gesondert
gesichert. Die Fortsetzung bleibt im selben Interpreterlauf.

* Sechsmal liegen 84 Bytes Temperatur- und Beschäftigtmeldung
  zwischen den Quittungen zu N58 und N59. Bei 146.472.320
  ist N59 bereits vor dem Aufruf von N58 im Befehlspuffer.
  Seine Quittung steht vor den 84 Bytes. Die frühere Rechnung
  mit festem Abstand der Quittungen gilt für diesen Fall nicht.
* Vier Anlaufeinträge und der Fahrbefehl N59. Bei 146.449.093
  wird der erste Anlaufeintrag bei 146.580.186 entnommen.
  Bis zum Eintrag des eigentlichen Fahrbefehls bei 146.580.902
  verbleiben drei Anlaufeinträge. In den übrigen sechs
  Verläufen steht N59 schon bei der ersten Entnahme bereit.

## Ein Eintrag für zwei Geraden

Der [Prüfer](reloc_thermal_resume_check.py) gleicht die
Wiederholungsregel von MoveQueue und StepExecutor in beiden
Arduino-Archiven ab. N61 steht vor dem Aufruf von N62 in der
Queue. Die Prüfungen für N62 sehen fünf Einträge. N62 erreicht
den Befehlsaufruf und die Quittung, belegt keinen zusätzlichen
Queueplatz und vor der folgenden Entnahme liegen zwei vollständige
Geraden. Das entspricht storeRepeat bei gleicher Geometrie.
Die Zuordnung folgt aus Quellweg, Aufruf, Queue und Flanken.
Das Flag selbst wird hier nicht separat mitgeschrieben.

| Eintrag | Achsenflanken | E-Grundbuchungen | Motor | Saldo | Vorhalt | Nominell |
|---|---:|---:|---:|---:|---:|---:|
| N59 | 79 X | 4 | 173 | 0 | 6 | 167 |
| N60 | 79 X | 5 | 174 | 0 | 2 | 172 |
| N61 und N62 | 62 + 62 Y | 4 + 4 | 188 | 0 | 8 | 180 |

Jeweils positiver Weg. Zwischen der 62. und der 63. Y-Flanke
liegt die fünfte Grundbuchung. Nach den ersten vier Buchungen
beträgt die nominelle E-Menge 176 wie in den
[acht anderen Fortsetzungen](reloc_seam_tail.md).
Die Unterschiede in den Motorzählern gehören zum Vorhalt.
Am Ende stehen noch 24 Einträge in der Queue. Das ist keine
abschließende Entleerung und keine M400-Frist.

## Zweiter Reglerdurchlauf

In allen sieben Reglerdurchläufen tritt mindestens eine positive
E-Flanke auf. In fünf davon erscheint das neue Hotend-Ergebnis
B33632 nach der Reservierung von B33536 und vor dem Verbrauch.
In den zwei übrigen wird B33632 bereits reserviert. Das Bett
verwendet jeweils B33568. Keine dieser sieben Reglerzeiten
enthält zugleich ein neues RX-Byteende. N88 ist bei
S = 146.449.280 bereits bei 148.031.789 vollständig eingetroffen.
Der Regler beginnt bei 148.072.435.

* Je 204 geprüfte Timer1-Perioden ab dem Übergang bei N59,
  mindestens 2.609 Takte für den Auswahlverzug plus 404 übrig,
  mindestens 17 zwischen Rückkehr und nächstem Flag.
* Mindestens 1.198.097 Takte bis zur geschützten Timer5-Grenze
  selbst ohne Anrechnung des zweiten Schreibens. Beide
  Heizfreigaben enthalten bis zum Schnitt mindestens 1.558.218
  Takte Reserve. Größte UDR-Wartezeit in den sieben V1-Spuren
  bis zu diesem Schnitt 812 Takte. Das ist ein längerer Abschnitt
  als bei der Auswertung zu B33248.

## Wiederholung

Wie bei [B33248](reloc_thermal.md#wiederholung). Die geprüften
Verzeichnisse TA und TN behalten, RA und RN frisch angeben.

    pypy3 -B parallel/a/reloc_thermal_resume.py "$BOOT" 2992.zip 1436.zip "$OBJDUMP" 3006.zip 3006.zip "$RA"
    pypy3 -B parallel/a/reloc_thermal_resume.py "$BOOT" 2992.zip 1436.zip "$OBJDUMP" 3006.zip 1442.zip "$RN"
    python3 -B parallel/a/reloc_thermal_resume_check.py "$OBJDUMP" 3006.zip 1442.zip 3007.zip 1443.zip "$TA" "$TN" "$RA" "$RN"

Acht Gegenproben verworfen. SHA-256 je Bild in der oben
angegebenen Startreihenfolge, jeweils .prefix, .prefix.clock,
.prefix.pwm, Grunddatei, .details und .pwm
`f750ac83afdff23f37f56c4ab264515d461418103c70ff4f1332dfbc839a85a0`.
