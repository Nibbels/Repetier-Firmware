# Solo X44 · Alle regulären TX-Startstellen im Versuch double

**Im [lokalen Versuch double](solo_split.md) bestehen 2.653 von 2.653 Startstellen
bis zur ersten Empfangslücke.** Die Rechnung braucht hier weder einen späteren
ersten COMPA-Dienst noch eine zusätzliche Pause zwischen den Bytes. Sie lässt
auch die zusätzliche E-Buchung und einen gleichzeitigen Z-Korrekturschritt zu.
Für das unveränderte Zielbild gilt die [gesonderte Rechnung](solo_tx_fg_transport.md).

## Was dabei vorausgesetzt ist

- Timer1 arbeitet die reguläre Warteschlange ab. Wie im [Viererversuch](solo_guard.md)
  entfallen Direktfahrt, Stoppen, Pause und ein leerer Auftrag an der geprüften
  Abfrage. Die sieben Verzweigungen werden im neuen Programm erneut geprüft.
- Zeit null ist die Auswahl des verschachtelten TX. Das erste Byte endet während
  dieses TX und RXC0 ist beim TX-RETI sichtbar. Es gibt keinen älteren Rückstand.
  RX bleibt aktiviert und fehlerfrei, der Empfangspuffer hat Platz. Der
  Mindestabstand der Byteenden beträgt 640 Takte.
- Für diese Rechnung dürfen COMPB und Timer0-Überlauf frühestens bei Takt 1.532
  ausgewählt werden. Bis dahin kommen neben RX nur die unten berechneten
  COMPA-Auswahlen infrage. Der autonome Mindestabstand muss einen zweiten
  Dienst ohne erneute Aktivierung ausschließen. Diese Grenzen sind
  Eintrittsbedingungen. Ihre allgemeine Erreichbarkeit auf dem neuen Bild
  ist offen. Die bisherigen Annahmen zu intakten Objekten, Registern,
  Interruptmasken und Stack bleiben bestehen.

## Prüfung im verknüpften Bild

Der [Prüfer](solo_split_paths.py) gleicht das HEX und den Programmtext mit
den erwarteten Werten ab. Er erzeugt die Befehlsliste aus dem ELF erneut.
Die unveränderte Timer1-Inventur erfasst 38.351 Zustände, davon 30.616 in
der ausgewählten Klasse. Die [Z-Prüfung](solo_guard_wake.md) verfolgt hier
8.734 erreichbare IRQ-Befehle. Bei nicht bereitem Z ist die Achse nicht
referenziert. Daher geht 0x1dc16 zu 0x1dc2a.

Die vier Abfragen ab 0xdaf4 und die zwei vor der E-Buchung ab 0x2dcf6
prüfen RXC0. Ab 0x13c46 steht ein weiteres Paar für die Direktfahrt.
An der jeweils folgenden CLI kann TX wegen der Priorität von RX nicht
gewinnen. Bei 0xdaa6 hat bereits COMPA Vorrang. Vor dem betrachteten
TX darf eine frühere RXC0-Abfrage negativ gewesen sein. Erst nach TX
entfällt bis zur ersten Lücke jeder negative Zweig. Das gilt auch
dann, wenn ein anderer zulässiger Dienst eine Öffnung belegt.

Unter 13 möglichen Freigaben bei 0x2f856 gibt es innerhalb der ersten sechs
Auswahlen nur eine Folge aus zwei Schreibvorgängen. Zwischen den Aufrufen
mit Rückkehr nach 0x2de42 und 0x2dee2 bleiben Interrupts gesperrt. Die
Rechnung lässt eine erste COMPA überall zu, eine zweite frühestens an der
ersten Öffnung nach einer möglichen erneuten Freigabe. Die [Vektorkosten](solo_guard_vectors.py)
betragen einschließlich Eintritt und Rückkehr höchstens 84 Takte für TX,
248 für COMPA und 82 für RX. Die UDR0-Lesung endet spätestens 33 Takte
nach Auswahl von RX.

| Geprüfte Größe | Ergebnis |
|---|---:|
| Startkontexte | 17.757 |
| Verschiedene Befehlsadressen | 2.653 |
| Unterschiedliche Folgen mit Freigabeindex nach Entfernung kürzerer gleichartiger Wege | 583 |
| Feste Verteilungen der COMPA-Auswahlen zur Gegenprüfung | 4.178 |
| Späteste erste / zweite / dritte UDR0-Lesung | 1.235 / 1.328 / 1.411 Takte |
| Spätestes erforderliches RX-Ende | 1.460 Takte |

Die erste Lesung hat damit mindestens 45 Takte Abstand zur Grenze von 1.280.
Lesung Nummer n muss vor Byteende n+2 liegen, das RX-Ende für die Lücke vor
Byteende n+1. Gleichheit reicht in beiden Fällen nicht. Die rekursive Rechnung
und die festen Verteilungen stimmen auch für alle Maxima überein.

Ohne die Z-Bedingung reichen die Grenzen bei 0xda94, 0xdeea und 0xdeec
nicht. Bei beliebig früher zweiter COMPA trotz später Freigabe bleiben
0x2dcf0 und 0x2dcf4 offen. Beides sind Gegenproben der Abschätzung.

## Wiederholung

Nach dem [lokalen Bau](solo_split.md#wiederholung) mit exportiertem OBJDUMP ausführen.

```sh
python3 -B "$R/solo_split_paths.py" "$CURRENT" "$g/double"
```

Der Nachweis endet an der ersten Lücke innerhalb des alten Timer1. Spätere
Byteenden, andere Störer, Puffergrenzen und die gemeinsame Antwortzeit
mit der Bewegung sind gesondert zu prüfen. `releaseProof=False`.
