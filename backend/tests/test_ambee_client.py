import httpx
import pytest

from app.services.ambee_client import (
    AmbeeAuthError,
    AmbeeClient,
    AmbeeConnectionError,
    AmbeeInvalidResponseError,
    AmbeeNotConfiguredError,
    AmbeeServerError,
    AmbeeTimeoutError,
)
from tests.conftest import SAMPLE_AMBEE_RESPONSE


class _FakeResponse:
    def __init__(self, status_code, json_data=None, raise_json_error=False):
        self.status_code = status_code
        self._json_data = json_data
        self._raise_json_error = raise_json_error

    def json(self):
        if self._raise_json_error:
            raise ValueError("bad json")
        return self._json_data


class _FakeAsyncClient:
    def __init__(self, response=None, exc=None):
        self._response = response
        self._exc = exc

    async def get(self, url, params=None, headers=None):
        if self._exc:
            raise self._exc
        return self._response

    async def aclose(self):
        pass


@pytest.mark.asyncio
async def test_get_cyclones_success(settings_with_ambee):
    fake = _FakeAsyncClient(response=_FakeResponse(200, SAMPLE_AMBEE_RESPONSE))
    client = AmbeeClient(settings=settings_with_ambee, client=fake)
    data = await client.get_cyclones(15.5, 82.3)
    assert data == SAMPLE_AMBEE_RESPONSE


@pytest.mark.asyncio
async def test_get_cyclones_auth_failure(settings_with_ambee):
    fake = _FakeAsyncClient(response=_FakeResponse(401))
    client = AmbeeClient(settings=settings_with_ambee, client=fake)
    with pytest.raises(AmbeeAuthError):
        await client.get_cyclones(15.5, 82.3)


@pytest.mark.asyncio
async def test_get_cyclones_timeout(settings_with_ambee):
    settings_with_ambee.HTTP_MAX_RETRIES = 0
    fake = _FakeAsyncClient(exc=httpx.TimeoutException("timed out"))
    client = AmbeeClient(settings=settings_with_ambee, client=fake)
    with pytest.raises(AmbeeTimeoutError):
        await client.get_cyclones(15.5, 82.3)


@pytest.mark.asyncio
async def test_get_cyclones_connection_error(settings_with_ambee):
    settings_with_ambee.HTTP_MAX_RETRIES = 0
    fake = _FakeAsyncClient(exc=httpx.ConnectError("no route"))
    client = AmbeeClient(settings=settings_with_ambee, client=fake)
    with pytest.raises(AmbeeConnectionError):
        await client.get_cyclones(15.5, 82.3)


@pytest.mark.asyncio
async def test_get_cyclones_server_error(settings_with_ambee):
    settings_with_ambee.HTTP_MAX_RETRIES = 0
    fake = _FakeAsyncClient(response=_FakeResponse(500))
    client = AmbeeClient(settings=settings_with_ambee, client=fake)
    with pytest.raises(AmbeeServerError):
        await client.get_cyclones(15.5, 82.3)


@pytest.mark.asyncio
async def test_get_cyclones_invalid_json(settings_with_ambee):
    fake = _FakeAsyncClient(response=_FakeResponse(200, raise_json_error=True))
    client = AmbeeClient(settings=settings_with_ambee, client=fake)
    with pytest.raises(AmbeeInvalidResponseError):
        await client.get_cyclones(15.5, 82.3)


@pytest.mark.asyncio
async def test_get_cyclones_missing_api_key(settings_no_ambee):
    client = AmbeeClient(settings=settings_no_ambee, client=_FakeAsyncClient())
    with pytest.raises(AmbeeNotConfiguredError):
        await client.get_cyclones(15.5, 82.3)
