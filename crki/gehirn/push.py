from dataclasses import dataclass
from crki.karten import karte

UNBEKANNT_BILLIGSTE = 1


@dataclass(frozen=True)
class Bewertung:
    pushen: bool
    grund: str


def billigste_verteidigung(gegner):
    hand = gegner.moegliche_hand()
    if hand is None:
        bekannt = [karte(k) for k in gegner.deck if k not in gegner.gesperrt and karte(k).verteidigt]
        unbekannt = len(gegner.deck) < 8
        kosten = [k.kosten for k in bekannt] + ([UNBEKANNT_BILLIGSTE] if unbekannt else [])
    else:
        kosten = [karte(k).kosten for k in hand if karte(k).verteidigt]
    return min(kosten, default=None)


def bewerte(mein, gegner, wincon, laufzeit):
    kosten = karte(wincon).kosten
    if mein < kosten:
        return Bewertung(False, "zu wenig Elixier")
    bei_ankunft = gegner.elixier_in(laufzeit)
    billigste = billigste_verteidigung(gegner)
    if billigste is None or billigste > bei_ankunft:
        return Bewertung(True, "Gegner kann nicht verteidigen, Schaden sicher")
    if mein - kosten >= bei_ankunft + 2:
        return Bewertung(True, "Elixiervorteil")
    return Bewertung(False, "Gegner kann verteidigen")
