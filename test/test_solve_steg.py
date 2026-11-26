"""Tests for solve-steg. Images are generated here, so the tests do not depend
on binary fixtures. Run from the repo root with `python3 -m pytest`."""
import importlib.util
import os
import subprocess
import sys

import numpy as np
import pytest
from PIL import Image

ROOT = os.path.join(os.path.dirname(__file__), "..")
SCRIPT = os.path.join(ROOT, "solve-steg.py")

_spec = importlib.util.spec_from_file_location("solve_steg", SCRIPT)
S = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(S)


def run_cli(*args):
    return subprocess.run([sys.executable, SCRIPT, *args], capture_output=True, text=True)


@pytest.fixture
def rgba_image(tmp_path):
    # 4x4 image with a known value per channel, so bitplanes can be checked exactly
    arr = np.zeros((4, 4, 4), dtype=np.uint8)
    arr[..., 0] = 0b10110010   # R = 178
    arr[..., 1] = 0b01101001   # G = 105
    arr[..., 2] = 255          # B
    arr[..., 3] = 0            # A
    path = tmp_path / "in.png"
    Image.fromarray(arr, "RGBA").save(path)
    return path


# ─── helpers ─────────────────────────────────────────────────────────────────

def test_as_rgba_handles_common_modes():
    for mode in ("L", "P", "RGB", "RGBA"):
        img = Image.new(mode, (3, 2))
        arr = S.as_rgba(img)
        assert arr.shape == (2, 3, 4)
        assert arr.min() >= 0 and arr.max() <= 1


def test_float_round_trip_is_exact_for_every_byte_value():
    v = np.arange(256, dtype=np.uint8)
    assert np.array_equal((v / 255.0 * 255).astype(np.uint8), v)


# ─── transformations ─────────────────────────────────────────────────────────

def test_bitplanes_match_known_bits(rgba_image, tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    img = Image.open(rgba_image).convert("RGBA")
    S.extract_bitplanes(img, str(out))
    for bit in range(8):
        plane = np.array(Image.open(out / f"R_bit{bit}.png")) > 0
        assert plane[0, 0] == bool((178 >> bit) & 1), bit
        plane_g = np.array(Image.open(out / f"G_bit{bit}.png")) > 0
        assert plane_g[0, 0] == bool((105 >> bit) & 1), bit


def test_lsb_matches_lowest_bit(rgba_image, tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    S.save_LSB(Image.open(rgba_image).convert("RGBA"), str(out))
    lsb_r = np.array(Image.open(out / "R_LSB.png")) > 0
    assert lsb_r[0, 0] == bool(178 & 1)


def test_full_channel_keeps_only_that_channel(rgba_image, tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    S.save_full_channels(Image.open(rgba_image).convert("RGBA"), str(out))
    full_g = np.array(Image.open(out / "full_G.png"))
    assert full_g[0, 0, 0] == 0 and full_g[0, 0, 1] == 105 and full_g[0, 0, 2] == 0


def test_inverted_image(rgba_image, tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    S.save_inverted(Image.open(rgba_image).convert("RGBA"), str(out))
    inv = np.array(Image.open(out / "inverted.png"))
    assert inv[0, 0, 2] == 0  # blue was 255


# ─── command line ────────────────────────────────────────────────────────────

def test_cli_generates_all_outputs(rgba_image, tmp_path):
    out = tmp_path / "planes"
    r = run_cli(str(rgba_image), "-o", str(out))
    assert r.returncode == 0, r.stderr
    # 4*8 bitplanes + 4 full + 1 inverted + 3 LSB + 3 XOR + 8 alpha-inverted
    assert len(os.listdir(out)) == 51


def test_cli_missing_image_creates_no_directory(tmp_path):
    out = tmp_path / "planes"
    r = run_cli(str(tmp_path / "nope.png"), "-o", str(out))
    assert r.returncode == 1
    assert "cannot open image" in r.stderr
    assert not out.exists()


def test_cli_refuses_existing_directory_without_force(rgba_image, tmp_path):
    out = tmp_path / "planes"
    out.mkdir()
    r = run_cli(str(rgba_image), "-o", str(out))
    assert r.returncode == 1
    assert "already exists" in r.stderr


def test_cli_force_reuses_existing_directory(rgba_image, tmp_path):
    out = tmp_path / "planes"
    out.mkdir()
    r = run_cli(str(rgba_image), "-o", str(out), "-f")
    assert r.returncode == 0, r.stderr
    assert len(os.listdir(out)) == 51


def test_cli_non_image_file_is_reported(tmp_path):
    bad = tmp_path / "not_an_image.png"
    bad.write_text("this is not a png")
    r = run_cli(str(bad), "-o", str(tmp_path / "planes"))
    assert r.returncode == 1
    assert "Traceback" not in r.stderr
