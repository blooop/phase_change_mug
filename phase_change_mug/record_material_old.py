from enum import auto

import bencher as bch
import holoviews as hv
import panel as pn
from strenum import StrEnum

from phase_change_mug.temperature_recorder import TemperatureRecorderBase

time_res = 1.0
duration = 180.0


class Substance(StrEnum):
    bees_wax = auto()
    soy_wax = auto()
    cocunut_wax = auto()


class TemperatureRecorderSubstance(TemperatureRecorderBase):
    time = bch.FloatSweep(
        default=0, bounds=[0, duration], samples=int(duration) + 1, units="minutes"
    )

    substance = bch.EnumSweep(Substance, units="")


def material_temps(
    run_cfg: bch.BenchRunCfg = bch.BenchRunCfg(),  # noqa: B008
    report: bch.BenchReport = bch.BenchReport(),  # noqa: B008
):
    run_cfg.use_sample_cache = True
    run_cfg.only_hash_tag = True
    run_cfg.auto_plot = False
    run_cfg.run_tag = "11-9-23-v1"
    bench = bch.Bench(
        "substance_cooling_curve", TemperatureRecorderSubstance(), run_cfg=run_cfg, report=report
    )

    res = bench.plot_sweep(
        "Material Temperature vs Time",
        input_vars=[
            TemperatureRecorderSubstance.param.time,
            TemperatureRecorderSubstance.param.substance,
        ],
        result_vars=[TemperatureRecorderSubstance.param.temperature],
        const_vars=TemperatureRecorderSubstance.get_input_defaults(),
    )

    bench.report.append_tab(res.to_sweep_summary())
    bench.report.append(res.to_hv_type(hv.Curve).overlay().opts(width=500, height=500))
    # A holoviews Table next to the collapsed summary leaves the whole page blank, so use a pane
    table = pn.pane.DataFrame(
        res.to_dataset().to_dataframe().reset_index(),
        width=500,
        height=500,
        styles={"overflow": "auto"},
    )
    bench.report.append(table, "Temperature vs Time per mug")
    return bench


if __name__ == "__main__":
    material_temps().report.show()
