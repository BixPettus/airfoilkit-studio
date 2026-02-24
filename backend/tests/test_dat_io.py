from airfoilkit.io import export_dat


def test_export_dat_format():
    points = [(1.0, 0.0), (0.0, 0.0)]
    text = export_dat("TestFoil", points)
    lines = text.strip().splitlines()

    assert lines[0] == "TestFoil"
    assert len(lines) == len(points) + 1

    for line in lines[1:]:
        parts = line.split()
        assert len(parts) == 2
        float(parts[0])
        float(parts[1])
