import numpy as np
import pandas as pd


def classify_feed(ratio: pd.Series) -> pd.Series:
    labels = pd.cut(
        ratio,
        bins=[-np.inf, 0.8, 1.1, np.inf],
        labels=["underfed", "adequate", "overfed"],
        right=False,
    ).astype(str)
    return labels.mask(ratio.isna(), "missing")
