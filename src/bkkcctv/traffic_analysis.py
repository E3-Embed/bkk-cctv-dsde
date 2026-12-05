"""Exploratory traffic comparisons using the cleaned camera-hour contract."""

import numpy as np
import pandas as pd

from bkkcctv.analysis_data import POI_COLUMNS, RAIN_THRESHOLD_MM


def model_accuracy(evaluation: pd.DataFrame, external: pd.DataFrame) -> pd.DataFrame:
    """Stratify held-out count errors by capture context on the same test images."""
    test = evaluation.loc[~evaluation["pipeline_failed"]].merge(
        external[["image_path", "light_phase", "precipitation"]],
        on="image_path", how="left", validate="one_to_one",
    )
    test["absolute_error"] = test["error_total"].abs()
    high_count = test["gt_total"].quantile(0.75)
    strata = {
        "all": pd.Series(True, index=test.index),
        "day": test["light_phase"].eq("day"),
        "night": test["light_phase"].eq("night"),
        "wet": test["precipitation"].ge(RAIN_THRESHOLD_MM),
        "dry": test["precipitation"].eq(0),
        "high_count": test["gt_total"].ge(high_count),
    }
    rows = []
    for condition, mask in strata.items():
        subset = test.loc[mask]
        rows.append({
            "condition": condition, "n_test_images": len(subset),
            "count_mae": subset["absolute_error"].mean(), "count_bias": subset["error_total"].mean(),
            "minimum_gt_for_high_count": high_count if condition == "high_count" else np.nan,
        })
    return pd.DataFrame(rows)


def tidal(hours: pd.DataFrame, pairs: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    values = hours.pivot(index="time", columns="camera_id", values="vehicles")
    observed = []
    for row in pairs.itertuples(index=False):
        pair = values.reindex(columns=[row.camera_a, row.camera_b]).dropna()
        pair.columns = ["vehicles_a", "vehicles_b"]
        total = pair["vehicles_a"] + pair["vehicles_b"]
        pair = pair.loc[total.gt(0)].assign(
            imbalance=(pair["vehicles_a"] - pair["vehicles_b"]) / total.where(total.gt(0)),
            camera_a=row.camera_a, camera_b=row.camera_b,
        )
        observed.append(pair.reset_index())
    matched = pd.concat(observed, ignore_index=True)
    matched["hour_of_day"] = matched["time"].dt.hour
    profile = matched.groupby(["camera_a", "camera_b", "hour_of_day"], as_index=False).agg(
        mean_a=("vehicles_a", "mean"), mean_b=("vehicles_b", "mean"),
        mean_imbalance=("imbalance", "mean"), matched_hours=("time", "size"),
    )
    profile["absolute_imbalance"] = profile["mean_imbalance"].abs()
    profile = profile.merge(pairs, on=["camera_a", "camera_b"], validate="many_to_one")
    return matched, profile.sort_values("absolute_imbalance", ascending=False)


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


def cluster(
    hours: pd.DataFrame, cameras: pd.DataFrame, profile_hours=range(6, 21)
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    mean = hours.groupby(["camera_id", "hour_of_day"], as_index=False).agg(
        vehicles=("vehicles", "mean"), days=("date", "nunique")
    )
    full = mean.loc[mean["days"].ge(2)].pivot(index="camera_id", columns="hour_of_day", values="vehicles")
    full = full.reindex(columns=profile_hours).dropna()
    baseline = full.mean(axis=1)
    full = full.loc[baseline.gt(0)]
    baseline = baseline.loc[full.index]
    normalized = full.div(baseline, axis=0)
    if len(np.unique(normalized.to_numpy(), axis=0)) < 3:
        raise ValueError("Three distinct, adequately sampled daily profiles are needed for clustering")
    # Stabilize identifiers by ordering clusters by peak hour, breaking ties by mean count.
    labels = pd.Series(_kmeans(normalized.to_numpy(), 3), index=normalized.index)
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
