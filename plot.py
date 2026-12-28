"""Corrélation Brent / prix à la pompe en France, par année et par réseau."""
from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.ticker import FuncFormatter

ROOT = Path(__file__).parent
OUT = ROOT / "figures"
INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
RESEAUX = {"total": ("TotalEnergies", "#257de0"), "supermarche": ("Supermarchés", "#f47230")}
CARBURANTS = {"essence": "Essence (SP95-E10)", "gazole": "Diesel (gazole)"}
ANNEES = ("2025", "2026")
SOURCES = (
    "Sources : prix-carburants.gouv.fr (prix déclarés), EIA via FRED (Brent), BCE (euro/dollar). Enseignes : Chiffrex (chiffrex.fr),\n"
    "d'après OpenStreetMap – © les contributeurs d'OpenStreetMap, ODbL. Prix TTC, moyenne des stations, hors autoroutes."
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
    fig, axes = plt.subplots(2, 2, figsize=(11, 11.6))
    fig.subplots_adjust(left=0.085, right=0.975, top=0.79, bottom=0.115, hspace=0.42, wspace=0.2)
    res = []
    for i, (carb, titre) in enumerate(CARBURANTS.items()):
        for j, an in enumerate(ANNEES):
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
    fig.text(0.045, 0.965, "Baril et prix à la pompe : un lien fort, freiné chez TotalEnergies en 2026",
             fontsize=19, fontweight="bold")
    fig.text(0.045, 0.912, "Chaque point est une semaine. r = corrélation entre le Brent et le prix moyen au litre "
             "(1 = lien parfait).\nLes échelles diffèrent d'un panneau à l'autre.",
             fontsize=12.5, color=INK2, linespacing=1.45)
    legende(fig, 0.893, marker="o", ls="", ms=9)
    fig.text(0.045, 0.025, SOURCES, fontsize=9.5, color=INK2, linespacing=1.5)
    fig.savefig(OUT / "correlation_brent_pompe.png")
    return pd.DataFrame(res, columns=["annee", "carburant", "reseau", "semaines", "r", "centimes_par_euro_de_baril"])


def fig_evolution(d):
    fig, axes = plt.subplots(3, 1, figsize=(11, 11.6), sharex=True)
    fig.subplots_adjust(left=0.085, right=0.965, top=0.855, bottom=0.115, hspace=0.27)
    b = d["brent_eur"].dropna()
    axes[0].plot(b.index, b, color=INK, lw=2)
    axes[0].set_title("Brent, € par baril", loc="left", fontsize=14, fontweight="semibold")
    axes[0].set_ylim(40, None)
    for ax, (carb, titre) in zip(axes[1:], CARBURANTS.items()):
        for r, (_, coul) in RESEAUX.items():
            ax.plot(d.index, d[f"{carb}_{r}"], color=coul, lw=2)
        ax.set_title(f"{titre}, € par litre", loc="left", fontsize=14, fontweight="semibold")
        euros(ax)
    jour = pd.Timestamp("2026-10-01")
    for ax, carb, plafond in ((axes[1], "essence", "1,99 €"), (axes[2], "gazole", "2,25 €")):
        ax.annotate(f"Plafond\nTotalEnergies\n{plafond}", xy=(jour, d.loc[jour, f"{carb}_total"]),
                    xytext=(0, -8), textcoords="offset points", fontsize=11.5, color=INK2,
                    ha="center", va="top", linespacing=1.3)
    for ax in axes:
        ax.axvline(pd.Timestamp("2026-01-01"), color=AXIS, lw=1)
        ax.set_xlim(d.index[0], d.index[-1])
    mois = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]
    axes[-1].xaxis.set_major_locator(mdates.MonthLocator(bymonth=(1, 4, 7, 10)))
    axes[-1].xaxis.set_major_formatter(FuncFormatter(
        lambda v, _: (lambda t: mois[t.month - 1] + (f"\n{t.year}" if t.month == 1 else ""))(mdates.num2date(v))))
    for t in axes[-1].get_xticklabels():
        t.set_ha("left")
    fig.text(0.045, 0.965, "En 2026, les supermarchés suivent le baril, TotalEnergies bute sur son plafond",
             fontsize=19, fontweight="bold")
    fig.text(0.045, 0.936, "Prix quotidiens en France, 2025 et 2026", fontsize=12.5, color=INK2)
    legende(fig, 0.918, lw=2.5)
    fig.text(0.045, 0.025, SOURCES, fontsize=9.5, color=INK2, linespacing=1.5)
    fig.savefig(OUT / "evolution_brent_pompe.png")


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    d = pd.read_csv(ROOT / "data" / "prix_quotidiens.csv", index_col=0, parse_dates=True)
    t = fig_correlation(hebdo(d))
    t.to_csv(ROOT / "data" / "correlations.csv", index=False)
    print(t.to_string(index=False))
    fig_evolution(d)
