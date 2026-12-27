"""CPU revision-step adapter for the pinned total-principal benchmark model."""

import math
from functools import lru_cache
from pathlib import Path
from threading import Lock

from prediction.forecasting_mvp.io import file_sha256

from .chronos_inputs import MAX_HISTORY, validate_request
from .router import CHRONOS_VARIANT, HORIZON_INDEX

MODEL_ID = "amazon/chronos-2"
MODEL_REVISION = "29ec3766d36d6f73f0696f85560a422f50e8498c"
CHECKPOINT_FILES = {
    "config.json": "ef1143bfdc9c0376d9a056eefca46cb4b1ec3d0ffacd541ff56feb40fb708031",
    "model.safetensors": "ddcda3c7508bf2528087723e98a20707cc04b7f370ae275a9fd88078ddba4f42",
}
QUANTILES = (0.1, 0.5, 0.9)
PREDICTION_LENGTH = max(HORIZON_INDEX)
_load_lock = Lock()


class PrincipalChronosAdapter:
    model_id = MODEL_ID
    model_revision = MODEL_REVISION

    def __init__(self, pipeline):
        self.pipeline = pipeline
        self._predict_lock = Lock()

    def predict(self, request, variant):
        if variant != CHRONOS_VARIANT:
            raise ValueError("Unregistered principal Chronos variant")
        import numpy as np
        import torch

        item = {
            "target": np.asarray(request["past_values"], dtype=np.float32),
            "past_covariates": {
                name: np.asarray(series, dtype=np.float32)
                for name, series in request["past_covariates"].items()
            },
        }
        with self._predict_lock, torch.inference_mode():
            path, median = self.pipeline.predict_quantiles(
                [item], prediction_length=PREDICTION_LENGTH, quantile_levels=list(QUANTILES),
                batch_size=1, context_length=MAX_HISTORY, cross_learning=False,
            )
        if (len(path) != 1 or tuple(path[0].shape) != (1, PREDICTION_LENGTH, len(QUANTILES))
                or len(median) != 1 or tuple(median[0].shape) != (1, PREDICTION_LENGTH)):
            raise ValueError("Unexpected native Chronos forecast shape")
        points = path[0][0].detach().cpu().tolist()
        medians = median[0][0].detach().cpu().tolist()
        if any(not all(math.isfinite(value) for value in step) or not math.isclose(
                q50, step[1], rel_tol=0, abs_tol=1e-6) for q50, step in zip(medians, points, strict=True)):
            raise ValueError("Invalid native Chronos quantiles or median")
        return points


@lru_cache(maxsize=1)
def _load_cpu(checkpoint: Path) -> PrincipalChronosAdapter:
    for name, expected in CHECKPOINT_FILES.items():
        if file_sha256(checkpoint / name) != expected:
            raise ValueError(f"Unexpected pinned checkpoint artifact: {name}")
    import torch
    from chronos import Chronos2Pipeline

    if torch.version.cuda is not None:
        raise ValueError("The principal adapter requires CPU-only PyTorch")
    pipeline = Chronos2Pipeline.from_pretrained(
        str(checkpoint), device_map="cpu", dtype=torch.float32, local_files_only=True,
        use_safetensors=True, trust_remote_code=False, low_cpu_mem_usage=True,
    )
    pipeline.model.eval()
    if any(param.device.type != "cpu" or param.dtype != torch.float32 for param in pipeline.model.parameters()):
        raise ValueError("The principal adapter requires a CPU float32 model")
    return PrincipalChronosAdapter(pipeline)


def load_cpu(checkpoint: str) -> PrincipalChronosAdapter:
    with _load_lock:
        return _load_cpu(Path(checkpoint).resolve(strict=True))


def forecast(adapter, request, variant):
    """Adapt the benchmark's native 12-step path to the existing route contract."""
    validate_request(request)
    path = adapter.predict(request, variant)
    if len(path) != PREDICTION_LENGTH or any(
        len(step) != len(QUANTILES) or not all(math.isfinite(value) for value in step)
        for step in path
    ):
        raise ValueError("Expected a complete finite Chronos quantile path")
    crossing = any(not low <= point <= high for low, point, high in path)
    current = request["past_values"][-1]
    outputs = []
    for horizon in HORIZON_INDEX:
        low, point, high = path[horizon - 1]
        prediction = current if crossing else max(0.0, point)
        outputs.append({
            "horizon_revision_steps": horizon,
            "prediction": prediction,
            "raw_prediction": current if crossing else point,
            "signed_delta": prediction - current,
            "q10": None if crossing else max(0.0, low),
            "q90": None if crossing else max(0.0, high),
            "status": "PERSISTENCE_FALLBACK" if crossing else "SUCCESS",
        })
    return outputs, {"native_crossing": crossing, "path": path}
