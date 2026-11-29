"""Entry-scoped account controls that any cloud provider can advertise to the panel."""
from dataclasses import dataclass

from homeassistant.core import SupportsResponse

from .entry_actions import register


@dataclass(frozen=True)
class CloudAccount:
    provider: str
    status_action: str
    logout_action: str

    login_step: str

    def describe(self):
        return {"provider": self.provider, "status_action": self.status_action,
                "logout_action": self.logout_action, "login_step": self.login_step}

    def register(self, hass, entry, status, logout):
        for action, handler in ((self.status_action, status), (self.logout_action, logout)):
            register(hass, entry, action, handler, admin=True, supports_response=SupportsResponse.ONLY)
