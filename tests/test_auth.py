from types import SimpleNamespace

import pytest
import torch

from auth import AuthenticationModule


def test_aggregate_predictions_uses_configured_sensor_weights():
    module = AuthenticationModule.__new__(AuthenticationModule)
    module.config = SimpleNamespace(
        sensor_weights={
            "sensor_acc": 3.0,
            "sensor_gyro": 1.0,
        }
    )

    assert module.aggregate_predictions({"sensor_acc": 0.2, "sensor_gyro": 0.6}) == pytest.approx(0.3)


def test_zip_embeddings_builds_inference_tensor_from_current_and_baseline():
    module = AuthenticationModule.__new__(AuthenticationModule)
    module.config = SimpleNamespace(max_inferences=10)

    tensor = module.zip_embeddings(
        current=[1.0, 2.0],
        baseline={"t1": [3.0, 4.0], "t2": [5.0, 6.0]},
        count=2,
    )

    assert isinstance(tensor, torch.Tensor)
    assert tensor.shape == (2, 2, 2)
    assert tensor[:, :, 0].tolist() == [[1.0, 2.0], [1.0, 2.0]]


def test_zip_embeddings_requires_baseline_embedding():
    module = AuthenticationModule.__new__(AuthenticationModule)
    module.config = SimpleNamespace(max_inferences=10)

    with pytest.raises(ValueError, match="baseline embedding"):
        module.zip_embeddings(current=[1.0, 2.0], baseline={}, count=2)
