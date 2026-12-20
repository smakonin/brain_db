"""Classify left vs right motor imagery with a subject-disjoint test set."""

from collections import Counter
import numpy as np
from sklearn.discriminant_analysis import LinearDiscriminantAnalysis
from sklearn.metrics import balanced_accuracy_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from brain_db import BrainDB


def log_variance(batch):
    return np.log(np.maximum(batch.X.var(axis=2), 1e-12))


def main():
    with BrainDB() as db:
        data = db.epochs(
            datasets=["EEGMMI", "BCICIV_1"],
            channels=["C3", "Cz", "C4"],
            labels=["MI:left", "MI:right"],
            tmin=0.5,
            tmax=3.5,
            fs=160,
            unit="uV",
        )
    train, test = data.split(holdout="BCICIV_1")
    for batch in (train, test):
        print(Counter(batch.y))
        if set(batch.y) != {"MI:left", "MI:right"}:
            raise ValueError("Both classes must occur in each split.")
        if not np.isfinite(batch.X).all():
            raise ValueError("Review artifacts and missing samples before fitting.")
    clf = make_pipeline(
        StandardScaler(), LinearDiscriminantAnalysis(solver="lsqr", shrinkage="auto")
    )
    clf.fit(log_variance(train), train.y)
    pred = clf.predict(log_variance(test))
    print("Balanced accuracy", balanced_accuracy_score(test.y, pred))


if __name__ == "__main__":
    main()
