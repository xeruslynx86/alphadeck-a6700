"""Tests for the self-contained RAM mod engine using a fake in-memory Jiritsu channel."""
from __future__ import annotations

from pathlib import Path

import pytest

from a6700fw.ram_engine import (
    clean_channel,
    dry_run_verify,
    parse_recovery_hints,
    run_combo_preset,
    run_single_mod,
)
from a6700fw.ram_state import load_ram_state, mark_power_cycled
from a6700fw.transport import RESULT_NAME, STAGE_NAME, TRIGGER_NAME


class FakeJiritsuChannel:
    def __init__(self, *, initial_files: dict[str, bytes] | None = None, responses: list[bytes] | None = None, fail_on_run: bool = False) -> None:
        self.files: dict[str, bytes] = dict(initial_files or {})
        self.responses = list(responses or [b"RESULT=OK\nap_profile=A6700_2.00_STOCK\n"])
        self.fail_on_run = fail_on_run
        self.ran_blobs: list[int] = []
        self.removed: list[str] = []

    def __enter__(self) -> FakeJiritsuChannel:
        return self

    def __exit__(self, exc_type, exc, tb) -> bool:
        return False

    def read(self, name: str, *, missing: bool = False) -> bytes | None:
        if name in self.files:
            return self.files[name]
        if missing:
            return None
        raise FileNotFoundError(name)

    def remove(self, name: str) -> None:
        self.removed.append(name)
        self.files.pop(name, None)

    def run_module(self, *, blob: bytes, stage_name: str, out_name: str, trigger_name: str, force: bool = False):
        self.files[stage_name] = blob
        self.files[trigger_name] = blob
        self.ran_blobs.append(len(blob))
        if self.fail_on_run:
            raise RuntimeError("simulated USB disconnect")
        resp = self.responses.pop(0) if self.responses else b"RESULT=OK\n"
        self.files[out_name] = resp
        return resp, None


def test_dry_run_verify_passes_offline(tmp_path: Path) -> None:
    state_file = tmp_path / "ram_session.json"
    logs: list[str] = []
    res = dry_run_verify(logs.append, state_path=state_file)
    assert res["ok"] is True
    assert res["transport"]["msc_pid"] == "0x0E76"
    assert res["payloads"]["verified"] == 20
    st = load_ram_state(state_path=state_file)
    assert st["last_dry_run"]["ok"] is True


def test_run_single_mod_stages_saves_report_and_cleans_up(tmp_path: Path) -> None:
    ch = FakeJiritsuChannel(responses=[b"RESULT=APPLY_OK\nopen_gate=4k_3_2\n"])
    state_file = tmp_path / "ram_session.json"
    runs_dir = tmp_path / "ram_runs"
    res = run_single_mod(
        "open_gate_4k",
        channel_factory=lambda: ch,
        runs_dir=runs_dir,
        state_path=state_file,
    )
    assert res["ok"] is True
    assert len(ch.ran_blobs) == 1
    assert ch.files == {}  # guaranteed cleanup of stage.so, libJit.so, rampatch.result
    assert Path(res["report_path"]).is_file()
    st = load_ram_state(state_path=state_file)
    assert "open_gate_4k" in st["active_mods"]

    # Power cycle clears volatile active mods
    cleared = mark_power_cycled(state_path=state_file)
    assert cleared["active_mods"] == []


def test_run_single_mod_refuses_dirty_channel(tmp_path: Path) -> None:
    ch = FakeJiritsuChannel(initial_files={STAGE_NAME: b"leftover"})
    with pytest.raises(RuntimeError, match="Leftover files found"):
        run_single_mod("probe_ro", channel_factory=lambda: ch, runs_dir=tmp_path, state_path=tmp_path / "st.json")
    assert ch.ran_blobs == []


def test_run_single_mod_cleans_up_in_finally_on_error(tmp_path: Path) -> None:
    ch = FakeJiritsuChannel(fail_on_run=True)
    with pytest.raises(RuntimeError, match="simulated USB disconnect"):
        run_single_mod("cine_ei", channel_factory=lambda: ch, runs_dir=tmp_path, state_path=tmp_path / "st.json")
    assert ch.files == {}
    assert TRIGGER_NAME in ch.removed and STAGE_NAME in ch.removed


def test_run_combo_preset_runs_all_3_modules_in_one_session(tmp_path: Path) -> None:
    ch = FakeJiritsuChannel(
        responses=[
            b"RESULT=APPLY_OK\nog=ok\n",
            b"RESULT=APPLY_OK\ncine_ei=ok\n",
            b"RESULT=APPLY_OK\nfl23=ok\n",
        ]
    )
    state_file = tmp_path / "ram_session.json"
    res = run_combo_preset(
        "combo_cinema_fl23",
        channel_factory=lambda: ch,
        runs_dir=tmp_path / "runs",
        state_path=state_file,
    )
    assert res["ok"] is True
    assert len(res["steps"]) == 3
    assert ch.files == {}
    st = load_ram_state(state_path=state_file)
    assert set(st["active_mods"]) == {"open_gate_4k", "cine_ei", "fl23_looks"}


def test_run_combo_wildcard_runs_looks_pack_then_wildcard_menus(tmp_path: Path) -> None:
    ch = FakeJiritsuChannel(
        responses=[
            b"RESULT=APPLY_OK\nlooks_pack=ok\n",
            b"RESULT=APPLY_OK\nwildcard_menus=ok\n",
        ]
    )
    state_file = tmp_path / "ram_session.json"
    res = run_combo_preset(
        "combo_wildcard",
        channel_factory=lambda: ch,
        runs_dir=tmp_path / "runs",
        state_path=state_file,
    )
    assert res["ok"] is True
    assert len(res["steps"]) == 2
    assert ch.files == {}
    st = load_ram_state(state_path=state_file)
    assert set(st["active_mods"]) == {"looks_pack", "wildcard_menus"}


def test_sd_bypass_on_and_off_updates_ram_state(tmp_path: Path) -> None:
    state_file = tmp_path / "ram_session.json"
    ch_on = FakeJiritsuChannel(responses=[b"RESULT=APPLY_OK\nsd_bypass=on\n"])
    run_single_mod("sd_bypass", channel_factory=lambda: ch_on, runs_dir=tmp_path / "r1", state_path=state_file)
    assert "sd_bypass" in load_ram_state(state_path=state_file)["active_mods"]

    ch_off = FakeJiritsuChannel(responses=[b"RESULT=APPLY_OK\nsd_bypass=off\n"])
    run_single_mod("sd_bypass_off", channel_factory=lambda: ch_off, runs_dir=tmp_path / "r2", state_path=state_file)
    assert "sd_bypass" not in load_ram_state(state_path=state_file)["active_mods"]


def test_desqueeze_13x_on_and_off_updates_ram_state(tmp_path: Path) -> None:
    state_file = tmp_path / "ram_session.json"
    ch_on = FakeJiritsuChannel(responses=[b"RESULT=APPLY_OK feature=desq_optA_m1 mode=1\n"])
    res_on = run_single_mod("desqueeze_13x", channel_factory=lambda: ch_on, runs_dir=tmp_path / "r1", state_path=state_file)
    assert res_on["ok"] is True
    assert "desqueeze_13x" in load_ram_state(state_path=state_file)["active_mods"]

    ch_off = FakeJiritsuChannel(responses=[b"RESULT=DESQ_OFF_OK mode=0 og_active=0\n"])
    res_off = run_single_mod("desqueeze_13x_off", channel_factory=lambda: ch_off, runs_dir=tmp_path / "r2", state_path=state_file)
    assert res_off["ok"] is True
    assert "desqueeze_13x" not in load_ram_state(state_path=state_file)["active_mods"]


def test_clean_channel_removes_leftovers() -> None:
    ch = FakeJiritsuChannel(initial_files={STAGE_NAME: b"a", RESULT_NAME: b"b"})
    res = clean_channel(channel_factory=lambda: ch)
    assert res["ok"] is True
    assert set(res["removed"]) == {STAGE_NAME, RESULT_NAME}
    assert ch.files == {}


def test_parse_recovery_hints() -> None:
    hints = parse_recovery_hints("ABORT dmm_57f_already_divided")
    assert any("Photo/Stills" in h for h in hints)
    hints_stock = parse_recovery_hints("RESULT=RESTORE_STOCK_OK")
    assert any("factory stock" in h for h in hints_stock)
