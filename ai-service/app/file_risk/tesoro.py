"""Opt-in, offline-only Tesoro boundary. Never downloads or loads pickle weights."""
import hashlib
import math
from pathlib import Path
import re

from .core import (FileRiskError, TESORO_CODEBERT, TESORO_GRAPHCODEBERT,
                   TESORO_LABEL_ORDER, TESORO_LABEL_SOURCE, TESORO_MODEL_CARD_SOURCE, _sha256)


class TesoroInference:
    """Original sigmoid/four-label adapter with explicit local asset admission.

    The supplied revision is an operator provenance claim, not independently
    established checkpoint identity. Local hashes are recorded after admission.
    """

    def __init__(self, model_id=TESORO_CODEBERT, revision=None, max_methods=200,
                 max_length=512, threshold=0.5, local_path=None):
        if model_id not in (TESORO_CODEBERT, TESORO_GRAPHCODEBERT):
            raise FileRiskError("Unsupported Tesoro model")
        if type(max_methods) is not int or not 1 <= max_methods <= 2000:
            raise FileRiskError("max_methods must be between 1 and 2000")
        if type(max_length) is not int or not 1 <= max_length <= 512:
            raise FileRiskError("max_length must be between 1 and 512")
        if type(threshold) not in (int, float) or not math.isfinite(threshold) or not 0 <= threshold <= 1:
            raise FileRiskError("Finite threshold between zero and one required")
        self.model_id, self.revision = model_id, revision
        self.max_methods, self.max_length, self.threshold = max_methods, max_length, threshold
        self.local_path = Path(local_path).absolute() if local_path else None
        self._tokenizer = self._model = None
        self._config_metadata, self._asset_hashes = {}, {}
        self.status = "NOT_RUN"

    def _load(self):
        if self._model is not None:
            return
        if not isinstance(self.revision, str) or not re.fullmatch(r"[0-9a-f]{40}", self.revision):
            raise FileRiskError("PINNED_MODEL_REVISION_REQUIRED")
        root = self.local_path
        if root is None or root.is_symlink() or not root.is_dir():
            raise FileRiskError("LOCAL_SAFETENSORS_ASSETS_REQUIRED")
        paths = list(root.rglob("*"))
        if any(p.is_symlink() for p in paths):
            raise FileRiskError("SYMLINK_MODEL_ASSETS_FORBIDDEN")
        if any(p.suffix.lower() in (".bin", ".pt", ".pth", ".pkl", ".pickle") for p in paths):
            raise FileRiskError("PICKLE_MODEL_ASSETS_FORBIDDEN")
        if not (root / "config.json").is_file() or not any(p.suffix == ".safetensors" for p in paths):
            raise FileRiskError("LOCAL_SAFETENSORS_ASSETS_REQUIRED")
        self._asset_hashes = {p.relative_to(root).as_posix(): _sha256(p) for p in paths if p.is_file()}
        try:
            from transformers import AutoModelForSequenceClassification, AutoTokenizer
            self._tokenizer = AutoTokenizer.from_pretrained(str(root), local_files_only=True, trust_remote_code=False)
            model = AutoModelForSequenceClassification.from_pretrained(
                str(root), local_files_only=True, trust_remote_code=False, use_safetensors=True)
            if int(getattr(model.config, "num_labels", 0)) != 4:
                raise FileRiskError("Tesoro checkpoint does not expose four labels")
            self._config_metadata = {"num_labels": 4, "problem_type": getattr(model.config, "problem_type", None),
                                     "id2label": dict(getattr(model.config, "id2label", {}))}
            model.eval()
            self._model = model
            self.status = "AVAILABLE"
        except FileRiskError:
            raise
        except Exception as exc:
            raise FileRiskError("LOCAL_MODEL_RUNTIME_UNAVAILABLE: " + type(exc).__name__) from exc

    def predict(self, methods):
        try:
            self._load()
        except FileRiskError:
            self.status = "BLOCKED"
            raise
        import torch
        output, failures = [], []
        for index, method in enumerate(methods):
            if index >= self.max_methods:
                failures.append({"method_id": method["method_id"], "error": "METHOD_LIMIT_EXCEEDED"})
                continue
            try:
                if len(method["source"].encode()) > 256 * 1024:
                    raise FileRiskError("METHOD_SOURCE_LIMIT_EXCEEDED")
                encoded = self._tokenizer(method["source"], return_tensors="pt", truncation=True, max_length=self.max_length)
                with torch.no_grad():
                    logits = self._model(**encoded).logits
                    if tuple(logits.shape) != (1, 4) or not torch.isfinite(logits).all().item():
                        raise FileRiskError("INVALID_MODEL_LOGITS")
                    scores = torch.sigmoid(logits[0]).tolist()
                if len(scores) != 4 or any(not math.isfinite(v) or not 0 <= v <= 1 for v in scores):
                    raise FileRiskError("INVALID_MODEL_SCORES")
                output.append({"method_id": method["method_id"], "input_sha256": hashlib.sha256(method["source"].encode()).hexdigest(),
                               "name": method["name"], "start_line": method["start_line"], "end_line": method["end_line"],
                               "scores": dict(zip(TESORO_LABEL_ORDER, map(float, scores))),
                               "predicted_labels": [label for label, score in zip(TESORO_LABEL_ORDER, scores) if score >= self.threshold]})
            except Exception as exc:
                failures.append({"method_id": method["method_id"], "error": type(exc).__name__})
        return output, failures

    def provenance(self):
        return {"status": self.status, "experimental": True, "model_id": self.model_id, "model_revision": self.revision,
                "revision_proof": "OPERATOR_CLAIM_NOT_INDEPENDENTLY_VERIFIED", "asset_sha256": self._asset_hashes,
                "activation": "sigmoid", "threshold": self.threshold, "max_length": self.max_length,
                "max_methods_per_file": self.max_methods, "label_order": list(TESORO_LABEL_ORDER),
                "label_mapping_source": TESORO_LABEL_SOURCE, "model_card": TESORO_MODEL_CARD_SOURCE,
                "language_scope": ["Java"], "checkpoint_config": self._config_metadata,
                "license_status": "CHECKPOINT_LICENSE_UNRESOLVED",
                "warning": "Negative synthetic evaluation; warnings only, not calibrated probabilities, effort or priority."}
