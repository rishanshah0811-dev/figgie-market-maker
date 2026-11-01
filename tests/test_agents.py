import numpy as np
import pytest

from figgie.agents import CountingAgent, MyAgent, NoiseTrader, RandomAgent, make_agent
from figgie.agents.inference import LAYOUTS, posterior
from figgie.agents.reveal_model import RevealTracker, bucket
from figgie.agents.valuation import expected_bonus_share, suit_values
from figgie.engine import (
    Game,
    GameConfig,
    Layout,
    PostBid,
    PostOffer,
    Sell,
    Suit,
    Trade,
)
from figgie.sim.runner import play_game

CFG = GameConfig()


# ------------------------------------------------------------- valuation


def test_bonus_share_by_hand() -> None:
    # One goal card left, two opponents with one card each: it's in one of them.
    assert expected_bonus_share(1, 1, (1, 1), 100) == pytest.approx(50)  # always a 2-way tie
    assert expected_bonus_share(2, 1, (1, 1), 100) == pytest.approx(100)  # I always win
    assert expected_bonus_share(0, 1, (1, 1), 100) == pytest.approx(0)  # I always lose
    # Nobody has any: four-way tie at zero.
    assert expected_bonus_share(0, 0, (10, 10, 10), 100) == pytest.approx(25)


def test_lesson_05_numbers() -> None:
    # Goal suit has 10 cards, bonus $100, three opponents with 10 cards each.
    assert expected_bonus_share(3, 7, (10, 10, 10), 100) == pytest.approx(24.98, abs=0.01)
    assert expected_bonus_share(4, 6, (10, 10, 10), 100) == pytest.approx(87.27, abs=0.01)


def test_bonus_share_increases_with_cards() -> None:
    shares = [expected_bonus_share(k, 10 - k, (10, 10, 10), 100) for k in range(11)]
    assert all(b >= a for a, b in zip(shares, shares[1:], strict=False))
    assert shares[0] == 0 and shares[10] == 100


def one_hot(layout: Layout) -> np.ndarray:
    p = np.zeros(len(LAYOUTS))
    p[LAYOUTS.index(layout)] = 1.0
    return p


def test_values_with_known_layout() -> None:
    lay = Layout(Suit.SPADES, Suit.DIAMONDS)  # clubs goal, 10 cards
    buy, sell = suit_values(one_hot(lay), (4, 0, 3, 3), (10, 10, 10), CFG)
    # One club can't beat 10 clubs spread over 3 players, so it's worth just $10.
    assert buy[Suit.CLUBS] == pytest.approx(10 + expected_bonus_share(1, 9, (10, 10, 10), 100))
    assert sell[Suit.CLUBS] == 0  # I have none to sell
    assert buy[Suit.SPADES] == buy[Suit.HEARTS] == buy[Suit.DIAMONDS] == 0


def test_majority_makes_buying_worth_more_than_selling_near_the_threshold() -> None:
    lay = Layout(Suit.SPADES, Suit.DIAMONDS)
    buy, sell = suit_values(one_hot(lay), (3, 3, 2, 2), (10, 10, 10), CFG)
    assert buy[Suit.CLUBS] > sell[Suit.CLUBS] > 10


# ---------------------------------------------------------------- agents


@pytest.mark.parametrize("seed", range(5))
def test_smart_agents_never_send_illegal_actions(seed: int) -> None:
    agents = [MyAgent(), CountingAgent(), NoiseTrader(), RandomAgent()]
    rejected = {0: 0, 1: 0}
    game = Game.new(CFG, seed)
    rng = np.random.default_rng(seed)
    for i, a in enumerate(agents):
        a.reset(i, CFG, np.random.default_rng([seed, i]))
    while not game.is_over:
        for p in rng.permutation(4):
            for action in agents[int(p)].act(game.observe(int(p))):
                if not game.apply(int(p), action).ok and int(p) in rejected:
                    rejected[int(p)] += 1
        game.advance_tick()
    assert rejected == {0: 0, 1: 0}


def test_spec_strings() -> None:
    a = make_agent("my:w=0.3;inventory_skew=false;as_ticks=5")
    assert isinstance(a, MyAgent)
    assert (a.w, a.inventory_skew, a.as_ticks) == (0.3, False, 5)
    assert a.name == "my:w=0.3;inventory_skew=false;as_ticks=5"
    assert not make_agent("my_no_public").public_info


def test_my_agent_reads_a_high_bid() -> None:
    lay = Layout(Suit.SPADES, Suit.DIAMONDS)
    hands = [(3, 3, 2, 2), (2, 2, 3, 3), (3, 2, 3, 2), (4, 3, 2, 1)]
    quiet = Game(CFG, lay, hands)
    loud = Game(CFG, lay, hands)
    loud.apply(1, PostBid(Suit.HEARTS, 15))  # player 1 wants hearts badly
    loud.apply(2, PostOffer(Suit.SPADES, 1))  # player 2 dumps spades
    beliefs = []
    for g in (quiet, loud):
        agent = MyAgent(adverse_selection=False)
        agent.reset(0, CFG, np.random.default_rng(0))
        agent.act(g.observe(0))
        beliefs.append(agent.goal_p)
    assert beliefs[1][Suit.HEARTS] > beliefs[0][Suit.HEARTS]
    assert np.allclose(beliefs[0], beliefs[0] / beliefs[0].sum())


def test_my_agent_without_public_info_matches_own_hand_posterior() -> None:
    g = Game.new(CFG, 4)
    g.apply(1, PostBid(Suit.HEARTS, 15))
    agent = MyAgent(public_info=False)
    agent.reset(0, CFG, np.random.default_rng(0))
    agent.act(g.observe(0))
    assert np.allclose(agent.post, posterior(g.observe(0).hand))


def test_adverse_selection_widens_after_being_picked_off() -> None:
    g = Game.new(CFG, 9)
    agent = MyAgent(inventory_skew=False)
    agent.reset(0, CFG, np.random.default_rng(0))
    agent.act(g.observe(0))
    g.apply(0, PostBid(Suit.CLUBS, 3))
    seller = next(p for p in (1, 2, 3) if g.hands[p][Suit.CLUBS] > 0)
    assert g.apply(seller, Sell(Suit.CLUBS)).ok
    agent.act(g.observe(0))
    _, _, half = agent._reference_prices(g.observe(0))
    p = agent.goal_p
    base = agent.base_half_spread + agent.unc_k * 10 * np.sqrt(p * (1 - p))
    assert half[Suit.CLUBS] == pytest.approx(base[Suit.CLUBS] + agent.as_widen)
    assert half[Suit.HEARTS] == pytest.approx(base[Suit.HEARTS])  # other suits untouched
    assert agent.informed_logit[seller] == pytest.approx(agent.as_boost)


def test_history_records_beliefs() -> None:
    agent = MyAgent()
    play_game(GameConfig(ticks=40), [agent, NoiseTrader(), CountingAgent(), RandomAgent()], 3)
    assert agent.history and all(abs(sum(p) - 1) < 1e-9 for _, p in agent.history)


# ----------------------------------------------------------- reveal model


def test_tracker_records_best_prices_and_trades() -> None:
    tr = RevealTracker(4)
    tr.see_trade(Trade(tick=0, suit=Suit.CLUBS, price=7, buyer=1, seller=2, aggressor=2))
    tr.see_trade(Trade(tick=1, suit=Suit.CLUBS, price=5, buyer=1, seller=2, aggressor=1))
    assert tr.max_bid[1, Suit.CLUBS] == 7
    assert tr.min_offer[2, Suit.CLUBS] == 5


def test_buckets() -> None:
    assert [bucket(x) for x in (0, 1, 2, 3, 6, 10, 11, 13, 14, 40)] == [
        0,
        1,
        1,
        2,
        3,
        5,
        6,
        6,
        7,
        7,
    ]
