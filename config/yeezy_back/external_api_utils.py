import json
import logging
from urllib.error import HTTPError, URLError
from urllib.request import urlopen


logger = logging.getLogger(__name__)


class ExternalApiError(Exception):
    pass


def request_bytes(request, timeout=10):
    try:
        with urlopen(request, timeout=timeout) as response:
            return response.read()
    except HTTPError as error:
        logger.warning("External API returned HTTP %s.", error.code)
        raise ExternalApiError("El servicio externo rechazó la solicitud.") from error
    except URLError as error:
        logger.warning("Could not reach an external API: %s", error.reason)
        raise ExternalApiError("No se pudo conectar con el servicio externo.") from error
    except (TimeoutError, OSError) as error:
        logger.warning("External API request failed: %s", error)
        raise ExternalApiError("No se pudo conectar con el servicio externo.") from error


def request_json(request, timeout=10):
    response = request_bytes(request, timeout)
    try:
        return json.loads(response)
    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        raise ExternalApiError("El servicio externo devolvió una respuesta no válida.") from error
