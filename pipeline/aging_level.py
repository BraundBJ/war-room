"""Match the scoring input to the eight-game seasons used to fit age curves."""
import numpy as np

MIN_GAMES = 8


def season_level(players):
    """Use season-to-date PPG, filling only the missing part of a short sample.

    Use last season for up to the number of games actually played then.
    If both samples together are short, the remaining weight goes to the
    unadjusted annual model. Never use the remaining schedule's forecast.
    """
    current = players.e_ppg
    prior = players.p1_ppg
    annual = players.ppg1_model
    g = players.e_games.fillna(0).clip(0, MIN_GAMES).where(np.isfinite(current), 0)
    prev = players.p1_games.fillna(0).clip(0, MIN_GAMES - g).where(np.isfinite(prior), 0)
    missing = MIN_GAMES - g - prev
    points = (current.where(g > 0, 0) * g + prior.where(prev > 0, 0) * prev
              + annual.where(missing > 0, 0) * missing)
    if not np.isfinite(points).all():
        raise ValueError("Missing annual scoring estimate for a short player history")
    return (points / MIN_GAMES).clip(lower=0)
