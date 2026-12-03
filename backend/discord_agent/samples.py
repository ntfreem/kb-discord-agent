"""Sample BridgeBot payloads for the test bench."""

ADDR_A = "addr1qxrnfjsv0el7amx6hkkyfgvt94gk69q6apsncfqsyrvy9uf50dqrz3fddqzrmvsu8k7p5yt0xcu2tpqwhv370nhxz5mqyp52tn"
ADDR_B = "addr1q8uv0kzvycug23pv60mxmsuuxnu3jx9fezlutueg9sfjkvdmqqkrsk64ftmnxyxtrtq08jvwt002jax6m0fu0er6n0xs7xr9eg"
STAKE_A = "stake1uy68ksp3g5kksppakgwrm0q6z9hnvw99ss8tkgl8emnp2ds9ghpxn"
TX_1 = "709b55bd3da0f5a838125bd0ee20c5bfdd7caba173912d4281cae816b79a201b"
BLOCK_1 = "887152c7800bcbf02a286b8c56ecc19cb5453b163904c85c9ad59a6622ef1ad1"
TX_2 = "27ca64c092a959c7edc525ed45e845b1de6a7590d173fd2fad9133c8a779a1e3"


def _m(id, name, content, t, uid=None, staff=False, bot=False, ref=None, thread=None):
    return {"id": id, "author": {"id": uid or f"u-{name.lower()}", "name": name, "bot": bot, "is_staff": staff},
            "content": content, "created_at": f"2026-12-01T{t}:00Z", "reference_id": ref, "thread_id": thread}


def _p(trigger, messages, channel="support"):
    return {"instance_id": "demo", "guild_id": "g-1", "channel_id": "c-support", "channel_name": channel,
            "trigger_message_id": trigger, "messages": messages}


SAMPLES = [
    {"key": "night-correction", "label": "NIGHT missing + corrected address (interleaved chatter)", "expect": "draft",
     "payload": _p("105", [
         _m("101", "Mira", f"hey, I claimed NIGHT last week but nothing shows in Lace. my address is {ADDR_B[:60]}", "10:00"),
         _m("102", "Theo", "anyone know when the next community call is?", "10:01"),
         _m("103", "Mira", f"sorry wrong one, it's actually {ADDR_A}", "10:02"),
         _m("104", "Jun", "@Theo thursday I think", "10:03", ref="102"),
         _m("105", "Mira", "so where are my tokens? did the claim fail?", "10:04"),
     ])},
    {"key": "staff-answered", "label": "Rewards timing, staff already answered", "expect": "skipped",
     "payload": _p("204", [
         _m("201", "Kofi", "I delegated yesterday, why no rewards yet?", "11:00"),
         _m("202", "Ana (Support)", "Hi Kofi! First rewards take about 15-20 days after delegating, then every epoch.", "11:03", staff=True, ref="201"),
         _m("203", "Kofi", "ahh ok", "11:04", ref="202"),
         _m("204", "Kofi", "thanks!", "11:04"),
     ])},
    {"key": "tx-vs-block", "label": "Pending tx in a thread: tx hash vs block hash", "expect": "draft",
     "payload": _p("303", [
         _m("300", "Lena", "unrelated: gm everyone", "12:00"),
         _m("301", "Sam", f"my transaction {TX_1} is still pending in my wallet after an hour", "12:01", thread="t-9"),
         _m("302", "Sam", f"explorer shows block {BLOCK_1} for something else though, confused", "12:02", thread="t-9"),
         _m("303", "Sam", "is my tx stuck or did it go through?", "12:03", thread="t-9"),
     ])},
    {"key": "no-evidence", "label": "Exchange listing rumour (insufficient evidence)", "expect": "needs_review",
     "payload": _p("402", [
         _m("401", "Rui", "is it true NIGHT gets listed on a big CEX next Friday? what's the listing price going to be?", "13:00"),
         _m("402", "Rui", "need to know before I sell my car lol", "13:01"),
     ])},
    {"key": "stake-rewards-lookup", "label": "Stake address rewards + staff handoff mid-chat", "expect": "draft",
     "payload": _p("504", [
         _m("501", "Ivy", f"how much in rewards can I withdraw? stake address {STAKE_A}", "14:00"),
         _m("502", "BridgeBot", "Rewards accumulate on your stake address and need to be withdrawn.", "14:00", bot=True, ref="501"),
         _m("503", "Ivy", "yes but HOW MUCH is there right now", "14:02", ref="502"),
         _m("504", "Ivy", "and which pool am I delegated to?", "14:02"),
     ])},
    {"key": "truncated-address", "label": "Truncated address (fails checksum)", "expect": "draft or needs_review",
     "payload": _p("601", [
         _m("601", "Oskar", f"can you check my balance? {ADDR_A[:-6]}", "15:00"),
     ])},
]
