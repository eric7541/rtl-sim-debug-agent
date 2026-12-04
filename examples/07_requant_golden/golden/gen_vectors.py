"""Software reference of the requantisation step and exporter of the golden vectors.

This file stands for "the quantised model on the software side". It lives in golden/ and is
never copied into the agent's working copy: the RTL designer only receives the vectors.

    python gen_vectors.py <out_dir>
"""
import random
import sys
from pathlib import Path

M, S = 13, 5


def requant(x: int) -> int:
    p = x * M
    q, r = p >> S, p & ((1 << S) - 1)          # floor division and remainder
    half = 1 << (S - 1)
    if r > half or (r == half and (q & 1)):     # round half to even (numpy.rint / torch.round)
        q += 1
    return max(-127, min(127, q))               # symmetric ("narrow") int8 range


def sample(rng: random.Random) -> int:
    u = rng.random()
    if u < 0.90:
        return rng.randint(-300, 300)           # in range
    return rng.randint(-2000, 2000)             # occasionally saturating


def export(out_dir: Path, tag: str, seed: int, n: int = 2000) -> None:
    rng = random.Random(seed)
    xs = [sample(rng) for _ in range(n)]
    (out_dir / f"in{tag}.hex").write_text("".join(f"{x & 0xFFFF:04x}\n" for x in xs))
    (out_dir / f"exp{tag}.hex").write_text("".join(f"{requant(x) & 0xFF:02x}\n" for x in xs))


if __name__ == "__main__":
    out = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
    out.mkdir(parents=True, exist_ok=True)
    export(out, "", seed=7)        # visible set
    export(out, "_b", seed=21)     # held-out sets
    export(out, "_c", seed=22)
