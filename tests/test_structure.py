import ast
import json
from pathlib import Path
import py_compile
import tomllib

from custom_components.omniremote.const import DOMAIN, KEY_LABELS, STANDARD_KEYS

ROOT = Path(__file__).resolve().parent.parent
CORE = ROOT.parent / "omniremote"
COMPONENT = ROOT / "custom_components" / "omniremote"


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_manifest_and_hacs_metadata():
    manifest = load_json(COMPONENT / "manifest.json")
    assert manifest["domain"] == DOMAIN == COMPONENT.name
    assert manifest["name"] == "OmniRemote"
    assert manifest["config_flow"] is True
    assert manifest["integration_type"] == "hub"
    assert manifest["iot_class"] == "local_polling"
    assert manifest["requirements"] == []
    assert manifest["version"] == "0.1.0"

    hacs = load_json(ROOT / "hacs.json")
    assert hacs["name"] == "OmniRemote"
    assert hacs["render_readme"] is True
    assert hacs["homeassistant"] == "2024.6.0"
    assert hacs["content_in_root"] is False


def test_version_matches_core_repository():
    core = tomllib.loads((CORE / "pyproject.toml").read_text(encoding="utf-8"))
    manifest = load_json(COMPONENT / "manifest.json")
    assert core["project"]["version"] == manifest["version"]


def test_core_canonical_keys_match_translation_buttons():
    tree = ast.parse((CORE / "omniremote" / "keys.py").read_text(encoding="utf-8"))
    core_keys = None
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == "STANDARD_KEYS"
            for target in node.targets
        ):
            core_keys = tuple(ast.literal_eval(node.value))
        elif (
            isinstance(node, ast.AnnAssign)
            and isinstance(node.target, ast.Name)
            and node.target.id == "STANDARD_KEYS"
        ):
            core_keys = tuple(ast.literal_eval(node.value))
    assert core_keys is not None
    assert core_keys == STANDARD_KEYS

    for language in ("en", "zh-Hans"):
        translations = load_json(COMPONENT / "translations" / f"{language}.json")
        buttons = translations["entity"]["button"]
        assert set(buttons) == set(KEY_LABELS) - {"power"}
        assert translations["entity"]["switch"]["power"]["name"]
        assert translations["entity"]["binary_sensor"]["connectivity"]["name"]


def test_config_flow_translation_keys_cover_all_errors():
    translation = load_json(COMPONENT / "translations" / "en.json")
    assert set(translation["config"]["error"]) == {"cannot_connect", "invalid_connection"}
    assert "already_configured" in translation["config"]["abort"]
    assert translation["config"]["step"]["user"]["data"]
    assert translation["options"]["step"]["init"]["data"]


def test_strings_json_is_present_and_valid():
    strings = load_json(COMPONENT / "strings.json")
    assert strings["config"]["step"]["user"]["title"]


def test_all_python_files_compile():
    for path in COMPONENT.rglob("*.py"):
        py_compile.compile(str(path), doraise=True)


def test_readme_and_license():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "中文说明" in readme
    assert "Installation" in readme
    license_text = (ROOT / "LICENSE").read_text(encoding="utf-8")
    assert license_text.startswith("MIT License")
    assert "WITHOUT WARRANTY" in license_text


def test_no_site_specific_values_are_embedded():
    forbidden = [
        ".".join(("192", "168", "90", "179")),
        ":".join(("54", "F2", "9F", "53", "CC", "69")),
        "".join(("seen", "zus")),
        "".join(("HA", "-Remote")),
        ":".join(("E3", "00", "7A", "BB", "C0", "55")),
    ]
    allowed_suffixes = {".py", ".yaml", ".yml", ".json", ".md", ".toml", ".txt"}
    ignored = {".git", "__pycache__", ".pytest_cache", ".venv", "venv", "node_modules"}
    hits = []
    for path in ROOT.rglob("*"):
        if not path.is_file() or path.suffix not in allowed_suffixes:
            continue
        if any(part in ignored for part in path.parts):
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for value in forbidden:
            if value.lower() in text.lower():
                hits.append((str(path.relative_to(ROOT)), value))
    assert hits == []


def test_no_direct_home_assistant_runtime_dependency():
    manifest = load_json(COMPONENT / "manifest.json")
    assert manifest["requirements"] == []
    client = (COMPONENT / "client.py").read_text(encoding="utf-8")
    assert "custom_components.omniremote" not in client  # no self-imports
