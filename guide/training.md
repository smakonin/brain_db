# Train and test classifiers

Run the [epoch selection](epochs.md) first. Training examples have axes **example, channel, sample**. The library keeps the original action strings and produces integer class IDs on request.

## Hold out subjects

```python
from collections import Counter
train, test = data.split(test_size=0.2, seed=42)
assert set(train.groups).isdisjoint(test.groups)
print(Counter(train.y), Counter(test.y))
y_train, classes = train.encode()
y_test, _ = test.encode(classes)
```

The split groups by database subject ID. It is reproducible and does not stratify by class. It needs two or more participants. Inspect both class distributions and fit preprocessing only on training examples. Reuse the training class order.

## Hold out a dataset

```python
train, test = data.split(holdout="BCICIV_1")
print({r.dataset for r in train.rows}, {r.dataset for r in test.rows})
```

Holdout selects records by dataset. The library cannot identify a participant represented by different pseudonyms across corpora. TUEG and TUSZ can overlap and require separate linkage review. To follow an official training and evaluation protocol, filter `partitions` explicitly. The split helper creates a new experiment.

## Classical machine learning

To compare the same classifier on MariaDB and EDF+ data, [reproduce the MOABB classification experiment](performance.md#moabb-classification). It uses 20 EEGMMI participants, with each participant held out once.

A runnable [motor imagery example](https://github.com/smakonin/brain_db/blob/main/examples/motor_imagery.py) uses log variance per channel and linear discriminant analysis. Run it from the repository root after loading both corpora.

```bash
python3 -m pip install scikit-learn
python3 examples/motor_imagery.py
```

## Neural network input

Install PyTorch separately. The following produces a minibatch iterator for one-dimensional convolutions. Use a fixed class map and calculate normalization statistics only on the training data.

```python
import torch
from torch.utils.data import DataLoader, TensorDataset

y_train, classes = train.encode()
X = torch.as_tensor(train.X, dtype=torch.float32)
y = torch.as_tensor(y_train, dtype=torch.long)
loader = DataLoader(TensorDataset(X, y), batch_size=32, shuffle=True)
for signals, labels in loader:
    print(signals.shape, labels.shape)
    break
```

For a subject split or a corpus split, compute `y_train, classes = train.encode()` again after changing the split. Check for artifacts, missing values and class imbalance before training.
