"""The values an OPACK payload can hold."""

type OpackValue = (
    bool | int | float | str | bytes | list[OpackValue] | dict[str, OpackValue] | None
)
