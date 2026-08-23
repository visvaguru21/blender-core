import os
import pytest
from unittest.mock import patch, mock_open

from blender_core.openscad.template_manager import get_template

@patch('blender_core.openscad.template_manager.EXAMPLES_DIR', '/fake/examples')
@patch('blender_core.openscad.template_manager.USER_TEMPLATES_DIR', '/fake/user')
@patch('os.path.exists', return_value=False)
@patch('os.path.isdir', return_value=True)
@patch('os.listdir')
@patch('builtins.open', new_callable=mock_open, read_data='// Test SCAD code\na = 1;')
@patch('blender_core.openscad.template_manager.parse_scad')
def test_get_template_found_in_examples(mock_parse_scad, mock_file, mock_listdir, mock_isdir, mock_exists):
    def mock_listdir_side_effect(dirname):
        if dirname == '/fake/examples':
            return ['not_this_one.scad', 'my_template.scad', 'other.txt']
        elif dirname == '/fake/user':
            return ['user_template.scad']
        return []

    mock_listdir.side_effect = mock_listdir_side_effect
    mock_parse_scad.return_value = {"parameters": [{"name": "a", "default": 1}], "total_parameters": 1}

    result = get_template('my_template')

    assert result is not None
    assert result["name"] == "my_template"
    assert result["path"] == "/fake/examples/my_template.scad"
    assert result["code"] == "// Test SCAD code\na = 1;"
    assert result["schema"] == {"parameters": [{"name": "a", "default": 1}], "total_parameters": 1}
    mock_file.assert_called_with("/fake/examples/my_template.scad", "r")


@patch('blender_core.openscad.template_manager.EXAMPLES_DIR', '/fake/examples')
@patch('blender_core.openscad.template_manager.USER_TEMPLATES_DIR', '/fake/user')
@patch('os.path.exists', return_value=False)
@patch('os.path.isdir', return_value=True)
@patch('os.listdir')
@patch('builtins.open', new_callable=mock_open, read_data='// User SCAD code\nb = 2;')
@patch('blender_core.openscad.template_manager.parse_scad')
def test_get_template_found_in_user(mock_parse_scad, mock_file, mock_listdir, mock_isdir, mock_exists):
    def mock_listdir_side_effect(dirname):
        if dirname == '/fake/examples':
            return ['not_this_one.scad', 'other.txt']
        elif dirname == '/fake/user':
            return ['user_template.scad', 'another_one.scad']
        return []

    mock_listdir.side_effect = mock_listdir_side_effect
    mock_parse_scad.return_value = {"parameters": [{"name": "b", "default": 2}], "total_parameters": 1}

    result = get_template('user_template')

    assert result is not None
    assert result["name"] == "user_template"
    assert result["path"] == "/fake/user/user_template.scad"
    assert result["code"] == "// User SCAD code\nb = 2;"
    assert result["schema"] == {"parameters": [{"name": "b", "default": 2}], "total_parameters": 1}
    mock_file.assert_called_with("/fake/user/user_template.scad", "r")


@patch('blender_core.openscad.template_manager.EXAMPLES_DIR', '/fake/examples')
@patch('blender_core.openscad.template_manager.USER_TEMPLATES_DIR', '/fake/user')
@patch('os.path.exists', return_value=False)
@patch('os.path.isdir', return_value=True)
@patch('os.listdir')
@patch('builtins.open', new_callable=mock_open, read_data='// Case Test code\n')
@patch('blender_core.openscad.template_manager.parse_scad')
def test_get_template_case_insensitive(mock_parse_scad, mock_file, mock_listdir, mock_isdir, mock_exists):
    def mock_listdir_side_effect(dirname):
        if dirname == '/fake/examples':
            return ['Some_Template.scad']
        return []

    mock_listdir.side_effect = mock_listdir_side_effect
    mock_parse_scad.return_value = {}

    # Query with different casing
    result = get_template('some_template')

    assert result is not None
    assert result["name"] == "Some_Template"
    assert result["path"] == "/fake/examples/Some_Template.scad"
    mock_file.assert_called_with("/fake/examples/Some_Template.scad", "r")


@patch('blender_core.openscad.template_manager.EXAMPLES_DIR', '/fake/examples')
@patch('blender_core.openscad.template_manager.USER_TEMPLATES_DIR', '/fake/user')
@patch('os.path.exists', return_value=False)
@patch('os.path.isdir', return_value=True)
@patch('os.listdir')
def test_get_template_not_found(mock_listdir, mock_isdir, mock_exists):
    def mock_listdir_side_effect(dirname):
        if dirname == '/fake/examples':
            return ['not_this_one.scad']
        elif dirname == '/fake/user':
            return ['user_template.scad']
        return []

    mock_listdir.side_effect = mock_listdir_side_effect

    result = get_template('nonexistent')

    assert result is None
