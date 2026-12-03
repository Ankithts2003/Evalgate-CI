from pathlib import Path

from evalgate_core.dataset import load_dataset


def test_load_golden_dataset() -> None:
    dataset = load_dataset(Path(__file__).parents[1] / "datasets" / "golden" / "golden-qa.yaml")

    assert dataset.name == "people-operations-golden"
    assert len(dataset.cases) >= 5
    assert any(case.is_unanswerable for case in dataset.cases)
