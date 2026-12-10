from onewayout.cli import main


def test_demo_tour_runs_and_rolls_back(capsys):
    main(["demo"])
    out = capsys.readouterr().out
    assert "closing it cuts off 218 homes" in out
    assert "Cut off from the evacuation network: 23 junctions, 218 homes" in out
    assert "Rolled back: the store is unchanged." in out
    assert "Fire 800 m across" in out
    assert "Watkins Street" in out
