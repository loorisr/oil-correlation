# oil-correlation

Corrélation entre le prix du baril (Brent) et les prix de l'essence (SP95-E10) et du diesel (gazole)
en France, de 2024 à 2026, en séparant les stations TotalEnergies et celles des supermarchés, et consommation mensuelle d'essence et de diesel.

![Corrélation](figures/correlation_brent_pompe.png)
![Évolution](figures/evolution_brent_pompe.png)

Prix par mois et par enseigne (`data/prix_mensuels_enseignes.csv`) :

![Essence](figures/tableau_essence.png)
![Diesel](figures/tableau_diesel.png)

## Relancer

```
pip install -r requirements.txt
python3 build_data.py   # télécharge les sources dans data/raw/ (vider ce dossier pour actualiser)
python3 plot.py         # écrit figures/*.png et data/correlations.csv
```

## Méthode

- Prix d'une station : dernier prix déclaré, conservé 30 jours au plus. Prix d'un réseau : moyenne simple des
  stations, sans pondération par les volumes. Autoroutes exclues ; écarts de plus de 30 % à la médiane écartés.
- Brent converti en euros au taux BCE du jour. Corrélation de Pearson sur les moyennes hebdomadaires de la même
  semaine, calculées sur les jours de cotation du Brent.
- TotalEnergies : enseignes TotalEnergies, TotalEnergies Access et Total Contact. Supermarchés : Intermarché,
  Carrefour, Système U, E.Leclerc, Auchan, Netto, etc. (liste dans `build_data.py`).
- Tableau par enseigne : enseignes d'au moins 100 stations de gazole hors autoroutes, toutes formules regroupées
  (Carrefour Market, Esso Express...). Le mois est la moyenne des prix moyens quotidiens. Les colonnes `n_` du CSV
  donnent le nombre moyen de stations.
- L'enseigne est celle connue fin 2026 : une station qui a changé d'enseigne depuis 2024 est classée sous l'actuelle.
- Consommation : livraisons mensuelles de carburants routiers, tous réseaux (pas de détail par enseigne).
  `data/livraisons_mensuelles.csv` est saisi à partir des communiqués mensuels d'Ufip Énergies et Mobilités
  et se complète à la main. Quand le volume par carburant n'est pas publié, il vient du total et de la part du
  gazole. Janvier, février et décembre 2024 sont déduits des variations sur un an publiées en 2025 ; pour
  décembre 2025, la répartition entre carburants est estimée (voir la colonne `origine`).

## Sources

- Prix à la pompe : [prix-carburants.gouv.fr](https://www.prix-carburants.gouv.fr/rubrique/opendata/)
- Brent : EIA, via [FRED DCOILBRENTEU](https://fred.stlouisfed.org/series/DCOILBRENTEU) ; euro/dollar : BCE
- Noms et enseignes des stations : Chiffrex (chiffrex.fr), d'après OpenStreetMap – © les contributeurs
  d'OpenStreetMap, ODbL ([jeu de données](https://www.data.gouv.fr/datasets/6a0f63071a36d728807f9026),
  [licence](https://opendatacommons.org/licenses/odbl/1-0/))
- Consommation : CPDP, publié par [Ufip Énergies et Mobilités](https://www.energiesetmobilites.fr/presse/communiques)
