# Glossary

One line per term, in the order you meet them.

- **Figgie**: Jane Street's card-trading game. 40 cards, 4 suits, find the secret goal suit.
- **Suit**: one of spades ♠, clubs ♣, hearts ♥, diamonds ♦.
- **Layout**: which suit has 12 cards, which has 8 (the other two have 10). There are 12 possible layouts.
- **Goal suit**: same colour as the 12-card suit. Each card pays $10 at the end.
- **Ante**: the money each player pays in at the start ($50 with 4 players).
- **Pot**: the total of all antes. Always $200.
- **Bonus / majority bonus**: what's left of the pot after paying $10 per goal card ($100 or $120). Goes to whoever holds the most goal cards.
- **Bid**: a price you're willing to *buy* at.
- **Offer (or ask)**: a price you're willing to *sell* at.
- **Quote**: a bid or an offer that's sitting on the table.
- **Spread**: offer minus bid. A wide spread means "I'm not sure what it's worth".
- **Hit the bid**: sell to someone at their bid price.
- **Lift the offer**: buy from someone at their offer price.
- **Zero-sum**: total profit across all players is exactly $0.
- **Shorting**: selling something you don't own. Not allowed in our Figgie.
- **Seed**: a number that fixes the "random" choices so a run can be repeated exactly.
- **Unit test**: a tiny program that checks one piece of code does what it should.
- **Order book**: the list of current bids and offers for something.
- **Top of book**: the best bid (highest) and best offer (lowest).
- **Matching**: deciding when a buyer and seller agree, and executing the trade.
- **Settlement**: paying everyone out at the end.
- **Invariant**: something that must always be true, e.g. "total money never changes".
- **Property test**: a test that throws many random inputs at code and checks an invariant every time.
- **Tick**: one small step of simulated time. 240 ticks stands in for 4 minutes.
