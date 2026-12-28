"""Prix quotidiens moyens à la pompe par réseau (TotalEnergies / supermarchés) + Brent.

Produit data/prix_quotidiens.csv et data/prix_mensuels_enseignes.csv. Les fichiers bruts sont mis en cache dans data/raw/.
"""
import sys
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).parent
RAW = ROOT / "data" / "raw"
YEARS = (2024, 2025, 2026)
# L'année précédente amorce les stations qui n'ont pas changé leur prix début janvier.
ARCHIVES = (YEARS[0] - 1, *YEARS)
SOURCES = {
    **{f"{y}.zip": f"https://donnees.roulez-eco.fr/opendata/annee/{y}" for y in ARCHIVES},
    "brent.csv": f"https://fred.stlouisfed.org/graph/fredgraph.csv?id=DCOILBRENTEU&cosd={ARCHIVES[0]}-11-01",
    "usd.csv": f"https://data-api.ecb.europa.eu/service/data/EXR/D.USD.EUR.SP00.A?startPeriod={ARCHIVES[0]}-11-01&format=csvdata",
    "enseignes.csv": "https://www.data.gouv.fr/api/1/datasets/r/0207ded0-2d19-47af-b1a6-62915ec1b721",
}
FUELS = {"Gazole": "gazole", "E10": "essence"}  # essence = SP95-E10

TOTAL = {"TotalEnergies", "TotalEnergies Access", "Total Contact", "Total", "Total Access"}
SUPERMARCHES = (
    "Intermarché", "Carrefour", "Système U", "Super U", "Hyper U", "U Express", "E.Leclerc",
    "Leclerc", "Auchan", "Netto", "Match", "Supermarché Match", "Casino", "Géant", "Monoprix",
    "Cora", "Colruyt", "Costco", "bi1", "G20", "Spar", "Maximarché", "Lidl", "Aldi", "Leader Price",
)

# Enseignes du tableau mensuel : celles qui ont au moins 100 stations de gazole hors autoroutes.
# Toutes les formules d'une marque sont regroupées (Carrefour Market, Esso Express...).
ENSEIGNES = {
    "TotalEnergies": tuple(TOTAL),
    "Esso": ("Esso",),
    "Avia": ("Avia", "AVIA"),
    "Eni": ("Eni",),
    "E.Leclerc": ("E.Leclerc", "Leclerc"),
    "Intermarché": ("Intermarché",),
    "Carrefour": ("Carrefour",),
    "Système U": ("Système U", "Super U", "Hyper U", "U Express"),
    "Auchan": ("Auchan",),
}

# Un prix déclaré reste valable tant qu'il n'est pas modifié ; au-delà de ce délai
# sans nouvelle déclaration, la station sort de la moyenne.
MAX_AGE_DAYS = 30


def download(name):
    path = RAW / name
    if not path.exists():
        tmp = path.with_suffix(".part")
        with urllib.request.urlopen(SOURCES[name], timeout=60) as r, open(tmp, "wb") as f:
            while chunk := r.read(1 << 20):
                f.write(chunk)
        tmp.rename(path)


def est_marque(nom, marques):
    if not isinstance(nom, str):
        return False
    nom = nom.removeprefix("Station service ")
    return any(nom == m or nom.startswith(m + " ") for m in marques)


def reseau(nom):
    if nom in TOTAL:
        return "total"
    return "supermarche" if est_marque(nom, SUPERMARCHES) else None


def enseigne(nom):
    return next((e for e, marques in ENSEIGNES.items() if est_marque(nom, marques)), None)


def parse(year):
    """Dernier prix déclaré par jour, station et carburant (hors autoroutes)."""
    rows = []
    with zipfile.ZipFile(RAW / f"{year}.zip") as z, z.open(z.namelist()[0]) as f:
        for _, el in ET.iterparse(f):
            if el.tag != "pdv":
                continue
            if el.get("pop") != "A":
                sid = int(el.get("id"))
                rows += [
                    (sid, FUELS[p.get("nom")], p.get("maj"), float(p.get("valeur")))
                    for p in el.findall("prix")
                    if p.get("nom") in FUELS and p.get("valeur")
                ]
            el.clear()
    d = pd.DataFrame(rows, columns=["id", "carburant", "maj", "prix"])
    d["maj"] = pd.to_datetime(d["maj"])
    d["date"] = d["maj"].dt.normalize()
    return d.sort_values("maj").groupby(["carburant", "id", "date"], as_index=False)["prix"].last()


def moyennes(px, colonne, days):
    """Prix moyen et nombre de stations par jour, pour chaque (groupe, carburant)."""
    prix, stations = {}, {}
    for cle, g in px.dropna(subset=[colonne]).groupby([colonne, "carburant"]):
        m = g.pivot_table(index="date", columns="id", values="prix", aggfunc="last").reindex(days)
        # Saisies aberrantes : écart de plus de 30 % à la médiane du jour du groupe.
        med = m.ffill(limit=MAX_AGE_DAYS).median(axis=1)
        ratio = m.div(med, axis=0)
        m = m.where((ratio > 0.7) & (ratio < 1.3)).ffill(limit=MAX_AGE_DAYS)
        prix[cle], stations[cle] = m.mean(axis=1), m.notna().sum(axis=1)
    return prix, stations


def tableau_mensuel(px, days, start, brent_eur):
    """Une ligne par mois et carburant : Brent, prix moyen et nombre de stations par enseigne."""
    prix, stations = moyennes(px, "enseigne", days)
    blocs = []
    for carb in FUELS.values():
        t = pd.DataFrame({e: prix[e, carb] for e in ENSEIGNES}).loc[start:].resample("MS").mean().round(3)
        n = pd.DataFrame({f"n_{e}": stations[e, carb] for e in ENSEIGNES}).loc[start:].resample("MS").mean()
        t.insert(0, "brent_eur", brent_eur.resample("MS").mean().round(1))
        t = t.join(n.round().astype(int))
        t.insert(0, "carburant", carb)
        blocs.append(t)
    t = pd.concat(blocs)
    t.index = t.index.strftime("%Y-%m")
    t.index.name = "mois"
    t.to_csv(ROOT / "data" / "prix_mensuels_enseignes.csv")


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor() as ex:
        list(ex.map(download, SOURCES))
    with ProcessPoolExecutor() as ex:
        px = pd.concat(ex.map(parse, ARCHIVES))

    ref = pd.read_csv(RAW / "enseignes.csv")
    ref["reseau"] = ref["nom_normalise"].map(reseau)
    ref["enseigne"] = ref["nom_normalise"].map(enseigne)
    px = px.merge(ref[["id_station_officiel", "reseau", "enseigne"]], left_on="id", right_on="id_station_officiel")

    start = pd.Timestamp(f"{YEARS[0]}-01-01")
    px = px[px["date"] >= start - pd.Timedelta(days=MAX_AGE_DAYS)]
    days = pd.date_range(px["date"].min(), px["date"].max())
    out = {}
    prix, stations = moyennes(px, "reseau", days)
    for res, carb in prix:
        out[f"{carb}_{res}"] = prix[res, carb].round(4)
        out[f"n_{carb}_{res}"] = stations[res, carb]
    df = pd.DataFrame(out).loc[start:]

    brent = pd.read_csv(RAW / "brent.csv", index_col=0, parse_dates=True).iloc[:, 0]
    usd = pd.read_csv(RAW / "usd.csv", index_col="TIME_PERIOD", parse_dates=True)["OBS_VALUE"]
    brent = pd.to_numeric(brent, errors="coerce").dropna()
    df.insert(0, "brent_usd", brent.reindex(df.index))
    fx = usd.reindex(usd.index.union(brent.index)).ffill()
    df.insert(1, "brent_eur", (brent / fx.reindex(brent.index)).round(2).reindex(df.index))

    df.index.name = "date"
    df.to_csv(ROOT / "data" / "prix_quotidiens.csv")
    tableau_mensuel(px, days, start, df["brent_eur"])
    print(df.iloc[::90].T.to_string(), file=sys.stderr)


if __name__ == "__main__":
    main()
