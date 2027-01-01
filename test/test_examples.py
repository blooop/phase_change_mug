"""Run the examples with a fake sensor, so that an API change in a dependency fails the tests."""

import importlib
import json
import shutil
from pathlib import Path
from types import SimpleNamespace

import bencher as bch
import holoviews as hv
import pytest
from paho.mqtt import client as mqtt_client
from paho.mqtt.packettypes import PacketTypes
from paho.mqtt.reasoncodes import ReasonCode

from phase_change_mug import mqtt_client as sensor_module
from phase_change_mug import temperature_recorder

REPO = Path(__file__).parent.parent
PREFERRED_TEMP = 62


class FakeSensor:
    """Returns 100, 99, 98... degrees, one value for each sample."""

    def __init__(self):
        self.temperature = 101.0

    def get_data(self):
        self.temperature -= 1.0


@pytest.fixture(autouse=True)
def fake_hardware(monkeypatch, tmp_path):
    monkeypatch.setattr(temperature_recorder, "TemperatureSensor", FakeSensor)
    # The clock jumps a day at each call, so the recorder never waits for the next sample
    clock = iter(range(0, 10**12, 86400))
    fake_time = SimpleNamespace(time=lambda: next(clock), sleep=lambda _: None)
    monkeypatch.setattr(temperature_recorder, "time", fake_time)
    # The sample cache and the recorded data are relative to the working directory
    shutil.copy(REPO / "cocuno.csv", tmp_path)
    monkeypatch.chdir(tmp_path)


def run_example(module, function, out_dir):
    example = getattr(importlib.import_module(f"phase_change_mug.{module}"), function)
    report = bch.BenchReport(module)
    bench = example(run_cfg=bch.BenchRunCfg(), report=report)
    html = Path(report.save(out_dir)).read_text(encoding="utf-8")
    # A bokeh DataTable next to the collapsed sweep summary leaves the whole page blank
    assert '"name":"DataTable"' not in html
    return bench, report


@pytest.mark.parametrize("module", ["record_material", "record_material_old"])
def test_material_report_renders(module, tmp_path):
    bench, _ = run_example(module, "material_temps", tmp_path)
    assert bench.results[0].ds["temperature"].shape == (181, 3, 1)


def test_mug_report_renders(tmp_path):
    bench, report = run_example("record_mug", "mug_temps", tmp_path)
    raw = bench.results[0].ds["temperature"]
    assert raw.shape == (31, 6, 1)

    plots = [pane.object for pane in report.pane[-1] if hasattr(pane, "object")]
    expected = abs(raw - PREFERRED_TEMP)

    # These plots must show the distance from the preferred temperature, not the raw temperature
    curves = next(p for p in plots if isinstance(p, hv.NdOverlay) and p.type is hv.Curve)
    assert curves.opts.get().kwargs["title"] == "abs(temperature-desired_temperature)"
    areas = next(p for p in plots if isinstance(p, hv.NdLayout))
    bars = next(p for p in plots if isinstance(p, hv.Bars))
    totals = dict(zip(bars.dimension_values("mug"), bars.dimension_values("temperature")))
    for mug in raw["mug"].values:
        want = expected.sel(mug=mug).values.squeeze().tolist()
        assert curves[mug].dimension_values("temperature").tolist() == want
        assert areas[mug].dimension_values("temperature").tolist() == want
        assert totals[mug] == sum(want)


def test_report_module_runs():
    importlib.import_module("phase_change_mug.report")


def test_sensor_reads_message(monkeypatch, capsys):
    """Uses the real paho client without a network connection."""
    monkeypatch.setattr(mqtt_client.Client, "connect", lambda *_: None)
    monkeypatch.setattr(mqtt_client.Client, "loop_start", lambda _: None)
    monkeypatch.setattr(mqtt_client.Client, "subscribe", lambda *_: None)
    sensor = sensor_module.TemperatureSensor()

    for name, message in [("Success", "Connected"), ("Not authorized", "Failed to connect")]:
        code = ReasonCode(PacketTypes.CONNACK, name)
        sensor.client.on_connect(sensor.client, None, None, code, None)
        assert message in capsys.readouterr().out

    payload = json.dumps({"Time": "2023-09-11T10:00:00", "DS18B20": {"Temperature": 61.5}})
    message = SimpleNamespace(payload=payload.encode(), topic=sensor.topic)
    sensor.client.on_message(sensor.client, None, message)
    assert sensor.get_data()["temperature"] == 61.5
