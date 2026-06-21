"""Small reusable UI widgets and helpers for PaperVault screens."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Horizontal
from textual.widgets import Input, Label


class LabeledInput(Horizontal):
    """A label paired with an Input, used in forms.

    Access the inner :class:`~textual.widgets.Input` via :attr:`input`.
    """

    DEFAULT_CSS = """
    LabeledInput {
        height: auto;
        margin: 0 0 1 0;
    }
    LabeledInput > Label {
        width: 14;
        padding: 1 1 0 0;
        color: $text-muted;
    }
    LabeledInput > Input {
        width: 1fr;
    }
    """

    def __init__(
        self,
        label: str,
        value: str = "",
        password: bool = False,
        placeholder: str = "",
        input_id: str | None = None,
    ) -> None:
        super().__init__()
        self._label = label
        self._value = value
        self._password = password
        self._placeholder = placeholder
        self._input_id = input_id

    def compose(self) -> ComposeResult:
        yield Label(self._label)
        self.input = Input(
            value=self._value,
            password=self._password,
            placeholder=self._placeholder,
            id=self._input_id,
        )
        yield self.input

    @property
    def value(self) -> str:
        return self.input.value
