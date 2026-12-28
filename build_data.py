"""Prix quotidiens moyens à la pompe par réseau (TotalEnergies / supermarchés) + Brent.

Produit data/prix_quotidiens.csv. Les fichiers bruts sont mis en cache dans data/raw/.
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
YEARS = (2025, 2026)
# L'année précédente amorce les stations qui n'ont pas changé leur prix début janvier.
ARCHIVES = (YEARS[0] - 1, *YEARS)
SOURCES = {
    **{f"{y}.zip": f"https://donnees.roulez-eco.fr/opendata/annee/{y}" for y in ARCHIVES},
    "brent.csv": "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DCOILBRENTEU&cosd=2024-11-01",
    "usd.csv": "https://data-api.ecb.europa.eu/service/data/EXR/D.USD.EUR.SP00.A?startPeriod=2024-11-01&format=csvdata",
    "enseignes.csv": "https://www.data.gouv.fr/api/1/datasets/r/0207ded0-2d19-47af-b1a6-62915ec1b721",
}
FUELS = {"Gazole": "gazole", "E10": "essence"}  # essence = SP95-E10

TOTAL = {"TotalEnergies", "TotalEnergies Access", "Total Contact", "Total", "Total Access"}
SUPERMARCHES = (
    "Intermarché", "Carrefour", "Système U", "Super U", "Hyper U", "U Express", "E.Leclerc",
    "Leclerc", "Auchan", "Netto", "Match", "Supermarché Match", "Casino", "Géant", "Monoprix",
    "Cora", "Colruyt", "Costco", "bi1", "G20", "Spar", "Maximarché", "Lidl", "Aldi", "Leader Price",
)

# Un prix déclaré reste valable tant qu'il n'est pas modifié ; au-delà de ce délai
# sans nouvelle déclaration, la station sort de la moyenne.
MAX_AGE_DAYS = 30


def download(name):
    path = RAW / name
    if not path.exists():
        req = urllib.request.Request(SOURCES[name], headers={"User-Agent": "Mozilla/5.0"})
        tmp = path.with_suffix(".part")
        with urllib.request.urlopen(req, timeout=300) as r, open(tmp, "wb") as f:
            while chunk := r.read(1 << 20):
                f.write(chunk)
        tmp.rename(path)


def reseau(nom):
    if nom in TOTAL:
        return "total"
    if not isinstance(nom, str):
        return None
    nom = nom.removeprefix("Station service ")
    if any(nom == s or nom.startswith(s + " ") for s in SUPERMARCHES):
        return "supermarche"
    return None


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


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor() as ex:
        list(ex.map(download, SOURCES))
    with ProcessPoolExecutor() as ex:
        px = pd.concat(ex.map(parse, ARCHIVES))

    ref = pd.read_csv(RAW / "enseignes.csv")
    ref["reseau"] = ref["nom_normalise"].map(reseau)
    px = px.merge(ref[["id_station_officiel", "reseau"]], left_on="id", right_on="id_station_officiel")
    px = px.dropna(subset=["reseau"])

    start = pd.Timestamp(f"{YEARS[0]}-01-01")
    px = px[px["date"] >= start - pd.Timedelta(days=MAX_AGE_DAYS)]
    days = pd.date_range(px["date"].min(), px["date"].max())
    out = {}
    for (res, carb), g in px.groupby(["reseau", "carburant"]):
        m = g.pivot_table(index="date", columns="id", values="prix", aggfunc="last").reindex(days)
        # Saisies aberrantes : écart de plus de 30 % à la médiane du jour du réseau.
        med = m.ffill(limit=MAX_AGE_DAYS).median(axis=1)
        ratio = m.div(med, axis=0)
        m = m.where((ratio > 0.7) & (ratio < 1.3)).ffill(limit=MAX_AGE_DAYS)
        out[f"{carb}_{res}"] = m.mean(axis=1).round(4)
        out[f"n_{carb}_{res}"] = m.notna().sum(axis=1)
    df = pd.DataFrame(out).loc[start:]

    brent = pd.read_csv(RAW / "brent.csv", index_col=0, parse_dates=True).iloc[:, 0]
    usd = pd.read_csv(RAW / "usd.csv", index_col="TIME_PERIOD", parse_dates=True)["OBS_VALUE"]
    brent = pd.to_numeric(brent, errors="coerce").dropna()
    df.insert(0, "brent_usd", brent.reindex(df.index))
    fx = usd.reindex(usd.index.union(brent.index)).ffill()
    df.insert(1, "brent_eur", (brent / fx.reindex(brent.index)).round(2).reindex(df.index))

    df.index.name = "date"
    df.to_csv(ROOT / "data" / "prix_quotidiens.csv")
    print(df.iloc[[0, 45, 180, 364, 365, 450, 600, -6, -1]].T.to_string(), file=sys.stderr)


if __name__ == "__main__":
    main()
