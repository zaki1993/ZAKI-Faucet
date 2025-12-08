import pytest

from config import Config


@pytest.mark.parametrize("level", range(1, 101))
def test_level_bonuses_defined(level):
    bonuses = Config.get_level_bonuses_for_level(level)
    # Ensure required keys present
    assert set(bonuses.keys()) == {
        'cooldown_reduction',
        'token_multiplier',
        'instant_pay_bonus',
        'withdrawal_reduction'
    }
    # Sanity checks for value types
    assert isinstance(bonuses['cooldown_reduction'], (int, float))
    assert isinstance(bonuses['token_multiplier'], (int, float))
    assert isinstance(bonuses['instant_pay_bonus'], (int, float))
    assert isinstance(bonuses['withdrawal_reduction'], (int, float))

