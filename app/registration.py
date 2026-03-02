import httpx
from loguru import logger

from app import Settings

_logger = logger.bind(classname="Registration")

_REGISTER_URL = f"{Settings.registry_url}/api/v2/plugin/register"


async def register_with_registry() -> tuple[str, str]:
    _logger.info(f"Registering with registry at {_REGISTER_URL}")

    async with httpx.AsyncClient() as client:
        response = await client.post(
            _REGISTER_URL,
            json={
                "registration_key": Settings.registration_key,
                "base_url": Settings.plugin_base_url,
                "version": Settings.plugin_version,
            },
            timeout=10.0,
        )
        response.raise_for_status()

    data = response.json()
    plugin_id = data["plugin_id"]
    token = data["token"]

    _logger.info(f"Registered successfully (plugin_id={plugin_id})")
    return plugin_id, token


async def verify_token(token: str) -> None:
    verify_url = f"{Settings.registry_url}/api/v2/plugin/verify"

    async with httpx.AsyncClient() as client:
        response = await client.get(
            verify_url,
            headers={"Authorization": f"Bearer {token}"},
            timeout=10.0,
        )
        response.raise_for_status()

    _logger.info("Token verified successfully")
