from nexus.compute.diagnostics import collect_environment_report


def test_environment_report():
    report = collect_environment_report()

    assert "python" in report
    assert "cuda_available" in report
    assert isinstance(report["cuda_available"], bool)
