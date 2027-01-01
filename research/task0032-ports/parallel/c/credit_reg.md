# Wie viele Byteenden bleiben beim Reglereintritt nach M105?

**16 sind bei N58 keine Folge des Fünferkredits.** Selbst mit 67
vollständig gesendeten Statusbytes hinter dem LF der Quittung lässt
die Drahtrechnung noch 21 zu. Bei den drei späteren M105 reichen
dieselben 67 Bytes für höchstens 16. Bei N58 hilft zusätzlich
der Abstand vom Kredit für M105 zu seinem ersten Startbit.

## Eingang für A und D

Im [gepufferten V1-Modell](../../joint/solo_host_avr.py) ist die
Zeichendauer f = 640 Takte bei 16 MHz. Fünf offene Pakete benötigen
höchstens 95 der 127 Kreditbytes. Nur das vollständige nummerierte
ok zählt. Start von Nᵢ bei max(Ende Nᵢ₋₁, aᵢ₋₅ + f), mit aᵢ als
Ende des LF von ok i. Die [Modellreaktion](../../solo_endpoint_binary.py)
ist keine USB-Messung. Hier gelten geordnete gesunde Quittungen,
keine Wiederholung und keine zusätzliche Pause ab dem jeweils
betrachteten Start. Die erste Pause vor M105 darf bei freiem Start
beliebig lang sein.

m ist die Nummer des M105, S sein erstes Startbit, A = aₘ und R
der Reglereintritt. E ist das Ende von Nₘ₊₅. Gezählt werden die n
Enden **strikt nach R** bis E. Eine schon offene RX-Aufnahme bleibt
gesondert zu prüfen. Aus R ≥ A + gf ergibt sich folgende Obergrenze.
Eine Kreditbindung bedeutet, dass der zugehörige Start genau auf
aᵢ₋₅ + f fällt und die Folge danach der obigen Regel folgt.

| M105 | g | Kreditbindung bei m bis m+5 | Bindung beim Vorgänger m−1 | Freier Start S |
|---|---:|---:|---:|---:|
| N58 | 67 | 1 | 13 | 21 |
| N109, N160, N211 | 67 | 0 | 3 | 16 |
| N58 | 49 | 19 | 31 | 39 |
| N109, N160, N211 | 49 | 11 | 21 | 34 |
| N58 | 1 | 67 | 79 | 87 |
| N109, N160, N211 | 1 | 59 | 69 | 82 |

Bei R seien B Bytes **hinter** der Quittung von m bereits für TX
veröffentlicht und höchstens U Bytes insgesamt in Ring, UDR und
Schieber noch nicht fertig gesendet. Bei B > U gilt g = B − U als
Untergrenze. Beispielsweise ergeben 15 Ringbytes plus höchstens zwei
Hardwarebytes bei B = 84, 66 oder 18 die drei Tabellenfälle. Die
[Beispielausgaben](windows_ack.md) sind ein Temperaturbericht mit
66 Bytes und busy mit 18. Reihenfolge und Länge bei R müssen aus
derselben Fahrt kommen. Bei B ≤ U ist selbst A ≤ R separat zu prüfen.

## Herleitung und Grenzfälle

Lᵢ ist die Paketlänge, Kᵢ die Länge von ok i mit CRLF. Vom Kredit für
m+j bis E sind noch die Pakete ab m+j zu senden. Von seinem LF bis A
müssen mindestens die nachfolgenden Quittungen bis m übertragen sein.
Ausmultiplizieren der Startregel liefert für die einzelnen Kredite
die Terme Cⱼ = 1 + Σ Lᵢ (i = m+j bis m+5) − Σ Kᵢ (i = m+j−4 bis m).
Bei Bindung ab j gilt E − A ≤ f × max(Cⱼ, …, C₅), auch wenn ein
späterer Kredit erneut verzögert. Für N58 sind C₋₁ bis C₅ der Reihe
nach 80, 68, 68, 56, 44, 32, 20. Bei freiem S ersetzt
Σ Lᵢ (m bis m+5) − (A−S)/f den Anfangsterm neben C₁ bis C₅.
Wegen A−S ≥ (Lₘ + Kₘ)f ist dieser Term höchstens 88 bzw. 83.
Ist E > R, gilt n ≤ ⌈(E−R)/f⌉, sonst n = 0.

* N58 mit g = 67 und n > 16 verlangt eine ununterbrochene Folge
  ab S, R−S < 55.040 und A−S < 12.160. Für S ≤ a₅₃ + f + 9.600
  folgt bereits n ≤ 16, denn der zusätzliche Abstand erhöht C₀
  um höchstens 15. Der Prüfer erreicht
  mit 9.601 Takten 17 Enden. Auch A−S = 12.159 statt 12.160 kann
  genau diesen Unterschied ergeben. Das sind reine Drahtfolgen.
* Zusätzliche Hostpausen nach einem verwendeten Start verschieben
  die obere Schranke für E höchstens um ihre Summe. Bei R ≥ A + f
  sind alle betrachteten Kredite verfügbar. Ohne weitere Hostpause
  ist dann für n > 0 die erste Phase samt Pausen Z = E−R−(n−1)f
  höchstens 640. Allgemein reicht Z ≤ f + max(0, A+f−R) zuzüglich
  weiterer Hostpausen. Ein Takt Pause kann bei N216 Z auf 641 heben.
* Ist bei der TX-Auswahl s die Quittung für m+1 noch vollständig
  unveröffentlicht, kann m+6 frühestens bei s + (Kₘ₊₁+1)f starten.
  Das sind +5.120 bzw. +5.760, bereits hinter Ds [bedingter Grenze
  von 4.084](https://github.com/Nibbels/Repetier-Firmware/blob/7bc28a6004bb531f66d9b732378776d3b13ee9c2/research/task0032-ports/parallel/d/x_pair.md#abschluss-auf-f37aed6b).
  Bei vorgezogener Quittung ist ihr tatsächliches LF nötig.

Für [Ds produktiven X-Weg](https://github.com/Nibbels/Repetier-Firmware/blob/7bc28a6004bb531f66d9b732378776d3b13ee9c2/research/task0032-ports/parallel/d/x_required.md#restzahl-auf-f37aed6b)
verlangen 16 bzw. 17 Enden bei Z ≤ 640 unter den dortigen Annahmen
6.529 bzw. 7.087 eigene Takte bis zur Heiz-CLI für höchstens zwei
Enden nach s. [As vier gemessene Enden](https://github.com/Nibbels/Repetier-Firmware/blob/fd2a440b35046fb747cb38e318a848c4638519a1/research/task0032-ports/parallel/a/reloc_grant.md)
und 6.704 Takte auf dem Leerlaufweg belegen keine allgemeine Reglerzeit.

[Prüfer](credit_reg.py) ab research/task0032-ports mit CPython und
aktiven Assertions über `python3 -B -m parallel.c.credit_reg`. Direkte
Sendefolgen für alle sieben Kreditpositionen und alle 640 Phasen je
Tabellenfall. Keine Aussage über andere Serverfenster oder über die
Erreichbarkeit der Grenzfälle ab Reset.
