from figgie.engine import (
    Buy,
    Cancel,
    CancelAll,
    Game,
    PostBid,
    PostOffer,
    Sell,
    Side,
    Suit,
)

S, C, H, D = Suit


def test_ante_goes_into_pot(game: Game) -> None:
    assert game.pot == 200
    assert game.cash == [300, 300, 300, 300]


def test_hit_the_bid(game: Game) -> None:
    assert game.apply(0, PostBid(C, 7)).ok
    r = game.apply(1, Sell(C))
    assert r.ok and r.trade is not None
    assert (r.trade.buyer, r.trade.seller, r.trade.price, r.trade.aggressor) == (0, 1, 7, 1)
    assert game.cash[:2] == [293, 307]
    assert game.hands[0][C] == 5 and game.hands[1][C] == 2


def test_lift_the_offer(game: Game) -> None:
    assert game.apply(2, PostOffer(H, 9)).ok
    r = game.apply(3, Buy(H))
    assert r.ok and r.trade is not None
    assert (r.trade.buyer, r.trade.seller, r.trade.price) == (3, 2, 9)


def test_one_card_per_trade(game: Game) -> None:
    game.apply(0, PostBid(S, 5))
    game.apply(1, Sell(S))
    assert sum(game.hands[0]) == 11 and sum(game.hands[1]) == 9


def test_trade_clears_all_quotes_in_all_suits(game: Game) -> None:
    game.apply(0, PostBid(S, 3))
    game.apply(1, PostOffer(C, 12))
    game.apply(2, PostBid(H, 4))
    game.apply(3, PostOffer(D, 9))
    game.apply(0, PostBid(D, 2))
    assert game.apply(3, Sell(S)).ok
    assert game.bids == [None] * 4
    assert game.offers == [None] * 4


def test_no_shorting(game: Game) -> None:
    game.hands[2][D] = 0
    game.hands[3][D] += 2  # keep totals valid for this check
    assert not game.apply(2, PostOffer(D, 5)).ok
    game.apply(0, PostBid(D, 5))
    assert not game.apply(2, Sell(D)).ok
    assert game.hands[2][D] == 0


def test_cannot_bid_more_than_cash(game: Game) -> None:
    assert not game.apply(0, PostBid(C, 301)).ok
    assert game.apply(0, PostBid(C, 300)).ok


def test_cannot_buy_without_cash(game: Game) -> None:
    game.cash[0] = 4
    game.apply(1, PostOffer(C, 5))
    assert not game.apply(0, Buy(C)).ok
    assert game.cash[0] == 4


def test_cash_never_negative_even_if_resting_bidder_spent(game: Game) -> None:
    game.apply(0, PostBid(C, 50))
    game.cash[0] = 10  # simulate cash having dropped
    assert not game.apply(1, Sell(C)).ok
    assert game.cash[0] == 10


def test_bid_must_improve(game: Game) -> None:
    assert game.apply(0, PostBid(S, 5)).ok
    assert not game.apply(1, PostBid(S, 5)).ok
    assert not game.apply(1, PostBid(S, 4)).ok
    assert game.apply(1, PostBid(S, 6)).ok
    assert game.bids[S] is not None and game.bids[S].player == 1


def test_offer_must_improve(game: Game) -> None:
    assert game.apply(0, PostOffer(S, 9)).ok
    assert not game.apply(1, PostOffer(S, 9)).ok
    assert game.apply(1, PostOffer(S, 8)).ok


def test_owner_can_replace_own_quote(game: Game) -> None:
    game.apply(0, PostBid(S, 5))
    assert game.apply(0, PostBid(S, 3)).ok
    assert game.bids[S] is not None and game.bids[S].price == 3


def test_crossing_bid_trades_at_resting_offer_price(game: Game) -> None:
    game.apply(1, PostOffer(C, 6))
    r = game.apply(0, PostBid(C, 10))
    assert r.trade is not None and r.trade.price == 6 and r.trade.buyer == 0


def test_crossing_offer_trades_at_resting_bid_price(game: Game) -> None:
    game.apply(0, PostBid(C, 8))
    r = game.apply(1, PostOffer(C, 2))
    assert r.trade is not None and r.trade.price == 8 and r.trade.seller == 1


def test_no_self_trade(game: Game) -> None:
    game.apply(0, PostOffer(C, 6))
    assert not game.apply(0, Buy(C)).ok
    assert not game.apply(0, PostBid(C, 7)).ok


def test_empty_book_actions_rejected(game: Game) -> None:
    assert not game.apply(0, Buy(C)).ok
    assert not game.apply(0, Sell(C)).ok


def test_price_must_be_positive(game: Game) -> None:
    assert not game.apply(0, PostBid(C, 0)).ok
    assert not game.apply(0, PostOffer(C, 0)).ok


def test_cancel(game: Game) -> None:
    game.apply(0, PostBid(C, 5))
    assert not game.apply(1, Cancel(C, Side.BID)).ok
    assert game.apply(0, Cancel(C, Side.BID)).ok
    assert game.bids[C] is None


def test_cancel_all_only_touches_own_quotes(game: Game) -> None:
    game.apply(0, PostBid(S, 3))
    game.apply(0, PostOffer(C, 9))
    game.apply(1, PostBid(H, 4))
    game.apply(0, CancelAll())
    assert game.bids[S] is None and game.offers[C] is None
    assert game.bids[H] is not None


def test_no_actions_after_time(game: Game) -> None:
    for _ in range(game.config.ticks):
        game.advance_tick()
    assert game.is_over
    assert not game.apply(0, PostBid(C, 5)).ok


def test_rejections_counted(game: Game) -> None:
    game.apply(0, Buy(C))
    game.apply(0, Sell(C))
    assert game.rejections == 2
