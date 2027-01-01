# Wann die alte Z-Zeitsperre bei ruhender Queue ausscheidet

[Die Rechnung von D](https://github.com/Nibbels/Repetier-Firmware/blob/794457b007604e66ec1fc874149cde38838f32ad/research/task0032-ports/parallel/d/quiet_z.md)
und die [variablen Empfangsfenster](restart.md) auf Arduino #3000
lassen sich bis zum **ersten eintreffenden Byteende** verknüpfen.
Takte ab jeweiligem Programmstart, 16 MHz, V1 bei 250.000 Baud.
Ausgangspunkt ist die jeweils letzte Rückgabe der Queue vor der Pause.
Die letzte zulässige Lage ist das Byteende der gemessenen Fortsetzung.

| Profil | Leer bei | volle Folgeperioden | spätestes RETI ab Fälligkeit | RETI 23 / 39 ab Leerstand | spätere Lagen nach 39 |
|---|---:|---:|---:|---:|---:|
| pause | 146.025.721 | 3.449 | 1.192 | 69.950 / 117.967 | 10.235.952 |
| ack | 143.222.416 | 4.405 | 1.243 | 69.950 / 117.970 | 13.105.449 |
| gap | 141.656.229 | 4.605 | 1.258 | 69.950 / 117.967 | 13.704.846 |

Bis zum jeweiligen Sendebeginn liegen weder Achsflanken noch
E-Buchungen vor. Den ersten vollständigen Aufruf nach Entleerung
lassen wir ungezählt. Er verbraucht eine mögliche alte Skip-Markierung.
Alle nachfolgenden Fälligkeiten liegen genau 3.001 Takte auseinander.
Jeder Aufruf kehrt vor der nächsten Fälligkeit zurück. Im Modell prüft
der Schreiber bei jedem wirksamen OCR1A-Zugriff die Lage vor dem neuen
TOP. Im stationären Dienst schreibt Timer1 nach der Abrechnung, ohne
zwischenzeitlichen neuen Match. Somit gibt es weder eine neue
Skip-Markierung noch zusammengefallene Vergleiche. Aufrufe bis
einschließlich der betrachteten Grenze werden nur bei vollständiger
Rückkehr **vor** dem betrachteten Byteende angerechnet.

Von 37.400.151 Lagen nach Entleerung liegen 37.046.247 hinter
39 anerkannten Perioden. Selbst ab −65.535 bleiben dann mindestens
51.504 Takte. Das übersteigt 51.017. Schon nach 23 ist die alte
Basis 2.507 ausgeschlossen. Das gilt bis zur nächsten bewachten
Flanke. Ein späterer Puls, mehrere offene Schritte, eine gesperrte
Richtung, ein nicht bereiter Motor oder eine ungültige aktuelle
Probe erfordern eine eigene Prüfung. Der Nachweis setzt keinen
Ausgleich von Ist und Soll voraus und behauptet auch keinen.

[quiet.py](quiet.py) mit CPython und aktiven Assertions erhält
jeweils Pfad und SHA-256 der Originalspur, wie bei [restart.py](restart.py).
Vier Gegenproben verwerfen zu kurze, lückenhafte, überlange und
leere Aufrufe.

| Datei | SHA-256 |
|---|---|
| pause | `1268bb8713f46f7e905f91ced3bf110edbd6095244aadd43a7df7b4484f1e448` |
| ack | `ef13a046166f1d5db61a60122c0c56b989b38116c6f41d59769a1ac2da8e71b8` |
| gap | `1716fbdef6234b4029a54b340f45706ec630c4616491899d6effc3ab18c709e8` |
