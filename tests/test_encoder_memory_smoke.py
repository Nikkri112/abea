import pytest

from tools.encoder_memory_smoke import configure_trainable_parameters, mark_aspect


def test_mark_aspect_marks_the_requested_span():
    text = "В придуманном посёлке Ясный Бор библиотекарь подарил детям карту звёздного неба."

    marked = mark_aspect(text, "библиотекарь")

    assert marked == (
        "В придуманном посёлке Ясный Бор <aspect>библиотекарь</aspect> "
        "подарил детям карту звёздного неба."
    )


class FakeParameter:
    def __init__(self, size):
        self.size = size
        self.requires_grad = True

    def requires_grad_(self, value=True):
        self.requires_grad = value
        return self

    def numel(self):
        return self.size


class FakeModule:
    def __init__(self, *sizes):
        self.params = [FakeParameter(size) for size in sizes]

    def parameters(self):
        return iter(self.params)


class FakeBackbone:
    def __init__(self):
        self.embeddings = FakeModule(16)
        self.layers = [FakeModule(size) for size in (1, 2, 3, 4)]

    def parameters(self):
        return (
            parameter
            for module in (self.embeddings, *self.layers)
            for parameter in module.parameters()
        )


@pytest.mark.parametrize(
    ("mode", "trainable_layers", "expected_count"),
    [("frozen", (), 12), ("last-2", (2, 3), 19), ("full", (0, 1, 2, 3), 38)],
)
def test_configure_trainable_parameters(mode, trainable_layers, expected_count):
    backbone = FakeBackbone()
    head = FakeModule(5, 7)

    count = configure_trainable_parameters(backbone, head, mode)

    assert count == expected_count
    assert all(parameter.requires_grad for parameter in head.parameters())
    assert backbone.embeddings.params[0].requires_grad is (mode == "full")
    assert [
        index for index, layer in enumerate(backbone.layers)
        if any(parameter.requires_grad for parameter in layer.parameters())
    ] == list(trainable_layers)
