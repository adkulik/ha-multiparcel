"""Microsoft sign-in with the app registration of the user."""
from __future__ import annotations

from homeassistant.components.application_credentials import AuthImplementation, AuthorizationServer, ClientCredential
from homeassistant.core import HomeAssistant

from .const import DATA_TENANT, PERSONAL_TENANT


async def async_get_auth_implementation(
    hass: HomeAssistant, auth_domain: str, credential: ClientCredential
) -> AuthImplementation:
    """The sign-in address depends on the tenant, which the flow or the entry has put into hass.data."""
    base = f"https://login.microsoftonline.com/{hass.data.get(DATA_TENANT, PERSONAL_TENANT)}/oauth2/v2.0"
    return AuthImplementation(
        hass, auth_domain, credential, AuthorizationServer(f"{base}/authorize", f"{base}/token")
    )


async def async_get_description_placeholders(hass: HomeAssistant) -> dict[str, str]:
    """For the dialog that asks for the credentials."""
    return {
        "entra_url": "https://entra.microsoft.com/",
        "redirect_uri": "https://my.home-assistant.io/redirect/oauth",
    }
