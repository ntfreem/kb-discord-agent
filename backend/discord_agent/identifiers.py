"""Code checks for identifiers in Discord messages: Cardano addresses and 64-hex hashes."""
import re

_BECH32 = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"
_HRP_NET = {"addr": 1, "addr_test": 0, "stake": 1, "stake_test": 0}
_CARDANO_RE = re.compile(r"(?<![A-Za-z0-9_])(addr_test|addr|stake_test|stake)1([A-Za-z0-9]{20,})")
_KINDS = {**{t: ("base", 57) for t in range(4)}, 4: ("pointer", None), 5: ("pointer", None),
          6: ("enterprise", 29), 7: ("enterprise", 29), 14: ("stake", 29), 15: ("stake", 29)}
_HEX64_RE = re.compile(r"(?<![0-9A-Za-z])([0-9a-fA-F]{64})(?![0-9A-Za-z])")
_TX_WORDS = re.compile(r"\b(?:tx|txs|txid|tx[ _-]?hash|txhash|transactions?|transfers?|payments?|sent|send|utxos?|withdrawal)\b", re.I)
_BLOCK_WORDS = re.compile(r"\b(?:blocks?|block[ _-]?hash|blockhash|block[ _-]?id)\b", re.I)
_URL_TX = re.compile(r"/(?:transaction|tx)/$", re.I)
_URL_BLOCK = re.compile(r"/block/$", re.I)


def _polymod(values) -> int:
    gen = (0x3B6A57B2, 0x26508E6D, 0x1EA119FA, 0x3D4233DD, 0x2A1462B3)
    chk = 1
    for v in values:
        top = chk >> 25
        chk = (chk & 0x1FFFFFF) << 5 ^ v
        for i in range(5):
            chk ^= gen[i] if (top >> i) & 1 else 0
    return chk


def _to_bytes(data):
    acc = bits = 0
    out = bytearray()
    for v in data:
        acc = (acc << 5) | v
        bits += 5
        while bits >= 8:
            bits -= 8
            out.append((acc >> bits) & 0xFF)
    return bytes(out) if bits < 5 and not (acc & ((1 << bits) - 1)) else None


def check_cardano(address: str) -> dict:
    """bech32 checksum, CIP-19 header type, network and length."""
    hrp, _, data = address.rpartition("1")
    kind = "stake_address" if hrp.startswith("stake") else "payment_address"
    res = {"type": kind, "value": address, "valid": False}
    if address != address.lower():
        return {**res, "detail": "has capital letters, which a Cardano address never has"}
    bad = sorted({c for c in data if c not in _BECH32})
    if bad:
        return {**res, "detail": f"contains {', '.join(repr(b) for b in bad)}, not valid in bech32"}
    values = [_BECH32.index(c) for c in data]
    if len(values) < 7 or _polymod([ord(x) >> 5 for x in hrp] + [0] + [ord(x) & 31 for x in hrp] + values) != 1:
        return {**res, "detail": "checksum fails: truncated, extra characters or mistyped"}
    payload = _to_bytes(values[:-6])
    if not payload:
        return {**res, "detail": "checksum passes but content is malformed"}
    shape, size = _KINDS.get(payload[0] >> 4, ("unknown", None))
    network = payload[0] & 0x0F
    net = "mainnet" if network == 1 else "testnet"
    if shape == "unknown":
        return {**res, "detail": "unknown address type"}
    if network != _HRP_NET[hrp]:
        return {**res, "detail": f"'{hrp}' prefix doesn't match its {net} content"}
    if (shape == "stake") != hrp.startswith("stake"):
        return {**res, "detail": f"a {shape} address can't start with '{hrp}'"}
    if (size and len(payload) != size) or (shape == "pointer" and len(payload) < 32):
        return {**res, "detail": f"{shape} address has the wrong length"}
    label = "stake (reward) address" if shape == "stake" else f"{shape} payment address"
    return {**res, "valid": True, "network": net, "detail": f"valid {net} {label}, checksum OK"}


def _nearest(pattern, text: str, pos: int, end: int):
    """Distance from the hash to the closest keyword match, or None."""
    best = None
    for m in pattern.finditer(text):
        d = pos - m.end() if m.end() <= pos else (2 * (m.start() - end) + 1 if m.start() >= end else 0)
        if d <= 120 and (best is None or d < best[0]):
            best = (d, m.group(0))
    return best


def classify_hash(text: str, start: int, end: int) -> tuple[str, str]:
    """tx_hash / block_hash from the wording around a 64-hex value; ambiguous_hash otherwise."""
    before = text[max(0, start - 40):start]
    if _URL_TX.search(before):
        return "tx_hash", "explorer URL path /transaction/"
    if _URL_BLOCK.search(before):
        return "block_hash", "explorer URL path /block/"
    tx = _nearest(_TX_WORDS, text, start, end)
    blk = _nearest(_BLOCK_WORDS, text, start, end)
    if tx and (not blk or tx[0] < blk[0]):
        return "tx_hash", f"nearest wording '{tx[1]}'"
    if blk and (not tx or blk[0] < tx[0]):
        return "block_hash", f"nearest wording '{blk[1]}'"
    if tx and blk:
        return "ambiguous_hash", f"'{tx[1]}' and '{blk[1]}' are equally close"
    return "ambiguous_hash", "no transaction or block wording nearby"


def find_identifiers(text: str, message_ref: str = "") -> list[dict]:
    out = []
    for m in _CARDANO_RE.finditer(text or ""):
        out.append((m.start(), {**check_cardano(m.group(0)), "ref": message_ref}))
    for m in _HEX64_RE.finditer(text or ""):
        kind, why = classify_hash(text, m.start(), m.end())
        valid = kind != "ambiguous_hash"
        out.append((m.start(), {"type": kind, "value": m.group(1).lower(), "valid": valid, "ref": message_ref,
                                "detail": f"64-hex hash; {why}" + ("" if valid else ": not looked up")}))
    return [x for _, x in sorted(out, key=lambda p: p[0])]


def collect(messages: list[dict]) -> list[dict]:
    """Distinct identifiers across the conversation, first mention wins."""
    seen, out = set(), []
    for m in messages:
        for ident in find_identifiers(m.get("content", ""), m.get("ref", "")):
            if ident["value"] not in seen:
                seen.add(ident["value"])
                out.append(ident)
    return out


def short(value: str) -> str:
    return value if len(value) <= 24 else f"{value[:12]}…{value[-8:]}"
