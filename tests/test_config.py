from vaxdist import config as C


def test_seven_real_manufacturers():
    assert len(C.MANUFACTURERS) == 7
    names = {m.name for m in C.MANUFACTURERS}
    assert "Serum Institute of India" in names
    # all within India's bounding box
    for m in C.MANUFACTURERS:
        assert 6 < m.latitude < 37 and 68 < m.longitude < 98
        assert m.capacity_share > 0


def test_default_run_config():
    rc = C.RunConfig()
    assert rc.num_dvs == 12
    assert rc.doses_per_child_per_year > 0
    assert len(rc.manufacturers) == 7
