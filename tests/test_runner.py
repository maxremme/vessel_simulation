from sim.runner import run


def test_runner_smoke_produces_finite_summary(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    summary = run(duration=5.0, dt=0.02, seed=1)
    assert summary["samples"] == 250
    assert summary["max_heave_m"] >= 0.0
    assert (tmp_path / "out" / "motion.png").exists()
    assert (tmp_path / "out" / "sea_surface.png").exists()
