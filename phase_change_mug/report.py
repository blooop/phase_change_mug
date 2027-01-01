import bencher as bch

from phase_change_mug.record_material import material_temps
from phase_change_mug.record_mug import mug_temps

bench_run = bch.BenchRunner("Mugs")

bench_run.add(mug_temps)
bench_run.add(material_temps)

bench_run.run(subsampling_divisions=0, grouped=True)

# bench_run.report.save_index()
# bench_run.report.show()
