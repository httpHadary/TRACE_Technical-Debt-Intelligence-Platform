"""Original RemovalModel fit/predict algorithm; optional numpy/sklearn runtime.

Ported without changing the conditional-hazard fit algorithm from
kaggle_auxiliary/td360_aux/models.py. No artifact is loaded or fitted on import.
"""
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from .contracts import auxiliary_output


def vectorizer():
    return TfidfVectorizer(lowercase=True, ngram_range=(1, 2), max_features=20000,
                          min_df=1, strip_accents=None, dtype=np.float64)


class RemovalModel:
    """Three conditional interval hazards; cumulative risks coherent by construction.

    Labels [event_by_30,event_by_60,event_by_90] are used only in fit. The predictor
    does not see realized survival, removal dates or which future risk set applies.
    """
    def fit(self, requests, targets, c):
        y = np.asarray(targets)
        if (y.ndim != 2 or y.shape[1] != 3 or not np.isin(y, (0, 1)).all()
                or (np.diff(y, axis=1) < 0).any()):
            raise ValueError('Monotone binary horizon labels required')
        self.vectorizer = vectorizer()
        x = self.vectorizer.fit_transform([r.text for r in requests])
        self.heads = []
        self.baseline_hazards = []
        for j in range(3):
            at_risk = np.ones(len(y), dtype=bool) if j == 0 else y[:, j-1] == 0
            if not at_risk.any():
                self.heads.append(('NO_TRAINING_RISK_SET', 0.))
                self.baseline_hazards.append(0.)
                continue
            target = y[at_risk, j]
            self.baseline_hazards.append(float(target.mean()))
            if len(np.unique(target)) < 2:
                self.heads.append(('SINGLE_CLASS_CONSTANT', float(target[0])))
            else:
                model = LogisticRegression(C=c, max_iter=1000, solver='liblinear', random_state=631007)
                model.fit(x[at_risk], target)
                self.heads.append(('LOGISTIC', model))
        self.c = c
        return self

    def predict(self, requests):
        x = self.vectorizer.transform([r.text for r in requests])
        hazards = np.stack([head.predict_proba(x)[:, list(head.classes_).index(1)]
                            if kind == 'LOGISTIC' else np.full(len(requests), head)
                            for kind, head in self.heads], axis=1)
        risk = 1-np.cumprod(1-hazards, axis=1)
        if not np.isfinite(risk).all() or (risk < 0).any() or (risk > 1).any() or (np.diff(risk, axis=1) < 0).any():
            raise ValueError('Invalid native cumulative risk; no sorting/repair')
        return [dict(auxiliary_output('comment_removal_risk', r, p.tolist(), 'probability'),
                     interval_hazards=q.tolist(), semantics='comment removal, not verified repayment')
                for r, p, q in zip(requests, risk, hazards)]

    @property
    def baseline(self):
        return 1-np.cumprod(1-np.asarray(self.baseline_hazards))
