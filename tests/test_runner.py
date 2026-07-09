from sim.runner import run


def test_runner_smoke_produces_finite_summary(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    summary = run(duration=5.0, dt=0.02, seed=1)
    assert summary["samples"] == 250
    assert summary["max_heave_m"] >= 0.0
    assert (tmp_path / "out" / "motion.png").exists()
    assert (tmp_path / "out" / "sea_surface.png").exists()


def test_runner_defaults_to_constant_source(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    summary = run(duration=2.0, dt=0.02, seed=1)  # source defaults to "constant"
    assert summary["samples"] == 100
    assert summary["max_heave_m"] >= 0.0
