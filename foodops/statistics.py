"""Day-block comparisons; descriptive associations, not causal effects."""
import numpy as np
import pandas as pd
from scipy.stats import wilcoxon, spearmanr

def analyze(df, seed=42):
    a = df[df.status == "delivered"].copy()
    a["long_distance"] = (a.distance_m >= 5000).astype(int)
    rng = np.random.default_rng(seed)
    results = []
    for feature in ("peak","long_distance","overloaded"):
        if feature == "overloaded":
            a[feature] = (a["queue"] > a.couriers).astype(int)
        per = a.groupby(["day",feature]).duration_min.mean().unstack().dropna()
        diff = (per[1]-per[0]).to_numpy()
        boot = rng.choice(diff, (3000,len(diff)), replace=True).mean(axis=1)
        results.append({"contrast":feature,"paired_days":len(diff),"difference_min":float(diff.mean()),
            "ci95":np.quantile(boot,[.025,.975]).tolist(),
            "paired_wilcoxon_p":float(wilcoxon(diff).pvalue),
            "standardized_paired_effect":float(diff.mean()/diff.std(ddof=1))})
    corrected = 0
    for rank,index in enumerate(sorted(range(len(results)),key=lambda i:results[i]["paired_wilcoxon_p"])):
        corrected = max(corrected, min(1,(len(results)-rank)*results[index]["paired_wilcoxon_p"]))
        results[index]["holm_p"] = corrected
    rain = a.dropna(subset=["rain"]).groupby(["zone","peak","rain"]).duration_min.agg(["mean","size"]).reset_index()
    corr = spearmanr(a.distance_m,a.duration_min)
    return {"comparisons":results,
            "distance_spearman_r":float(corr.statistic),
            "rain_strata":rain.to_dict("records"),
            "limitations":"Day bootstrap assumes independent days; serial dependence and customer/restaurant clustering may invalidate intervals. Wilcoxon tests symmetric paired differences; contrasts not randomized. Rain strata descriptive only."}
