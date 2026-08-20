import pytest
from unittest.mock import patch, MagicMock
from blender_core.mcp.fusion_mcp_client import FusionMCPClient

@pytest.fixture
def client():
    return FusionMCPClient()

def test_is_connected_success(client):
    with patch("urllib.request.urlopen") as mock_urlopen:
        mock_resp = MagicMock()
        mock_resp.status = 200
        mock_urlopen.return_value.__enter__.return_value = mock_resp

        assert client.is_connected() is True

def test_is_connected_failure_status(client):
    with patch("urllib.request.urlopen") as mock_urlopen:
        mock_resp = MagicMock()
        mock_resp.status = 500
        mock_urlopen.return_value.__enter__.return_value = mock_resp

        assert client.is_connected() is False

def test_is_connected_exception(client):
    with patch("urllib.request.urlopen") as mock_urlopen:
        mock_urlopen.side_effect = Exception("Connection Refused")

        assert client.is_connected() is False
