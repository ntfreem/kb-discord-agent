"""MOCK knowledge base entries, standing in for BridgeBot's ParadeDB knowledge_sources_index."""

MOCK_KB = [
    {"id": "kb-night-claim", "title": "Claiming NIGHT tokens: why a claim may not show in your wallet", "type": "faq", "priority": 2,
     "url": "https://docs.example.org/night/claim-not-showing",
     "content": "After a successful NIGHT claim the tokens are delivered to the payment address used for the claim. "
                "If the tokens do not appear: 1) confirm the wallet is synced and showing the same payment address you claimed with; "
                "2) multi-address wallets (Lace, Eternl) may hold the tokens on a different derived address of the same account; "
                "3) redemption is released in thaw stages, so only the unlocked portion is visible. Check the address on an explorer before opening a ticket."},
    {"id": "kb-thaw", "title": "NIGHT thaw schedule and redemption windows", "type": "tech_note", "priority": 1,
     "url": "https://docs.example.org/night/thaw",
     "content": "Claimed NIGHT unlocks in four thaw installments roughly 90 days apart. Each installment must be redeemed from the redemption portal; "
                "unredeemed installments stay claimable until the end of the redemption window. A wallet will only show NIGHT that has been redeemed."},
    {"id": "kb-stake-vs-payment", "title": "Payment address vs stake address", "type": "faq", "priority": 1,
     "url": "https://docs.example.org/cardano/addresses",
     "content": "A Cardano payment address starts with addr1 and receives funds. A stake (reward) address starts with stake1 and tracks delegation and rewards; "
                "funds cannot be sent to a stake address directly. One stake address can be shared by many payment addresses of the same wallet account."},
    {"id": "kb-rewards-timing", "title": "When do staking rewards arrive?", "type": "faq", "priority": 1,
     "url": "https://docs.example.org/cardano/rewards-timing",
     "content": "After delegating, the first rewards arrive at the start of the 4th epoch boundary (about 15-20 days). After that rewards are paid every epoch (5 days). "
                "Rewards accumulate on the stake address and must be withdrawn to be spendable."},
    {"id": "kb-tx-pending", "title": "Transaction pending or not confirmed", "type": "tech_note", "priority": 2,
     "url": "https://docs.example.org/cardano/tx-pending",
     "content": "Cardano transactions usually appear in a block within 20-60 seconds. If a wallet shows a transaction as pending for longer, look the transaction hash up on an explorer. "
                "If the explorer cannot find it, the transaction was never submitted or expired (TTL passed) and the funds never left the wallet; resync the wallet. "
                "A transaction hash identifies a transaction; a block hash identifies the block that contains it. They are different values."},
    {"id": "kb-explorer", "title": "Using a block explorer", "type": "faq", "priority": 0,
     "url": "https://docs.example.org/cardano/explorer",
     "content": "Explorers like Cardanoscan show addresses at /address/<addr>, transactions at /transaction/<tx hash> and blocks at /block/<block hash>. "
                "Paste the full value: truncated addresses or hashes will not match."},
    {"id": "kb-delegation-change", "title": "Changing your stake pool delegation", "type": "faq", "priority": 0,
     "url": "https://docs.example.org/cardano/redelegate",
     "content": "Redelegating takes effect two epoch boundaries later. You keep earning rewards from the previous pool until then; no rewards are lost by switching."},
    {"id": "kb-min-ada", "title": "Minimum ADA with tokens (min-UTxO)", "type": "tech_note", "priority": 0,
     "url": "https://docs.example.org/cardano/min-utxo",
     "content": "Every output that carries native tokens such as NIGHT must also hold a minimum amount of ADA (about 1-1.5 ADA). Wallets add it automatically; it is not a fee and stays with the tokens."},
    {"id": "kb-wrong-network", "title": "Testnet vs mainnet addresses", "type": "faq", "priority": 0,
     "url": "https://docs.example.org/cardano/networks",
     "content": "Mainnet addresses start with addr1 / stake1; testnet addresses start with addr_test1 / stake_test1. Funds sent on one network never appear on the other."},
    {"id": "kb-scams", "title": "Staff will never DM you first", "type": "faq", "priority": 2,
     "url": "https://docs.example.org/community/safety",
     "content": "Support staff never DM first and never ask for your seed phrase or recovery phrase. Report any such DM to moderators."},
    {"id": "past-ticket-1042", "title": "Past ticket #1042: NIGHT on a different derived address", "type": "ticket_solution", "priority": 0,
     "url": "",
     "content": "Customer could not see claimed NIGHT in Eternl. Solution: tokens were on the second derived payment address of the same account; enabling multi-address mode in Eternl showed them."},
]
