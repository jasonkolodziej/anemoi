"""Real `deterministic_fn` for `inference.cycle.run_cycle` (#78, #85).

Built from all five Group 1 models' real trained checkpoints
(`real_inference.load_trained_model`) and real live features
(`real_inference_live.build_live_<model>_x`). When all five real
predictions are available, combines them via the real, learned
`ConsensusFusion` model (`real_inference.load_trained_model("fusion",
...)`) -- the system's actual §6.1 fusion layer, not an approximation of
it. When fewer than five are (a real registered version is missing, a
live feature couldn't be built, PINN's storm is entirely over land...),
falls back to the real, existing non-learned inverse-error consensus
(`inference.cycle.fusion_weights`, §10.1 divergence handling) using each
contributing model's own recorded validation error -- `ConsensusFusion`
has a fixed ``n_models=5`` and cannot run at all with fewer.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np

from .real_inference_live import gdas_likely_unpublished as _gdas_likely_unpublished

if TYPE_CHECKING:
    from ..data.besttrack import Fix, Track
    from ..inference.cycle import DeterministicForecast
    from ..inference.scheduler import CyclePlan
    from ..tracking.checkpoint_store import CheckpointStore
    from ..tracking.registry import ModelRegistry
    from .real_inference_live import FieldsFetcher, SteeringFetcher

#: A model with no real recorded validation error (shouldn't happen for
#: any version registered through the real training path, but a real
#: inference process must still degrade rather than crash) gets this
#: sentinel -- large enough that `fusion_weights`' inverse-error weighting
#: gives it only its floor share, not the outsized weight a small
#: fallback like 1.0 would (a real track_error_48h_nm is routinely in the
#: hundreds of nm; 1.0 would look like an implausibly *good* model and
#: dominate the consensus instead of being appropriately distrusted).
_UNKNOWN_ERROR_SENTINEL = 1e6

#: Group 1 models with a real live feature builder (`real_inference_live`),
#: in `real_latents.GROUP1_ORDER`'s exact order -- the order the real
#: fusion model's predictions tensor was trained against.
_GROUP1_LIVE_MODELS: tuple[str, ...] = ("lstm", "cnn", "transformer", "gnn", "pinn")


class InferenceCycleError(RuntimeError):
    pass


def _build_live_x(
    name: str, track: Track, current: Fix, cache_dir: Path | str,
    *, fields_fetcher: FieldsFetcher | None = None, basins: Sequence[str] = (),
    steering: np.ndarray | None = None,
):
    """``name``'s live input. ``basins`` is what the version being served
    was trained with (`tracking.experiment_tracking.basin_inputs`): its
    input has to be built the same way. ``steering``: the cycle's steering
    vector, for a version that reads it (`_live_steering_for`)."""
    from .real_inference_live import (
        build_live_cnn_x,
        build_live_gnn_x,
        build_live_lstm_x,
        build_live_transformer_x,
    )

    if name == "lstm":
        return build_live_lstm_x(track, current, basins=basins)
    gridded = {"fields_fetcher": fields_fetcher, "basins": basins}
    if name == "cnn":
        return build_live_cnn_x(track, current, cache_dir, steering=steering, **gridded)
    if name == "transformer":
        return build_live_transformer_x(track, current, cache_dir, steering=steering, **gridded)
    if name == "gnn":
        return build_live_gnn_x(track, current, cache_dir, steering=steering, **gridded)
    raise InferenceCycleError(f"no real live feature builder for {name!r}")


def _compute_env_features(
    track: Track, current: Fix, cache_dir: Path | str,
    *, fields_fetcher: FieldsFetcher | None = None,
) -> np.ndarray | None:
    """This cycle's real environment feature vector (#148's drift-detection
    live sample) -- one extra `_current_fields` call, independent of which
    Group 1 models go on to contribute, so it's available even on a cycle
    where every model itself fails for an unrelated reason (a missing
    checkpoint, say). Returns ``None`` under the same real conditions
    `real_inference_live`'s other builders already return ``None`` for: no
    cached/live gridded field, or a non-finite environment vector (a
    storm-centred box entirely over land)."""
    from ..data.features import compute_environment_features
    from .real_inference_live import _current_fields

    fields = (fields_fetcher or _current_fields)(track, current, cache_dir)
    if fields is None:
        return None
    try:
        return compute_environment_features(fields).values
    except ValueError:
        return None


def _run_pinn(
    registry: ModelRegistry, checkpoint_store: CheckpointStore,
    track: Track, current: Fix, cache_dir: Path | str,
    *, fields_fetcher: FieldsFetcher | None = None, steering: np.ndarray | None = None,
) -> np.ndarray | None:
    """PINN's own (n_leads, 3) absolute prediction -- structurally
    different from the other four: two real models to load (the
    corrector and its candidate), and its output needs no
    un-standardization at all (`PhysicsCorrector`'s own output is
    already absolute, module docstring's own note). Returns ``None`` for
    any of the same real reasons the other models' path can: no
    registered version, no real live feature, no checkpoint to load.
    ``steering``: the cycle's steering vector for a version that reads it
    (`_live_steering_for`, which the caller checks first).
    """
    from ..tracking.experiment_tracking import CANDIDATE_BASIN_INPUTS_TAG, basin_inputs
    from ..tracking.registry import Stage
    from .real_inference import (
        InferenceLoadError,
        load_standardization_stats,
        load_trained_model,
        load_trained_pinn_candidate,
    )
    from .real_inference_live import build_live_pinn_x

    version = registry.production("pinn") or registry.in_stage("pinn", Stage.STAGING)
    if version is None:
        return None
    try:
        model, _spec = load_trained_model("pinn", version, checkpoint_store)
        candidate_model, _cspec = load_trained_pinn_candidate(version, checkpoint_store)
    except InferenceLoadError:
        return None

    raw = build_live_pinn_x(
        track, current, candidate_model, cache_dir, fields_fetcher=fields_fetcher,
        basins=basin_inputs(version.tags),
        candidate_basins=basin_inputs(version.tags, CANDIDATE_BASIN_INPUTS_TAG),
        steering=steering,
    )
    if raw is None:
        return None
    env, candidate_abs = raw

    stats = load_standardization_stats(version)
    if "env_mean" not in stats or "env_std" not in stats:
        return None

    import torch

    env_z = (env - stats["env_mean"]) / stats["env_std"]

    with torch.no_grad():
        env_t = torch.as_tensor(env_z[None], dtype=torch.float32)
        cand_t = torch.as_tensor(candidate_abs[None], dtype=torch.float32)
        pred = model(env_t, cand_t)
    return pred[0].cpu().numpy()


#: How many leading (always size-1) axes to index away from each model's
#: real x_mean/x_std (as actually stored by its own
#: train_*_stage(_streaming), all fit with keepdims=True against a
#: *batched* array -- see each model's own _standardize_x) to broadcast
#: correctly against one *unbatched* live item. LSTM's own
#: _standardize_x uses no keepdims at all (mean shape (F,) already
#: broadcasts against unbatched (SEQ, F) with no squeeze), so it has no
#: entry here.
_STAT_LEADING_AXES: dict[str, int] = {
    "cnn": 1,  # (1, C, 1, 1) -> (C, 1, 1), matches an unbatched (C, H, W) item
    "transformer": 1,  # same (1, C, 1, 1) convention as CNN
    "gnn": 2,  # (1, 1, F) -> (F,), matches an unbatched (n_nodes, F) item
}


def _item_stat(name: str, value: np.ndarray) -> np.ndarray:
    for _ in range(_STAT_LEADING_AXES.get(name, 0)):
        value = value[0]
    return value


def _run_group1_model(
    name: str, model, raw, stats: dict, current: Fix, prior: np.ndarray | None = None,
) -> np.ndarray | None:
    """One real model's (n_leads, 3) absolute (lat, lon, wind) prediction,
    or ``None`` if it doesn't have the real standardisation stats a
    correct prediction needs (a version registered before #78). ``prior``
    (`training.track_prior`) is added to a version's output when that
    version predicts corrections to it."""
    import torch

    from .real_run import displacement_to_latlon

    if "x_mean" not in stats or "y_mean" not in stats:
        return None

    item_x_mean = _item_stat(name, stats["x_mean"])
    item_x_std = _item_stat(name, stats["x_std"])

    if name == "gnn":
        node_features, topo = raw
        x_std = (node_features - item_x_mean) / item_x_std
        x_t = torch.as_tensor(x_std, dtype=torch.float32)
        edge_index = torch.as_tensor(topo.edge_index, dtype=torch.long)
        edge_attr = torch.as_tensor(topo.edge_attr, dtype=torch.float32)
        with torch.no_grad():
            pred_z = model(x_t, edge_index, edge_attr, center_index=[topo.center_index])
        pred_z = pred_z[0].cpu().numpy()
    else:
        x_std = (raw - item_x_mean) / item_x_std
        x_t = torch.as_tensor(x_std[None], dtype=torch.float32)
        with torch.no_grad():
            out = model(x_t)
        if name == "transformer":
            out = out[0]  # (track, regime) -- only the track head is real here
        pred_z = out[0].cpu().numpy()

    pred_disp = pred_z * stats["y_std"] + stats["y_mean"]
    if prior is not None:
        pred_disp = pred_disp + prior
    abs_pred = np.zeros_like(pred_disp)
    for li in range(pred_disp.shape[0]):
        lat, lon = displacement_to_latlon(current.lat, current.lon, *pred_disp[li, :2])
        abs_pred[li] = [lat, lon, pred_disp[li, 2]]
    return abs_pred


def _build_live_context(track: Track, current: Fix) -> np.ndarray | None:
    """The real fusion model's `context` vector (`real_latents
    .CONTEXT_FEATURE_NAMES`) for the current moment -- `real_latents
    ._context_features` only ever reads a window's own track data
    (heading, speed, intensity trend, season), never a future target, so
    it's directly reusable for live inference; only the "enough real
    history" check is new here."""
    from .capacity_ablation import SEQUENCE_LENGTH
    from .real_latents import _context_features
    from .real_run import StageWindow

    window = track.window_ending(current.valid_time, SEQUENCE_LENGTH + 1)
    if window is None:
        return None
    sw = StageWindow(
        storm_id=track.storm_id, window=window, current=current,
        y=np.zeros((1, 3)), mask=np.zeros((1,), dtype=bool),
    )
    return _context_features(sw)


def shared_steering(steering_fetcher: SteeringFetcher | None) -> SteeringFetcher:
    """One forecast invocation's steering source: ``steering_fetcher`` (or
    `real_inference_live.fetch_live_steering`), called at most once per
    storm and time, its result kept, ``None`` included. Every model that
    reads steering then shares one fetch, and a failed one isn't retried
    per model; the next invocation starts a new one, so it retries."""
    from .real_inference_live import fetch_live_steering

    fetch = steering_fetcher or fetch_live_steering
    seen: dict = {}

    def fetcher(track, current, cache_dir):
        key = (track.storm_id, current.valid_time)
        if key not in seen:
            seen[key] = fetch(track, current, cache_dir)
        return seen[key]

    return fetcher


def shared_prior(prior_fetcher):
    """One forecast invocation's track-prior source: ``prior_fetcher`` (or
    `real_inference_live.fetch_live_track_prior`), called at most once per
    storm and time, its result kept, ``None`` included, as `shared_steering`
    does for steering: every model trained with the prior shares one a-deck
    download, and a failed one isn't retried per model."""
    from .real_inference_live import fetch_live_track_prior

    fetch = prior_fetcher or fetch_live_track_prior
    seen: dict = {}

    def fetcher(track, current, cache_dir):
        key = (track.storm_id, current.valid_time)
        if key not in seen:
            seen[key] = fetch(track, current, cache_dir)
        return seen[key]

    return fetcher


def _live_prior_for(
    version, track: Track, current: Fix, cache_dir: Path | str,
    prior_fetcher,
) -> tuple[np.ndarray | None, str | None]:
    """``(prior, reason)`` for one served version: ``(None, None)`` when it
    wasn't trained with a track prior; the prior when it was and the cycle
    has one; ``(None, reason)`` when it was and can't have it (trained on
    the a-decks or with other tracker settings, the t-6 run's fields not all
    published yet, or no vortex in them), in which case the model skips the
    cycle."""
    import json

    from .real_inference_live import fetch_live_track_prior
    from .track_prior import prior_name, unservable_reason

    try:
        arch_params = json.loads(version.tags.get("arch_params", "{}"))
    except ValueError:
        return None, None  # an unreadable arch_params fails the model load, with its own reason
    if prior_name(arch_params) is None:
        return None, None
    reason = unservable_reason(arch_params)
    if reason is not None:
        return None, reason
    prior = (prior_fetcher or fetch_live_track_prior)(track, current, cache_dir)
    if prior is None:
        return None, (
            "corrects GFS's own track, and the t-6 run's fields aren't all published yet "
            "(or GFS has no vortex at the storm)"
        )
    return prior, None


def _live_steering_for(
    name: str, version, track: Track, current: Fix, cache_dir: Path | str,
    steering_fetcher: SteeringFetcher | None,
) -> tuple[np.ndarray | None, str | None]:
    """``(steering, reason)`` for one served version: ``(None, None)`` when
    it doesn't read steering (the LSTM, and any version trained without
    it; Decision Log 68); the vector when it does and the cycle has it; and
    ``(None, reason)`` when it does and can't have it, in which case the
    model skips the cycle (no stale fallback: training never saw one)."""
    import json

    from ..data.steering import steering_meta
    from ..tracking.experiment_tracking import STEERING_INPUTS_TAG
    from .real_inference_live import fetch_live_steering
    from .steering_input import STEERING_MODELS, n_steering_of

    if name not in STEERING_MODELS:
        return None, None
    try:
        n_steering = n_steering_of(json.loads(version.tags.get("arch_params", "{}")))
    except ValueError:
        return None, None  # an unreadable arch_params fails the model load, with its own reason
    if not n_steering:
        return None, None
    trained = version.tags.get(STEERING_INPUTS_TAG)
    if trained is None or json.loads(trained) != steering_meta():
        return None, (
            "reads forecast-lead steering computed with other settings than this build's "
            "(data.steering.steering_meta); retrain or serve a matching build"
        )
    vec = (steering_fetcher or fetch_live_steering)(track, current, cache_dir)
    if vec is None or vec.size != n_steering:
        return None, (
            "reads forecast-lead steering, and the t-6 GFS run's f006-f054 couldn't be "
            "fetched for this cycle (not all published yet, or no finite flow); "
            "no stale fallback, so it skips this cycle"
        )
    return vec, None


def _real_fusion_forecast(
    registry: ModelRegistry, checkpoint_store: CheckpointStore,
    track: Track, current: Fix, per_model_abs: dict[str, np.ndarray],
    used_versions: dict[str, int],
) -> tuple[
    np.ndarray, np.ndarray, np.ndarray, dict[str, float], int, dict[str, tuple[float, ...]],
] | None:
    """The real, learned `ConsensusFusion` combination -- only possible
    when all five real Group 1 predictions are present, `fusion` itself
    has a registered version, there's enough real history for its context
    vector, and (see below) the Group 1 checkpoints actually being served
    right now are the ones fusion was trained against. Returns ``None``
    (not an exception) for the caller to fall back to the non-learned
    consensus on any of those.

    **A real, previously-unenforced gap this closes:** `tracking.registry`
    computes and records a real `latent_signature` for every derived
    model, and the whole point (§5.7, Decision Log #4 -- "fragile latent
    coupling") is that a Group 1 checkpoint change invalidates a derived
    model trained on its old latents. But nothing in this real inference
    path ever *checked* that signature before this -- `production`/
    `in_stage` were looked up independently per model, with no
    cross-model consistency check at all. Confirmed live: the deployed
    registry's fusion v4 recorded `latent_signature="lstmv7-cnnv6-
    transformerv5-gnnv5-pinnv5"`, but nothing would have stopped, say,
    `lstm`'s staging pick changing to v1 (a real, better version -- see
    `anemoi registry-reconcile`) while fusion kept silently combining its
    output with a learned model that had never seen v1's outputs. This
    check makes that combination refuse itself instead: a signature
    mismatch degrades to the non-learned consensus, the same honest
    fallback every other real fusion gap already uses.
    """
    from ..tracking.registry import Stage, latent_signature
    from .real_inference import InferenceLoadError, load_trained_model

    if set(per_model_abs) != set(_GROUP1_LIVE_MODELS):
        return None
    version = registry.production("fusion") or registry.in_stage("fusion", Stage.STAGING)
    if version is None:
        return None
    if version.latent_signature is not None:
        actual_signature = latent_signature(used_versions)
        if version.latent_signature != actual_signature:
            return None
    context = _build_live_context(track, current)
    if context is None:
        return None
    try:
        model, _spec = load_trained_model("fusion", version, checkpoint_store)
    except InferenceLoadError:
        return None

    import torch

    predictions = np.stack([per_model_abs[name] for name in _GROUP1_LIVE_MODELS])
    with torch.no_grad():
        pred_t = torch.as_tensor(predictions[None], dtype=torch.float32)
        ctx_t = torch.as_tensor(context[None], dtype=torch.float32)
        out = model(pred_t, ctx_t)[0].cpu().numpy()
        # model.weights() -> (1, n_leads, n_models). `contributors` is the
        # mean over leads (one number per model); the per-lead rows are kept
        # too, for the signed-in analysis view.
        per_lead_weights = model.weights(ctx_t)[0].cpu().numpy()
    mean_weights = per_lead_weights.mean(axis=0)
    contributors = dict(zip(_GROUP1_LIVE_MODELS, (float(w) for w in mean_weights), strict=True))
    by_lead = {
        name: tuple(float(w) for w in per_lead_weights[:, i])
        for i, name in enumerate(_GROUP1_LIVE_MODELS)
    }
    return out[:, 0], out[:, 1], out[:, 2], contributors, version.version, by_lead


def build_real_deterministic_fn(
    track: Track,
    registry: ModelRegistry,
    checkpoint_store: CheckpointStore,
    cache_dir: Path | str,
    *, fields_fetcher: FieldsFetcher | None = None,
    steering_fetcher: SteeringFetcher | None = None,
    prior_fetcher=None,
) -> Callable[[CyclePlan, Fix], DeterministicForecast]:
    """A real `deterministic_fn` closure over ``track`` (the storm's real
    known history) -- `inference.cycle.run_cycle`'s own
    ``deterministic_fn(plan, initial_fix)`` signature has no room for a
    real `Track`, only the current `Fix`, so the storm being forecast is
    captured here instead of threaded through `run_cycle` itself.

    ``fields_fetcher`` overrides every gridded-field-consuming model's
    real field source (CNN/Transformer/GNN/PINN's own env vector; default
    `None` means each uses its own real live/operational GDAS path,
    `real_inference_live._current_fields`, unchanged). The one real
    caller that passes something else is `monitoring.skew_audit`: re-
    running this exact same path against `real_inference_live.era5t_fields`
    instead is what makes the §4.6.3 skew audit a real re-run of the
    deterministic stack rather than a separate parallel implementation of
    it that could quietly drift out of sync with what operationally runs.

    ``steering_fetcher`` overrides the forecast-lead steering source for
    the versions that read it (default
    `real_inference_live.fetch_live_steering`; Decision Log 68), shared
    by all of them within one call (`shared_steering`).

    Raises `InferenceCycleError` if no real model could contribute at
    all (no registered version in staging/production, no cached field,
    too little real history) -- the caller is responsible for a
    degraded-mode fallback (e.g. the existing synthetic/climatological
    path), the same as any other real `deterministic_fn` failure
    `run_cycle` already handles for `ensemble_fn`.
    """

    def deterministic_fn(plan: CyclePlan, current: Fix):
        from ..inference.cycle import DeterministicForecast, fusion_weights
        from ..models.base import DEFAULT_LEADS
        from ..tracking.experiment_tracking import basin_inputs
        from ..tracking.registry import Stage
        from .real_inference import (
            InferenceLoadError,
            load_standardization_stats,
            load_trained_model,
        )

        per_model_abs: dict[str, np.ndarray] = {}
        recent_errors: dict[str, float] = {}
        # Which Group 1 *version* actually produced each per_model_abs
        # entry -- not just which model. `_real_fusion_forecast` needs this
        # to refuse a fusion checkpoint whose own recorded latent_signature
        # no longer matches what's really being served (see its own
        # docstring for the real gap this closes).
        used_versions: dict[str, int] = {}
        # Why each model didn't contribute, built unconditionally (a few
        # short strings, no real cost) -- folded into InferenceCycleError's
        # own message below rather than just "no real model contributed."
        # Real precedent for needing this: #100 (a version's checkpoint
        # loading fine but missing standardisation stats, a version with no
        # registered stage at all, and a live-feature fetch failure all
        # produce the exact same "didn't contribute" outcome, and told apart
        # only by which reason each model actually got.
        reasons: dict[str, str] = {}
        input_skew: dict[str, str] = {}
        # Every gridded-field consumer below shares one fetch (#214): the
        # same fields for each model, read once, and a record of whether
        # any were available at all -- the cycle's provenance.
        from ..tracking.experiment_tracking import NWP_LEAD_TAG
        from .real_inference_live import _current_fields

        fetch = fields_fetcher or _current_fields
        fetched: dict[str, object] = {}

        def shared_fetcher(track_, current_, cache_dir_):
            if "fields" not in fetched:
                fetched["fields"] = fetch(track_, current_, cache_dir_)
            return fetched["fields"]

        env_features = _compute_env_features(
            track, current, cache_dir, fields_fetcher=shared_fetcher,
        )
        steering_once = shared_steering(steering_fetcher)
        prior_once = shared_prior(prior_fetcher)

        for name in _GROUP1_LIVE_MODELS:
            if name == "pinn":
                version = registry.production("pinn") or registry.in_stage("pinn", Stage.STAGING)
                steering, steering_reason = (
                    _live_steering_for(
                        name, version, track, current, cache_dir, steering_once,
                    ) if version is not None else (None, None)
                )
                abs_pred = None if steering_reason is not None else _run_pinn(
                    registry, checkpoint_store, track, current, cache_dir,
                    fields_fetcher=shared_fetcher, steering=steering,
                )
                if version is None:
                    reasons[name] = "no registered staging/production version"
                elif steering_reason is not None:
                    reasons[name] = steering_reason
                elif abs_pred is None:
                    reason = "no real live feature, checkpoint, or env standardisation stats"
                    if _gdas_likely_unpublished(current.valid_time):
                        reason += (
                            " (the GFS forecast for this valid time may not have published yet)"
                        )
                    reasons[name] = reason
            else:
                version = registry.production(name) or registry.in_stage(name, Stage.STAGING)
                abs_pred = None
                steering, steering_reason = (
                    _live_steering_for(
                        name, version, track, current, cache_dir, steering_once,
                    ) if version is not None else (None, None)
                )
                prior, prior_reason = (
                    _live_prior_for(version, track, current, cache_dir, prior_once)
                    if version is not None and steering_reason is None else (None, None)
                )
                if version is None:
                    reasons[name] = "no registered staging/production version"
                elif steering_reason is not None:
                    reasons[name] = steering_reason
                elif prior_reason is not None:
                    reasons[name] = prior_reason
                else:
                    raw = _build_live_x(
                        name, track, current, cache_dir, fields_fetcher=shared_fetcher,
                        basins=basin_inputs(version.tags), steering=steering,
                    )
                    if raw is None:
                        if _gdas_likely_unpublished(current.valid_time):
                            reasons[name] = (
                                "no real live feature -- the t-6 GFS forecast for this "
                                "cycle's valid time likely hasn't published yet "
                                "(typical latency ~3.5h); should resolve on a later cycle"
                            )
                        else:
                            reasons[name] = (
                                "no real live feature (no cache, on-demand fetch failed)"
                            )
                    else:
                        try:
                            model, _spec = load_trained_model(name, version, checkpoint_store)
                            stats = load_standardization_stats(version)
                            abs_pred = _run_group1_model(
                                name, model, raw, stats, current, prior=prior,
                            )
                            if abs_pred is None:
                                reasons[name] = "missing x/y standardisation stats (predates #82)"
                        except InferenceLoadError as exc:
                            reasons[name] = f"InferenceLoadError: {exc}"
            if abs_pred is None or version is None:
                continue

            per_model_abs[name] = abs_pred
            used_versions[name] = version.version
            # #215: a gridded model fed fields of a different forecast hour
            # than it trained on (every version before #215 trained on
            # analyses, while live cycles read the t-6 forecast). It still
            # contributes -- a 6 h forecast is close to an analysis, and the
            # alternative is no gridded model at all -- but the cycle says so.
            fields_now = fetched.get("fields")
            if name != "lstm" and fields_now is not None:
                trained = int(version.tags.get(NWP_LEAD_TAG, "0"))
                fed = fields_now.nwp_lead_hours
                if trained != fed:
                    input_skew[name] = f"trained on f{trained:03d}, fed f{fed:03d}"
            error = version.metrics.get("track_error_48h_nm")
            recent_errors[name] = error if error and error > 0 else _UNKNOWN_ERROR_SENTINEL

        if not per_model_abs:
            detail = "; ".join(f"{name}: {reason}" for name, reason in reasons.items())
            raise InferenceCycleError(
                f"no real Group 1 model could contribute to this cycle ({detail})"
            )

        n_leads = len(DEFAULT_LEADS)
        real_fusion = _real_fusion_forecast(
            registry, checkpoint_store, track, current, per_model_abs, used_versions,
        )
        model_versions = dict(used_versions)
        if real_fusion is not None:
            lats, lons, winds, contributors, fusion_version, weights_by_lead = real_fusion
            model_versions["fusion"] = fusion_version
            fusion = "learned"
        else:
            fusion = "inverse_error"
            weights = fusion_weights(recent_errors)
            lats = np.zeros(n_leads)
            lons = np.zeros(n_leads)
            winds = np.zeros(n_leads)
            for name, abs_pred in per_model_abs.items():
                w = weights[name]
                lats += w * abs_pred[:, 0]
                lons += w * abs_pred[:, 1]
                winds += w * abs_pred[:, 2]
            contributors = {name: weights[name] for name in per_model_abs}
            # One weight for every lead: flat rows, so the view can draw
            # either path the same way.
            weights_by_lead = {
                name: tuple(float(weights[name]) for _ in range(n_leads))
                for name in per_model_abs
            }

        return DeterministicForecast(
            target_time=plan.target_time, lead_hours=DEFAULT_LEADS,
            lats=lats, lons=lons, winds_kt=winds, contributors=contributors,
            per_model_tracks=dict(per_model_abs), missing_model_reasons=dict(reasons),
            env_features=env_features,
            model_versions=model_versions, fusion=fusion,
            gridded_source=(
                None if fetched.get("fields") is None
                else getattr(fetched["fields"], "source", "")
                or getattr(fields_fetcher, "source_name", "unknown")
            ),
            input_skew=input_skew,
            fusion_weights_by_lead=weights_by_lead,
        )

    return deterministic_fn
