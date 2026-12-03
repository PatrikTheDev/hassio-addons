#!/usr/bin/env python3
"""Offline behavior checks for the HyperHDR add-on downloader, update helper, and metadata.

Run directly with ``python3 addon-hyperhdr/tests/test_addon.py`` after
installing ``PyYAML==6.0.2`` (the version installed by CI). The tests replace
curl at the process boundary, so they require neither Docker nor network
access.
"""

from __future__ import annotations

import os
from pathlib import Path
import subprocess
import tempfile
import unittest

try:
    import yaml
except ImportError as error:
    raise RuntimeError("Install PyYAML==6.0.2 to run the HyperHDR add-on tests") from error


REPO_ROOT = Path(__file__).resolve().parents[2]
ADDON_DIR = REPO_ROOT / "addon-hyperhdr"
CONFIG_FILE = ADDON_DIR / "config.yaml"
TRANSLATIONS_FILE = ADDON_DIR / "translations/en.yaml"
DOWNLOADER = ADDON_DIR / "download-hyperhdr.sh"
UPDATE_VERSION = REPO_ROOT / ".github/scripts/update-hyperhdr-version.sh"
RELEASE_BASE = "https://github.com/awawa-dev/HyperHDR/releases/download"
RELEASES_API = "https://api.github.com/repos/awawa-dev/HyperHDR/releases?per_page=30"

DOWNLOAD_CURL = r'''#!/usr/bin/env python3
import io
import os
from pathlib import Path
import sys
import tarfile

arguments = sys.argv[1:]
url = arguments[-1]
with Path(os.environ["CURL_LOG"]).open("a") as log:
    log.write(url + "\n")

output = Path(arguments[arguments.index("--output") + 1])
with tarfile.open(output, "w:gz", compresslevel=0) as archive:
    entry = tarfile.TarInfo("bin/hyperhdr")
    entry.mode = 0o755
    entry.size = 10 * 1024 * 1024
    archive.addfile(entry, io.BytesIO(b"\0" * entry.size))
'''

# The newest release is a beta that upstream did not mark as a prerelease;
# the helper must skip it and pick the newest vX.Y.Z.0 tag.
UPDATE_CURL_TEMPLATE = r'''#!/usr/bin/env python3
import json
import os
from pathlib import Path
import sys

url = sys.argv[-1]
with Path(os.environ["CURL_LOG"]).open("a") as log:
    log.write(url + "\n")

if url.endswith("/releases?per_page=30"):
    print(json.dumps([
        {"tag_name": "v23.0.0.0beta1", "draft": False, "prerelease": False},
        {"tag_name": "latest-build", "draft": False, "prerelease": True},
        {"tag_name": "v22.1.0.0", "draft": False, "prerelease": False},
        {"tag_name": "v22.0.0.0", "draft": False, "prerelease": False},
    ]))
    raise SystemExit(0)
if url.endswith("HyperHDR-22.1.0.bookworm-x86_64.tar.gz"):
    raise SystemExit(0)
if url.endswith("HyperHDR-22.1.0.bookworm-aarch64.tar.gz"):
    ARM_RESULT
raise SystemExit("unexpected curl URL: " + url)
'''
UPDATE_CURL_MISSING_ARM = UPDATE_CURL_TEMPLATE.replace(
    "ARM_RESULT", 'print("asset intentionally absent", file=sys.stderr)\n    raise SystemExit(22)'
)
UPDATE_CURL_SUCCESS = UPDATE_CURL_TEMPLATE.replace("ARM_RESULT", "raise SystemExit(0)")

EXPECTED_UPDATE_URLS = [
    RELEASES_API,
    f"{RELEASE_BASE}/v22.1.0.0/HyperHDR-22.1.0.bookworm-x86_64.tar.gz",
    f"{RELEASE_BASE}/v22.1.0.0/HyperHDR-22.1.0.bookworm-aarch64.tar.gz",
]


class HyperHDRAddonTests(unittest.TestCase):
    """Public downloader, update-helper, and add-on metadata contracts."""

    def _make_executable(self, directory: Path, name: str, contents: str) -> Path:
        executable = directory / name
        executable.write_text(contents)
        executable.chmod(0o755)
        return executable

    def _write_config_fixture(self, workspace: Path) -> tuple[Path, str]:
        config_dir = workspace / "addon-hyperhdr"
        config_dir.mkdir()
        config_file = config_dir / "config.yaml"
        contents = CONFIG_FILE.read_text().replace('version: "22.0.0"', 'version: "21.0.0"', 1)
        config_file.write_text(contents)
        return config_file, contents

    def _run_downloader(self, version: str, architecture: str) -> tuple[subprocess.CompletedProcess[str], Path]:
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        bin_dir = root / "bin"
        bin_dir.mkdir()
        self._make_executable(bin_dir, "curl", DOWNLOAD_CURL)
        curl_log = root / "curl.log"
        output_dir = root / "output"
        output_dir.mkdir()
        result = subprocess.run(
            ["bash", str(DOWNLOADER), version, architecture, str(output_dir)],
            env=os.environ | {"PATH": f"{bin_dir}:{os.environ['PATH']}", "CURL_LOG": str(curl_log)},
            text=True,
            capture_output=True,
            check=False,
        )
        return result, curl_log

    def _run_update_helper(
        self, workspace: Path, curl_script: str
    ) -> tuple[subprocess.CompletedProcess[str], Path]:
        bin_dir = workspace / "bin"
        bin_dir.mkdir()
        self._make_executable(bin_dir, "curl", curl_script)
        curl_log = workspace / "curl.log"
        github_env = workspace / "github.env"
        result = subprocess.run(
            ["bash", str(UPDATE_VERSION)],
            env=os.environ
            | {
                "PATH": f"{bin_dir}:{os.environ['PATH']}",
                "CURL_LOG": str(curl_log),
                "GITHUB_ENV": str(github_env),
                "GITHUB_WORKSPACE": str(workspace),
            },
            text=True,
            capture_output=True,
            check=False,
        )
        return result, curl_log

    def test_downloader_maps_supported_architectures_to_bookworm_assets(self) -> None:
        """The supported HA architectures select HyperHDR's Debian bookworm archives."""
        expected_urls = {
            "amd64": f"{RELEASE_BASE}/v22.0.0.0/HyperHDR-22.0.0.bookworm-x86_64.tar.gz",
            "aarch64": f"{RELEASE_BASE}/v22.0.0.0/HyperHDR-22.0.0.bookworm-aarch64.tar.gz",
        }

        for architecture, expected_url in expected_urls.items():
            with self.subTest(architecture=architecture):
                result, curl_log = self._run_downloader("22.0.0", architecture)

                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(curl_log.read_text().splitlines(), [expected_url])

    def test_downloader_rejects_unsupported_input_before_requesting_an_asset(self) -> None:
        """Unsupported platforms and non-stable versions cannot trigger a download."""
        for version, architecture, message in (
            ("22.0.0", "armhf", "Unsupported architecture: armhf"),
            ("22.0.0beta2", "amd64", "Invalid version format: 22.0.0beta2"),
            ("22.0.0.0", "amd64", "Invalid version format: 22.0.0.0"),
        ):
            with self.subTest(version=version, architecture=architecture):
                result, curl_log = self._run_downloader(version, architecture)

                self.assertNotEqual(result.returncode, 0)
                self.assertIn(message, result.stderr)
                self.assertFalse(curl_log.exists())

    def test_update_helper_does_not_mutate_config_when_a_required_asset_is_missing(self) -> None:
        """A failed aarch64 validation stops the version update before its write."""
        with tempfile.TemporaryDirectory() as tempdir:
            workspace = Path(tempdir)
            config_file, before = self._write_config_fixture(workspace)
            result, curl_log = self._run_update_helper(workspace, UPDATE_CURL_MISSING_ARM)

            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Required asset not found for aarch64", result.stderr)
            self.assertEqual(config_file.read_text(), before)
            self.assertEqual(curl_log.read_text().splitlines(), EXPECTED_UPDATE_URLS)

    def test_update_helper_skips_betas_and_atomically_replaces_only_the_version(self) -> None:
        """The newest stable vX.Y.Z.0 tag replaces the version line without changing metadata."""
        with tempfile.TemporaryDirectory() as tempdir:
            workspace = Path(tempdir)
            config_file, before = self._write_config_fixture(workspace)
            before_inode = config_file.stat().st_ino
            result, curl_log = self._run_update_helper(workspace, UPDATE_CURL_SUCCESS)

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotEqual(config_file.stat().st_ino, before_inode)
            self.assertEqual(
                config_file.read_text(),
                before.replace('version: "21.0.0"', 'version: "22.1.0"', 1),
            )
            updated = yaml.safe_load(config_file.read_text())
            expected = yaml.safe_load(before)
            expected["version"] = "22.1.0"
            self.assertEqual(updated, expected)
            self.assertEqual(list(config_file.parent.glob("config.yaml.tmp.*")), [])
            self.assertEqual(curl_log.read_text().splitlines(), EXPECTED_UPDATE_URLS)

    def test_config_exposes_the_fixed_host_network_contract(self) -> None:
        """Metadata advertises only supported platforms and HyperHDR's fixed UI."""
        config = yaml.safe_load(CONFIG_FILE.read_text())

        self.assertFalse((ADDON_DIR / "config.json").exists())
        self.assertEqual(config["version"], "22.0.0")
        self.assertEqual(config["slug"], "hyperhdr")
        self.assertEqual(config["arch"], ["amd64", "aarch64"])
        self.assertIs(config["host_network"], True)
        self.assertEqual(config["image"], "ghcr.io/patrikthedev/addon-hyperhdr")
        self.assertEqual(config["webui"], "http://[HOST]:[PORT:8090]")
        self.assertNotIn("ports", config)
        self.assertNotIn("ports_description", config)

    def test_admin_password_translation_explains_the_safe_bootstrap_contract(self) -> None:
        """The configuration UI documents the password bootstrap safeguards."""
        translations = yaml.safe_load(TRANSLATIONS_FILE.read_text())
        admin_password = translations["configuration"]["admin_password"]

        self.assertEqual(admin_password["name"], "Admin password")
        description = admin_password["description"]
        self.assertIn("minimum 8 characters", description)
        self.assertIn("default password", description)
        self.assertIn("initial startup", description)
        self.assertIn("existing non-default password is not overwritten", description)


if __name__ == "__main__":
    unittest.main()
