"""Exploratory traffic comparisons using the cleaned camera-hour contract."""

from itertools import permutations, product
from math import factorial, prod

import numpy as np
import pandas as pd

from bkkcctv.analysis_data import POI_COLUMNS, RAIN_THRESHOLD_MM


def tidal(hours: pd.DataFrame, pairs: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Compare opposite directions after scaling each camera by its own mean.

    Raw counts differ between cameras because of the view, zoom and ROI size, so a
    raw (A - B) / (A + B) index mostly measures the cameras rather than the traffic
    direction. Each camera is divided by its mean over the hours matched with its
    pair, which removes that constant factor. The index is then 0 when both sides
    are at the same share of their usual level, and its change across the day shows
    which direction is relatively busier. Raw means and the raw index are kept for context.
    """
    values = hours.pivot(index="time", columns="camera_id", values="vehicles")
    observed = []
    for row in pairs.itertuples(index=False):
        pair = values.reindex(columns=[row.camera_a, row.camera_b]).dropna()
        pair.columns = ["vehicles_a", "vehicles_b"]
        scale_a, scale_b = pair["vehicles_a"].mean(), pair["vehicles_b"].mean()
        if not (scale_a > 0 and scale_b > 0):
            continue
        relative_a = pair["vehicles_a"] / scale_a
        relative_b = pair["vehicles_b"] / scale_b
        raw_total = pair["vehicles_a"] + pair["vehicles_b"]
        keep = raw_total.gt(0)
        pair = pair.loc[keep].assign(
            relative_a=relative_a[keep], relative_b=relative_b[keep],
            imbalance=((relative_a - relative_b) / (relative_a + relative_b))[keep],
            raw_imbalance=((pair["vehicles_a"] - pair["vehicles_b"]) / raw_total)[keep],
            camera_a=row.camera_a, camera_b=row.camera_b,
        )
        observed.append(pair.reset_index())
    if not observed:
        raise ValueError("No camera pair has matched hours with nonzero counts on both sides")
    matched = pd.concat(observed, ignore_index=True)
    matched["hour_of_day"] = matched["time"].dt.hour
    profile = matched.groupby(["camera_a", "camera_b", "hour_of_day"], as_index=False).agg(
        mean_a=("vehicles_a", "mean"), mean_b=("vehicles_b", "mean"),
        mean_relative_a=("relative_a", "mean"), mean_relative_b=("relative_b", "mean"),
        mean_imbalance=("imbalance", "mean"), mean_raw_imbalance=("raw_imbalance", "mean"),
        matched_hours=("time", "size"),
    )
    profile["absolute_imbalance"] = profile["mean_imbalance"].abs()
    profile = profile.merge(pairs, on=["camera_a", "camera_b"], validate="many_to_one")
    return matched, profile.sort_values("absolute_imbalance", ascending=False)


def tidal_swing(
    matched: pd.DataFrame, profile: pd.DataFrame, min_matched: int = 4,
    n_permutations: int = 1000, seed: int = 42,
) -> pd.DataFrame:
    """Summarize how far each pair's scaled index moves between its highest and lowest hour.

    Scaling centres each pair's index near zero, so almost every pair "reverses" by
    construction. The evidence is the size of the swing and whether it repeats on
    each day. ``p_value`` is the share of hour-label shuffles within the pair whose
    swing is at least as large as the observed one (add-one corrected).
    """
    usable = profile.loc[profile["matched_hours"].ge(min_matched)]
    keys = ["camera_a", "camera_b"]
    high = usable.loc[usable.groupby(keys)["mean_imbalance"].idxmax()]
    low = usable.loc[usable.groupby(keys)["mean_imbalance"].idxmin()]
    columns = keys + ["hour_of_day", "mean_imbalance", "matched_hours"]
    swing = high[columns + ["site", "direction_a", "direction_b"]].merge(
        low[columns], on=keys, suffixes=("_high", "_low"), validate="one_to_one"
    )
    swing["swing"] = swing["mean_imbalance_high"] - swing["mean_imbalance_low"]
    rng = np.random.default_rng(seed)
    consistent_high, consistent_low, p_values = [], [], []
    for row in swing.itertuples(index=False):
        rows = matched.loc[matched["camera_a"].eq(row.camera_a) & matched["camera_b"].eq(row.camera_b)]
        hours_ok = usable.loc[usable["camera_a"].eq(row.camera_a) & usable["camera_b"].eq(row.camera_b), "hour_of_day"]
        rows = rows.loc[rows["hour_of_day"].isin(hours_ok)]
        consistent_high.append(int(rows.loc[rows["hour_of_day"].eq(row.hour_of_day_high), "imbalance"].gt(0).sum()))
        consistent_low.append(int(rows.loc[rows["hour_of_day"].eq(row.hour_of_day_low), "imbalance"].lt(0).sum()))
        values = rows["imbalance"].to_numpy()
        labels = rows["hour_of_day"].to_numpy()
        exceed = 0
        for _ in range(n_permutations):
            means = pd.Series(values).groupby(rng.permutation(labels)).mean()
            exceed += means.max() - means.min() >= row.swing - 1e-12
        p_values.append((exceed + 1) / (n_permutations + 1))
    swing["positive_days_high"] = consistent_high
    swing["negative_days_low"] = consistent_low
    swing["p_value"] = p_values
    return swing.sort_values("swing", ascending=False, ignore_index=True)


def _rain_strata(hours: pd.DataFrame) -> pd.DataFrame:
    keys = ["camera_id", "hour_of_day", "is_weekend"]
    wet = hours["precipitation"].ge(RAIN_THRESHOLD_MM)
    dry = hours["precipitation"].eq(0)
    rows = hours.loc[wet | dry].assign(wet=wet)
    groups = rows.groupby(keys + ["wet"], as_index=False).agg(
        mean_vehicles=("vehicles", "mean"), n_hours=("date", "size")
    )
    return groups.loc[groups["wet"]].drop(columns="wet").merge(
        groups.loc[~groups["wet"]].drop(columns="wet"), on=keys,
        suffixes=("_wet", "_dry"), validate="one_to_one",
    )


def rain(hours: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    strata = _rain_strata(hours)
    ranking = strata.groupby("camera_id", as_index=False).agg(
        matched_strata=("hour_of_day", "size"),
        wet_mean=("mean_vehicles_wet", "mean"), dry_mean=("mean_vehicles_dry", "mean"),
        wet_hours=("n_hours_wet", "sum"), dry_hours=("n_hours_dry", "sum"),
    )
    matched_hours = hours.merge(
        strata[["camera_id", "hour_of_day", "is_weekend"]],
        on=["camera_id", "hour_of_day", "is_weekend"], validate="many_to_one",
    )
    for column, mask in [
        ("wet_dates", matched_hours["precipitation"].ge(RAIN_THRESHOLD_MM)),
        ("dry_dates", matched_hours["precipitation"].eq(0)),
    ]:
        dates = matched_hours.loc[mask].groupby("camera_id")["date"].nunique()
        ranking[column] = ranking["camera_id"].map(dates)
    ranking["effect_vehicles"] = ranking["wet_mean"] - ranking["dry_mean"]
    ranking["effect_pct"] = 100 * ranking["effect_vehicles"] / ranking["dry_mean"].where(ranking["dry_mean"].gt(0))
    ranking["absolute_effect"] = ranking["effect_vehicles"].abs()
    ranking["supported"] = (
        ranking["matched_strata"].ge(3) & ranking["wet_hours"].ge(5)
        & ranking["dry_hours"].ge(5) & ranking["wet_dates"].ge(2) & ranking["dry_dates"].ge(2)
    )
    # Week-long series and nearby cameras are dependent. Report a leave-one-day-out
    # sensitivity range instead of an independent-sample confidence interval.
    alternatives = []
    for day in sorted(hours["date"].unique()):
        other = _rain_strata(hours.loc[hours["date"].ne(day)])
        alternatives.append(
            (other["mean_vehicles_wet"] - other["mean_vehicles_dry"]).groupby(other["camera_id"]).mean()
        )
    if alternatives:
        sensitivity = pd.concat(alternatives, axis=1)
        ranking["leave_day_min"] = ranking["camera_id"].map(sensitivity.min(axis=1))
        ranking["leave_day_max"] = ranking["camera_id"].map(sensitivity.max(axis=1))
        ranking["leave_day_runs"] = ranking["camera_id"].map(sensitivity.count(axis=1))
    return strata, ranking.sort_values(["supported", "absolute_effect"], ascending=False)


def _rain_effects(hours: pd.DataFrame) -> pd.Series:
    strata = _rain_strata(hours)
    return (strata["mean_vehicles_wet"] - strata["mean_vehicles_dry"]).groupby(strata["camera_id"]).mean()


def rain_permutation(
    hours: pd.DataFrame, weather_grid: pd.DataFrame, n_permutations: int = 1000, seed: int = 42,
) -> pd.DataFrame:
    """Reassign complete weather days jointly across cameras within weekday/weekend.

    Keep traffic observations and missing counts fixed. The same date mapping for every
    camera and hour preserves shared weather and within-day rain patterns. Compare
    each observed effect to its camera's null distribution and to the maximum across
    cameras. Enumerate small permutation spaces, or use an add-one Monte Carlo estimate.
    """
    weather = weather_grid.assign(date=weather_grid["time"].dt.date, hour_of_day=weather_grid["time"].dt.hour)
    weather = weather.set_index(["camera_id", "date", "hour_of_day"])["precipitation"]
    if not weather.index.is_unique:
        raise ValueError("Rain permutations require one weather row per camera-hour")
    days = hours[["date", "is_weekend"]].drop_duplicates().sort_values("date")
    blocks = [tuple(g["date"]) for _, g in days.groupby("is_weekend")]
    dates = tuple(day for block in blocks for day in block)
    exact = prod(factorial(len(block)) for block in blocks) <= n_permutations
    rng = np.random.default_rng(seed)
    if exact:
        assignments = product(*(permutations(block) for block in blocks))
    else:
        assignments = ([rng.permutation(block) for block in blocks] for _ in range(n_permutations))
    observed = _rain_effects(hours).abs()
    trials = 0 if exact else 1
    exceed_camera = pd.Series(trials, index=observed.index)
    exceed_family = pd.Series(trials, index=observed.index)
    for assignment in assignments:
        mapping = dict(zip(dates, (day for block in assignment for day in block)))
        index = pd.MultiIndex.from_arrays([hours["camera_id"], hours["date"].map(mapping), hours["hour_of_day"]])
        effects = _rain_effects(hours.assign(precipitation=weather.reindex(index).to_numpy())).abs()
        exceed_camera += effects.reindex(observed.index).ge(observed - 1e-12).astype(int)
        exceed_family += observed.le(effects.max() + 1e-12).astype(int)
        trials += 1
    return pd.DataFrame({
        "camera_id": observed.index,
        "p_camera": (exceed_camera / trials).to_numpy(),
        "p_family": (exceed_family / trials).to_numpy(),
    })


def ratchada(frames: pd.DataFrame, segments: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    step = pd.Timedelta(minutes=15)
    offsets = range(-4, 5)
    bins = frames.assign(bin=frames["captured_at"].dt.floor(step))
    series = bins.groupby(["bin", "camera_id"])["vehicles"].mean().unstack()
    rows = []
    for segment in segments.itertuples(index=False):
        if segment.upstream not in series or segment.downstream not in series:
            continue
        upstream = series[segment.upstream]
        downstream = series[segment.downstream]
        # The same upstream reference bins are used for each lag.
        shared = pd.concat(
            {"upstream": upstream, **{lag: downstream.shift(freq=-lag * step) for lag in offsets}},
            axis=1, sort=True,
        ).dropna()
        if len(shared) < 24:
            continue
        by_lag = shared.corr()["upstream"]
        for lag in offsets:
            rows.append({
                "upstream": segment.upstream, "downstream": segment.downstream,
                "direction": segment.direction, "lag_minutes": lag * 15,
                "pearson_r": by_lag[lag], "reference_bins": len(shared),
                "sample_days": shared.index.normalize().nunique(),
            })
    columns = ["upstream", "downstream", "direction", "lag_minutes", "pearson_r", "reference_bins", "sample_days"]
    curves = pd.DataFrame(rows, columns=columns)
    peaks = curves.dropna(subset="pearson_r").assign(abs_lag=curves["lag_minutes"].abs())
    peaks = peaks.sort_values(["pearson_r", "abs_lag"], ascending=[False, True])
    peaks = peaks.drop_duplicates(["upstream", "downstream"]).drop(columns="abs_lag")
    zero = curves.loc[curves["lag_minutes"].eq(0), ["upstream", "downstream", "pearson_r"]]
    peaks = peaks.merge(zero.rename(columns={"pearson_r": "r_at_zero"}), on=["upstream", "downstream"])
    peaks["gain_over_zero"] = peaks["pearson_r"] - peaks["r_at_zero"]
    peaks["at_search_boundary"] = peaks["lag_minutes"].abs().eq(60)
    return curves, peaks


def _kmeans(values: np.ndarray, k: int) -> np.ndarray:
    rng = np.random.default_rng(42)
    unique = np.unique(values, axis=0)
    best_loss = np.inf
    best_labels = None
    for _ in range(20):
        centers = unique[rng.choice(len(unique), k, replace=False)].copy()
        for _ in range(150):
            distance = ((values[:, None] - centers) ** 2).sum(axis=2)
            labels = distance.argmin(axis=1)
            members = [values[labels == cluster] for cluster in range(k)]
            update = np.array([
                points.mean(axis=0) if len(points) else values[distance.min(axis=1).argmax()]
                for points in members
            ])
            if np.allclose(update, centers, rtol=0, atol=1e-8):
                break
            centers = update
        distance = ((values[:, None] - centers) ** 2).sum(axis=2)
        labels = distance.argmin(axis=1)
        loss = distance.min(axis=1).sum()
        if len(np.unique(labels)) == k and loss < best_loss:
            best_labels, best_loss = labels, loss
    if best_labels is None:
        raise ValueError("K-means produced no solution with every cluster populated")
    return best_labels


def daily_profiles(hours: pd.DataFrame, profile_hours=range(6, 21)) -> tuple[pd.DataFrame, pd.Series]:
    """Hourly mean per camera divided by the camera's own mean, for cameras with every hour sampled."""
    mean = hours.groupby(["camera_id", "hour_of_day"], as_index=False).agg(
        vehicles=("vehicles", "mean"), days=("date", "nunique")
    )
    full = mean.loc[mean["days"].ge(2)].pivot(index="camera_id", columns="hour_of_day", values="vehicles")
    full = full.reindex(columns=profile_hours).dropna()
    baseline = full.mean(axis=1)
    full = full.loc[baseline.gt(0)]
    baseline = baseline.loc[full.index]
    return full.div(baseline, axis=0), baseline


def silhouette(values: np.ndarray, labels: np.ndarray) -> float:
    """Mean silhouette width with Euclidean distance (0 for singleton clusters)."""
    distance = np.sqrt(((values[:, None] - values[None]) ** 2).sum(axis=2))
    scores = np.zeros(len(values))
    clusters = np.unique(labels)
    for i, label in enumerate(labels):
        own = labels == label
        if own.sum() < 2:
            continue
        a = distance[i, own].sum() / (own.sum() - 1)
        b = min(distance[i, labels == other].mean() for other in clusters if other != label)
        scores[i] = (b - a) / max(a, b)
    return float(scores.mean())


def silhouette_by_k(normalized: pd.DataFrame, ks=range(2, 7)) -> pd.DataFrame:
    values = normalized.to_numpy()
    return pd.DataFrame([
        {"k": k, "silhouette": silhouette(values, _kmeans(values, k))} for k in ks
    ])


def cluster(
    hours: pd.DataFrame, cameras: pd.DataFrame, profile_hours=range(6, 21), k: int = 3
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    normalized, baseline = daily_profiles(hours, profile_hours)
    if len(np.unique(normalized.to_numpy(), axis=0)) < k:
        raise ValueError(f"{k} distinct, adequately sampled daily profiles are needed for clustering")
    # Stabilize identifiers by ordering clusters by peak hour, breaking ties by mean count.
    labels = pd.Series(_kmeans(normalized.to_numpy(), k), index=normalized.index)
    raw_centers = normalized.groupby(labels).mean()
    order = pd.DataFrame({"peak": raw_centers.idxmax(axis=1), "mean": baseline.groupby(labels).mean()})
    order = order.sort_values(["peak", "mean"]).index
    labels = labels.map({label: number for number, label in enumerate(order, start=1)}).rename("cluster")
    centers = normalized.groupby(labels).mean()
    members = labels.to_frame().assign(mean_vehicles=baseline).reset_index().merge(
        cameras, on="camera_id", validate="one_to_one"
    )
    poi = members.groupby("cluster")[POI_COLUMNS].agg(["count", "mean"])
    poi.columns = ["_".join(column) for column in poi.columns]
    return members, centers, poi.reset_index()


def group_difference_test(
    values: pd.Series, groups: pd.Series, n_permutations: int = 5000, seed: int = 42
) -> float:
    """Permutation p-value for differences in group means (between-group sum of squares)."""
    valid = values.notna() & groups.notna()
    v = values[valid].to_numpy(float)
    g = groups[valid].to_numpy()
    center = v.mean()

    def statistic(labels):
        return sum((labels == k).sum() * (v[labels == k].mean() - center) ** 2 for k in np.unique(labels))

    observed = statistic(g)
    rng = np.random.default_rng(seed)
    exceed = sum(statistic(rng.permutation(g)) >= observed - 1e-12 for _ in range(n_permutations))
    return (exceed + 1) / (n_permutations + 1)


def spearman_permutation(
    x: pd.Series, y: pd.Series, n_permutations: int = 5000, seed: int = 42
) -> tuple[float, float]:
    """Spearman rho and a two-sided permutation p-value from shuffling ``y`` across units."""
    valid = x.notna() & y.notna()
    rx = x[valid].rank().to_numpy(float)
    ry = y[valid].rank().to_numpy(float)
    rho = float(np.corrcoef(rx, ry)[0, 1])
    rng = np.random.default_rng(seed)
    exceed = sum(abs(np.corrcoef(rx, rng.permutation(ry))[0, 1]) >= abs(rho) - 1e-12 for _ in range(n_permutations))
    return rho, (exceed + 1) / (n_permutations + 1)
