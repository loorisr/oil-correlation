"""Corrélation Brent / prix à la pompe en France, par année et par réseau."""
from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle
from matplotlib.ticker import FuncFormatter

ROOT = Path(__file__).parent
OUT = ROOT / "figures"
INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
RESEAUX = {"total": ("TotalEnergies", "#257de0"), "supermarche": ("Supermarchés", "#f47230")}
CONSO = {"gazole": ("Diesel", "#6a4ce2"), "essence": ("Essence", "#00b894")}
CARBURANTS = {"essence": "Essence (SP95-E10)", "gazole": "Diesel (gazole)"}
MOIS = ("janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc.")
ANNEES = ("2024", "2025", "2026")
FOND = dict(facecolor="white", edgecolor="none", pad=1.5)  # masque la grille ; zorder 1.5 garde la note sous les courbes
SOURCES = (
    "Sources : prix-carburants.gouv.fr (prix déclarés), EIA via FRED (Brent), BCE (euro/dollar). Enseignes : Chiffrex (chiffrex.fr),\n"
    "d'après OpenStreetMap – © les contributeurs d'OpenStreetMap, ODbL. Prix TTC, moyenne des stations, hors autoroutes."
)
SOURCE_CONSO = (
    "\nConsommation : livraisons de carburants routiers, CPDP publiées par Ufip Énergies et Mobilités "
    "(janv., févr. et déc. 2024 déduits des variations\n"
    "sur un an ; déc. 2025 : répartition essence/diesel estimée)."
)

plt.rcParams.update({
    "font.family": ["Inter", "DejaVu Sans"], "font.size": 12, "text.color": INK,
    "axes.edgecolor": AXIS, "axes.labelcolor": INK2, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "axes.axisbelow": True, "grid.color": GRID, "grid.linewidth": 0.8,
    "xtick.color": INK2, "ytick.color": INK2, "xtick.major.size": 0, "ytick.major.size": 0,
    "savefig.dpi": 200, "figure.facecolor": "white",
})


def fr(x, n=2):
    return f"{x:.{n}f}".replace(".", ",")


def euros(ax):
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{fr(v)} €"))


def legende(fig, y, **kw):
    handles = [Line2D([], [], color=c, label=n, **kw) for n, c in RESEAUX.values()]
    fig.legend(handles=handles, loc="upper left", bbox_to_anchor=(0.045, y), ncol=2, frameon=False,
               fontsize=13, handletextpad=0.5, columnspacing=1.6, borderpad=0, borderaxespad=0, handlelength=1.2)


def hebdo(d):
    """Moyennes hebdomadaires calculées sur les seuls jours où le Brent est coté."""
    cols = ["brent_eur"] + [f"{c}_{r}" for c in CARBURANTS for r in RESEAUX]
    d = d.dropna(subset=["brent_eur"])
    return pd.concat({a: d.loc[a, cols].resample("W-FRI").mean().dropna() for a in ANNEES})


def fig_correlation(w):
    fig, axes = plt.subplots(len(ANNEES), 2, figsize=(11, 16))
    fig.subplots_adjust(left=0.085, right=0.975, top=0.85, bottom=0.085, hspace=0.45, wspace=0.2)
    res = []
    for i, an in enumerate(ANNEES):
        for j, (carb, titre) in enumerate(CARBURANTS.items()):
            ax, s = axes[i, j], w.loc[an]
            ax.set_title(f"{titre} · {an}", loc="left", fontsize=14, fontweight="semibold", pad=34)
            x = s["brent_eur"]
            for k, (r, (nom, coul)) in enumerate(RESEAUX.items()):
                y = s[f"{carb}_{r}"]
                rho, (pente, b) = x.corr(y), np.polyfit(x, y, 1)
                xs = np.array([x.min(), x.max()])
                ax.plot(xs, pente * xs + b, color=coul, lw=2, solid_capstyle="round", zorder=2)
                ax.scatter(x, y, s=46, color=coul, edgecolor="white", linewidth=1, zorder=3)
                x0 = 0.012 + 0.24 * k
                ax.plot(x0, 1.052, "o", color=coul, ms=8, transform=ax.transAxes, clip_on=False)
                ax.text(x0 + 0.03, 1.052, f"r = {fr(rho)}", transform=ax.transAxes, va="center",
                        fontsize=13.5, fontweight="semibold")
                res.append((an, carb, nom, len(y), round(rho, 3), round(100 * pente, 2)))
            euros(ax)
            ax.set_xlabel("Brent, € par baril")
    fig.text(0.045, 0.974, "Baril et prix à la pompe : un lien fort, freiné chez TotalEnergies en 2026",
             fontsize=19, fontweight="bold")
    fig.text(0.045, 0.936, "Chaque point est une semaine. r = corrélation entre le Brent et le prix moyen au litre "
             "(1 = lien parfait).\nLes échelles diffèrent d'un panneau à l'autre.",
             fontsize=12.5, color=INK2, linespacing=1.45)
    legende(fig, 0.922, marker="o", ls="", ms=9)
    fig.text(0.045, 0.02, SOURCES, fontsize=9.5, color=INK2, linespacing=1.5)
    fig.savefig(OUT / "correlation_brent_pompe.png")
    return pd.DataFrame(res, columns=["annee", "carburant", "reseau", "semaines", "r", "centimes_par_euro_de_baril"])


def panneau_conso(ax, conso):
    """Livraisons mensuelles ; le même mois de l'année précédente est rappelé en trait pâle."""
    ax.set_title("Consommation en France, tous réseaux, milliards de litres par mois",
                 loc="left", fontsize=14, fontweight="semibold")
    x = conso.index + pd.Timedelta(days=14)
    for carb, (nom, coul) in CONSO.items():
        y = conso[carb]
        rappel = y.shift(12).dropna()
        ax.plot(rappel.index + pd.Timedelta(days=14), rappel, color=coul, lw=2, alpha=0.35)
        ax.plot(x, y, color=coul, lw=2, marker="o", ms=6, mec="white", mew=1)
        ax.annotate(nom, (x[0], y.iloc[0]), xytext=(-4, 15), textcoords="offset points",
                    fontsize=12.5, fontweight="semibold", ha="left")
        ecart = 100 * (y["2026-10-01"] / y["2025-10-01"] - 1)
        ax.annotate(f"oct. 2026 : {ecart:.0f} % sur un an".replace("-", "−"),
                    (pd.Timestamp("2026-12-27"), y["2026-10-01"]), xytext=(0, -20), textcoords="offset points",
                    fontsize=11.5, color=INK2, ha="right", va="top", bbox=FOND, zorder=1.5)
    ax.annotate("trait pâle : même mois un an plus tôt", (pd.Timestamp("2025-07-15"), conso.loc["2024-07-01", "gazole"]),
                xytext=(0, 10), textcoords="offset points", fontsize=11.5, color=INK2, ha="center", bbox=FOND, zorder=1.5)
    ax.set_ylim(0.7, 3.45)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: fr(v, 1)))


def fig_evolution(d, conso):
    fig, axes = plt.subplots(4, 1, figsize=(11, 15.5), sharex=True)
    fig.subplots_adjust(left=0.085, right=0.965, top=0.888, bottom=0.125, hspace=0.27)
    b = d["brent_eur"].dropna()
    axes[0].plot(b.index, b, color=INK, lw=2)
    axes[0].set_title("Brent, € par baril", loc="left", fontsize=14, fontweight="semibold")
    axes[0].set_ylim(40, None)
    for ax, (carb, titre) in zip(axes[1:3], CARBURANTS.items()):
        for r, (_, coul) in RESEAUX.items():
            ax.plot(d.index, d[f"{carb}_{r}"], color=coul, lw=2)
        ax.set_title(f"{titre}, € par litre", loc="left", fontsize=14, fontweight="semibold")
        euros(ax)
    panneau_conso(axes[3], conso)
    jour = pd.Timestamp("2026-10-01")
    for ax, carb, plafond in ((axes[1], "essence", "1,99 €"), (axes[2], "gazole", "2,25 €")):
        ax.annotate(f"Plafond\n{plafond}", xy=(jour, d.loc[jour, f"{carb}_total"]),
                    xytext=(0, -8), textcoords="offset points", fontsize=11.5, color=INK2,
                    ha="center", va="top", linespacing=1.3, bbox=FOND, zorder=1.5)
    for ax in axes:
        for an in ANNEES[1:]:
            ax.axvline(pd.Timestamp(f"{an}-01-01"), color=AXIS, lw=1)
        ax.set_xlim(d.index[0], d.index[-1])
    axes[-1].xaxis.set_major_locator(mdates.MonthLocator(bymonth=(1, 4, 7, 10)))
    axes[-1].xaxis.set_major_formatter(FuncFormatter(
        lambda v, _: (lambda t: MOIS[t.month - 1] + (f"\n{t.year}" if t.month == 1 else ""))(mdates.num2date(v))))
    for t in axes[-1].get_xticklabels():
        t.set_ha("left")
    fig.text(0.045, 0.973, "En 2026, les supermarchés suivent le baril, TotalEnergies bute sur son plafond",
             fontsize=19, fontweight="bold")
    fig.text(0.045, 0.951, "Prix quotidiens et consommation mensuelle en France, de 2024 à 2026", fontsize=12.5, color=INK2)
    legende(fig, 0.937, lw=2.5)
    fig.text(0.045, 0.02, SOURCES + SOURCE_CONSO, fontsize=9.5, color=INK2, linespacing=1.5)
    fig.savefig(OUT / "evolution_brent_pompe.png")


def fig_tableau(t, carb, titre, fichier):
    """Prix mensuel par enseigne ; la teinte donne l'écart à la moyenne des enseignes du mois."""
    t = t[t["carburant"] == carb]
    petroliers = ["TotalEnergies", "Esso", "Avia", "Eni"]
    supers = ["E.Leclerc", "Intermarché", "Carrefour", "Système U", "Auchan"]
    prix = t[petroliers + supers]
    ecart = prix.sub(prix.mean(axis=1), axis=0)
    teinte = LinearSegmentedColormap.from_list("ecart", ["#6aabf1", "#f7f7f7", "#f19a9a"])
    borne = 0.12  # €/L ; au-delà, teinte maximale

    fig = plt.figure(figsize=(11, 15))
    ax = fig.add_axes([0.045, 0.075, 0.915, 0.8])
    ax.axis("off")
    x0 = [0, 0.85, 1.95] + [3.0 + k + 0.15 * (k >= len(petroliers)) for k in range(len(prix.columns))]
    fin = x0[-1] + 1
    ax.set_xlim(0, fin)
    ax.set_ylim(len(t) + 1.0, -2.0)
    for noms, k in (("Pétroliers", 3), ("Supermarchés", 3 + len(petroliers))):
        ax.text(x0[k], -1.45, noms, fontsize=11.5, color=INK2, va="center")
    for x, nom in zip(x0[2:], ["Brent\n€/baril", *prix.columns]):
        ax.text(x + 0.48, -0.55, nom, fontsize=10.5, fontweight="semibold", ha="center", va="center")
    ligne = 0
    for k, mois in enumerate(t.index):
        an, m = mois.split("-")
        if m == "01":
            ligne = k + 0.5 * ANNEES.index(an)
            ax.text(x0[0], ligne + 0.5, an, fontsize=12.5, fontweight="bold", va="center")
        y = k + 0.5 * ANNEES.index(an)
        ax.text(x0[1], y + 0.5, MOIS[int(m) - 1], fontsize=11.5, color=INK2, va="center")
        ax.text(x0[2] + 0.48, y + 0.5, fr(t["brent_eur"].iloc[k], 0), fontsize=11.5, color=INK2, ha="center", va="center")
        mini = prix.iloc[k].min()
        for x, nom in zip(x0[3:], prix.columns):
            v, e = prix[nom].iloc[k], ecart[nom].iloc[k]
            ax.add_patch(Rectangle((x, y), 0.97, 0.94, lw=0, facecolor=teinte(0.5 + np.clip(e / borne, -1, 1) / 2)))
            ax.text(x + 0.485, y + 0.49, fr(v, 3), fontsize=11.5, ha="center", va="center",
                    fontweight="bold" if v == mini else "normal")
    fig.text(0.045, 0.968, titre, fontsize=19, fontweight="bold")
    fig.text(0.045, 0.927, "Prix moyen TTC par mois, en € par litre. En gras : l'enseigne la moins chère du mois.\n"
             "Décembre 2026 : jusqu'au 27.", fontsize=12.5, color=INK2, linespacing=1.45)
    for k, (c, nom) in enumerate((("#6aabf1", "moins cher que la moyenne des enseignes"), ("#f19a9a", "plus cher"))):
        x = 0.045 + 0.36 * k
        fig.patches.append(Rectangle((x, 0.9), 0.022, 0.011, facecolor=c, transform=fig.transFigure))
        fig.text(x + 0.03, 0.9055, nom, fontsize=12, va="center")
    fig.text(0.045, 0.022, SOURCES, fontsize=9.5, color=INK2, linespacing=1.5)
    fig.savefig(OUT / fichier)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    d = pd.read_csv(ROOT / "data" / "prix_quotidiens.csv", index_col=0, parse_dates=True)
    t = fig_correlation(hebdo(d))
    t.to_csv(ROOT / "data" / "correlations.csv", index=False)
    print(t.to_string(index=False))
    conso = pd.read_csv(ROOT / "data" / "livraisons_mensuelles.csv", index_col="mois", parse_dates=True)
    fig_evolution(d, conso)
    t = pd.read_csv(ROOT / "data" / "prix_mensuels_enseignes.csv", index_col="mois")
    fig_tableau(t, "essence", "Essence (SP95-E10) : prix par mois et par enseigne", "tableau_essence.png")
    fig_tableau(t, "gazole", "Diesel (gazole) : prix par mois et par enseigne", "tableau_diesel.png")
