from __future__ import annotations

from typing import TYPE_CHECKING, Any, Callable, Sequence

from gradio.components.base import FormComponent, Component

class MagicQuillV2(FormComponent):
    def __init__(
        self,
        value: str | Callable | None = None,
        *,
        theme: str | None = None,
        url: str | None = None,
        visible: bool = True,
        render: bool = True,
    ):
        self.theme = theme
        self.url = url
        super().__init__(
            value=value,
            render=render,
        )

    def preprocess(self, payload: Any) -> Any:
        """
        Parameters:
            payload: the data entered in the component.
        Returns:
            Passes the value into the function.
        """
        # print("preprocess", payload)
        return payload

    def postprocess(self, value: Any) -> Any:
        """
        Parameters:
            value: Expects value returned from function.
        Returns:
            The value to display in the component.
        """
        return value

    def api_info(self) -> dict[str, Any]:
        return {"type": "object"}

    def example_payload(self) -> Any:
        return "Hello!!"

    def example_value(self) -> Any:
        return "Hello!!"
