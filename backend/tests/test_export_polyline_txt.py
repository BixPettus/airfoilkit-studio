from airfoilkit.io import export_polyline_txt


def test_export_polyline_txt_closes_loop():
    points = [(0.0, 0.0), (1.0, 0.0), (0.5, 0.1)]
    text = export_polyline_txt(points, close_loop=True)
    lines = text.strip().splitlines()

    assert lines[0] == "polyline=true"

    parsed = []
    for line in lines[1:]:
        parts = line.split()
        assert len(parts) == 3
        assert float(parts[0]) == 1.0
        parsed.append((float(parts[1]), float(parts[2])))

    assert parsed[0] == (0.0, 0.0)
    assert parsed[-1] == (0.0, 0.0)
    assert len(parsed) == len(points) + 1
