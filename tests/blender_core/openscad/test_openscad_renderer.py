import pytest
from unittest.mock import patch
import blender_core.openscad.openscad_renderer as renderer

def test_check_openscad_installed_found():
    """Test that check_openscad_installed returns True when executable is found."""
    with patch('shutil.which', return_value='/usr/bin/openscad'):
        assert renderer.check_openscad_installed() is True

def test_check_openscad_installed_not_found():
    """Test that check_openscad_installed returns False when executable is not found."""
    with patch('shutil.which', return_value=None):
        assert renderer.check_openscad_installed() is False
