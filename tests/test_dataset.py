from pathlib import Path

from evalgate_core.dataset import dataset_hash, load_dataset


def test_load_golden_dataset() -> None:
    dataset = load_dataset(Path(__file__).parents[1] / "datasets" / "golden" / "golden-qa.yaml")

    assert dataset.name == "people-operations-golden"
    assert len(dataset.cases) >= 50
    assert sum(1 for case in dataset.cases if case.is_unanswerable) >= 5
    assert dataset_hash(dataset).startswith("sha256:")
