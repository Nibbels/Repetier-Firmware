# Chat A · Gemeinsame Zeitrechnung und Integration

Übernommen am 01.01.2027 auf [971deb03](https://github.com/Nibbels/Repetier-Firmware/commit/971deb03ecd23b69f7c24f9195c0439cbcae80f4).
Nur A integriert 0032/0039 mit den übernommenen 0044-Anteilen. H1–H4 offen.
Forschungsbasis da1be986. Prüfprogramme stammen von hier, Firmware aus
[c48c392c](https://github.com/Nibbels/Repetier-Firmware/commit/c48c392c0f0d8cd2fa074e57079126c48d5ed70c).
Bis 971deb03 ändern sich elf Aufgabenprotokolle. Die Push-Läufe
#3000, #1436 und #1956 sind grün. Die beiden ersten ZIPs stimmen bei
erneutem Abruf mit den [hinterlegten Prüfsummen](https://github.com/Nibbels/Repetier-Firmware/blob/971deb03ecd23b69f7c24f9195c0439cbcae80f4/coordination/tasks/Task0032-auto.md#eingaben-und-abgleich)
überein. RF2000-X44 Solo, keine Änderung der Firmwarebasis.

## Übergaben für den ersten möglichen Ausfall

Je Fall Bild, Eingabefolge und gemeinsamen Bezugspunkt angeben. Zeiten
in CPU-Takten bei 16 MHz, jeweils das Ereignis am Anfang und Ende eines
Intervalls benennen. V1 und bedingtes V2 getrennt halten.

* B liefert letzten alten E-Puls, Saldo und Vorhalt am Übergang,
  früheste neue Buchung aus Vorhalt oder Grundmenge und nötige Bedienung
  bis M400. Dazu gehören die Bedingungen für einen tatsächlich fälligen
  Puls und für die Fortsetzung der Fahrt.
* C liefert bei noch laufender Bewegung und ab Leerstand die frühesten
  Startbits und Byteenden, TX-Rest und Quittungen einschließlich M105,
  Freigabe des Nachfolgers und letzte sichere Planerentscheidung.
* D liefert zulässige Timerphasen, offene Flags und Dienste bis zur
  ersten UDR-Lesung und danach, einschließlich Z, Heizpaar, ADC und
  Überlaufquittung. Die 1.251 Takte im Leerlauf nicht voraussetzen,
  sobald B eine frühere E-Anforderung zulässt.

A prüft die gemeinsame Vorgeschichte, den ersten Fehler und seine
Folgen sowie Bauwege, Ressourcen, Tests und Aufbewahrung. Ein
vorbereiteter Registerzustand oder getrennte Extremwerte belegen
keinen vom Programmstart erreichbaren Fehler. Keine Gerätefreigabe.
