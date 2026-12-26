"""Creates and withdraws the issues of an entry."""

from typing import TYPE_CHECKING

from homeassistant.helpers import issue_registry as ir

from ..const import DOMAIN

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from ..models import HomeKitSecureVideoConfigEntry


def async_apply_issue(
    hass: HomeAssistant,
    entry: HomeKitSecureVideoConfigEntry,
    issue: str,
    placeholders: dict[str, str] | None,
) -> None:
    """
    Create the issue with what its text needs, or withdraw it when that is None.

    None of the issues can be fixed from Home Assistant: they are about the camera,
    or about a choice the user makes by reconfiguring the entry.
    """
    if placeholders is None:
        async_withdraw_issue(hass, entry.entry_id, issue)
        return
    ir.async_create_issue(
        hass,
        DOMAIN,
        _issue_id(entry.entry_id, issue),
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key=issue,
        translation_placeholders={
            "entry": entry.title,
            "camera": entry.data["camera_entity_id"],
            **placeholders,
        },
    )


def async_withdraw_issue(hass: HomeAssistant, entry_id: str, issue: str) -> None:
    """Withdraw the issue, if it was there."""
    ir.async_delete_issue(hass, DOMAIN, _issue_id(entry_id, issue))


def _issue_id(entry_id: str, issue: str) -> str:
    """Return an id no other entry uses."""
    return f"{entry_id}_{issue}"
