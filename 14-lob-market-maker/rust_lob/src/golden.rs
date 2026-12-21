//! Canonical integer fill-tape golden emitter (Calm / Balanced / Toxic).
//!
//! The scenario streams below are bit-for-bit mirrors of
//!   * `14-lob-market-maker/lob_wasm.c`        (C11 WebAssembly, SoA)
//!   * `lob_simulator.html` `<script id="lob-tape-engine">` (JS TypedArray)
//!
//! Canonical tape record (20 bytes, little-endian, zero floats):
//!   fill_seq u32 | order_id u32 | side u8 | pad u8[3] | price_ticks i32 | qty u32
//! `order_id` is the RESTING order's generation-tagged id, `side` is the TAKER side
//! (0 = buy, 1 = sell), `price_ticks` is the resting level's integer tick.

use crate::{clamp_tick, Mulberry32, OrderBook, OWNER_LP, OWNER_NOISE, SIDE_BUY, SIDE_SELL};

pub const GOLDEN_SEED: u32 = 20261220;
pub const GOLDEN_N_ORDERS: usize = 100_000;
pub const RECORD_BYTES: usize = 20;
pub const RECORD_LAYOUT: &str =
    "fill_seq:u32le@0,order_id:u32le@4,side:u8@8,pad:u8[3]@9,price_ticks:i32le@12,qty:u32le@16";

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Regime {
    Calm = 0,
    Balanced = 1,
    Toxic = 2,
}

impl Regime {
    pub const ALL: [Regime; 3] = [Regime::Calm, Regime::Balanced, Regime::Toxic];

    pub fn name(self) -> &'static str {
        match self {
            Regime::Calm => "calm",
            Regime::Balanced => "balanced",
            Regime::Toxic => "toxic",
        }
    }

    pub fn from_name(s: &str) -> Option<Regime> {
        match s {
            "calm" => Some(Regime::Calm),
            "balanced" => Some(Regime::Balanced),
            "toxic" => Some(Regime::Toxic),
            _ => None,
        }
    }
}

/// Runs the deterministic order stream and returns the canonical fill tape bytes.
pub fn run_tape(regime: Regime, seed: u32, n_orders: usize) -> (Vec<u8>, u64, i32) {
    let mut book = OrderBook::new(100.0);
    let mut rng = Mulberry32::new(seed);
    let mut ring = [-1i32; 512];
    let mut head = 0usize;
    let mut tape: Vec<u8> = Vec::with_capacity(1 << 20);
    let mut seq: u32 = 0;

    // Seeding ladder (no fills possible: strictly non-crossing)
    for off in 1..=25 {
        let b = book.limit_buy(0, 10000 - off, 10, OWNER_LP, |_, _| {});
        ring[head] = b;
        head = (head + 1) & 511;
        let a = book.limit_sell(0, 10000 + off, 10, OWNER_LP, |_, _| {});
        ring[head] = a;
        head = (head + 1) & 511;
    }

    let mut center: i32 = 10000;
    let mut toxic_dir: i32 = 1;

    macro_rules! emit {
        () => {
            |_: &mut OrderBook, f: crate::Fill| {
                tape.extend_from_slice(&seq.to_le_bytes());
                tape.extend_from_slice(&(f.resting_order_id as u32).to_le_bytes());
                tape.push(f.taker_side as u8);
                tape.extend_from_slice(&[0u8, 0u8, 0u8]);
                tape.extend_from_slice(&f.price_tick.to_le_bytes());
                tape.extend_from_slice(&(f.qty as u32).to_le_bytes());
                seq = seq.wrapping_add(1);
            }
        };
    }

    for _ in 0..n_orders {
        let r = rng.next_u32();
        let op = r & 7;
        let qty = 1 + ((r >> 6) & 7) as i32;
        let off = ((r >> 9) & 15) as i32;

        match regime {
            Regime::Balanced => {
                if (r & 31) == 0 {
                    center = clamp_tick(center + if (r & 32) == 0 { 1 } else { -1 });
                }
                if op < 3 {
                    let id = book.limit_buy(0, center - off + 2, qty, OWNER_LP, emit!());
                    if id > 0 {
                        let old = ring[head];
                        if old > 0 {
                            book.cancel(old);
                        }
                        ring[head] = id;
                        head = (head + 1) & 511;
                    }
                } else if op < 6 {
                    let id = book.limit_sell(0, center + off - 2, qty, OWNER_LP, emit!());
                    if id > 0 {
                        let old = ring[head];
                        if old > 0 {
                            book.cancel(old);
                        }
                        ring[head] = id;
                        head = (head + 1) & 511;
                    }
                } else if op == 6 {
                    let idx = ((r >> 13) & 511) as usize;
                    let oid = ring[idx];
                    if oid > 0 {
                        book.cancel(oid);
                        ring[idx] = -1;
                    }
                } else if (r & 64) == 0 {
                    book.ioc_buy(0, center + 4, qty, OWNER_NOISE, emit!());
                } else {
                    book.ioc_sell(0, center - 4, qty, OWNER_NOISE, emit!());
                }
            }
            Regime::Calm => {
                if (r & 63) == 0 {
                    center = clamp_tick(center + if (r & 64) == 0 { 1 } else { -1 });
                }
                let jit = ((r >> 22) & 1) as i32;
                if op < 3 {
                    let id = book.limit_buy(0, center - off - 1 + jit, qty, OWNER_LP, emit!());
                    if id > 0 {
                        let old = ring[head];
                        if old > 0 {
                            book.cancel(old);
                        }
                        ring[head] = id;
                        head = (head + 1) & 511;
                    }
                } else if op < 6 {
                    let id = book.limit_sell(0, center + off + 1 - jit, qty, OWNER_LP, emit!());
                    if id > 0 {
                        let old = ring[head];
                        if old > 0 {
                            book.cancel(old);
                        }
                        ring[head] = id;
                        head = (head + 1) & 511;
                    }
                } else if op == 6 {
                    let idx = ((r >> 13) & 511) as usize;
                    let oid = ring[idx];
                    if oid > 0 {
                        book.cancel(oid);
                        ring[idx] = -1;
                    }
                } else if (r & 128) == 0 {
                    book.ioc_buy(0, center + 3, qty, OWNER_NOISE, emit!());
                } else {
                    book.ioc_sell(0, center - 3, qty, OWNER_NOISE, emit!());
                }
            }
            Regime::Toxic => {
                if (r & 255) == 0 {
                    toxic_dir = if ((r >> 8) & 1) == 0 { 1 } else { -1 };
                }
                if (r & 15) == 0 {
                    let step_dir = if ((r >> 4) & 3) != 0 { toxic_dir } else { -toxic_dir };
                    center = clamp_tick(center + step_dir);
                }
                if op < 3 {
                    let id = book.limit_buy(0, center - off + 1, qty, OWNER_LP, emit!());
                    if id > 0 {
                        let old = ring[head];
                        if old > 0 {
                            book.cancel(old);
                        }
                        ring[head] = id;
                        head = (head + 1) & 511;
                    }
                } else if op < 6 {
                    let id = book.limit_sell(0, center + off - 1, qty, OWNER_LP, emit!());
                    if id > 0 {
                        let old = ring[head];
                        if old > 0 {
                            book.cancel(old);
                        }
                        ring[head] = id;
                        head = (head + 1) & 511;
                    }
                } else if op == 6 && (r & 128) == 0 {
                    let idx = ((r >> 13) & 511) as usize;
                    let oid = ring[idx];
                    if oid > 0 {
                        book.cancel(oid);
                        ring[idx] = -1;
                    }
                } else {
                    let sweep_buy = if ((r >> 16) & 3) != 0 { toxic_dir > 0 } else { toxic_dir < 0 };
                    let sweep_qty = qty + ((r >> 18) & 7) as i32;
                    if sweep_buy {
                        book.ioc_buy(0, center + 6, sweep_qty, OWNER_NOISE, emit!());
                    } else {
                        book.ioc_sell(0, center - 6, sweep_qty, OWNER_NOISE, emit!());
                    }
                }
            }
        }
    }

    let _ = (SIDE_BUY, SIDE_SELL);
    (tape, seq as u64, book.active_orders)
}

// ---------------------------------------------------------------------------
// Zero-dependency FIPS 180-4 SHA-256
// ---------------------------------------------------------------------------

const K: [u32; 64] = [
    0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
    0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
    0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
    0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
    0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
    0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
    0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
    0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2,
];

pub fn sha256_hex(data: &[u8]) -> String {
    let mut h: [u32; 8] = [
        0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19,
    ];
    let mut msg = data.to_vec();
    let bit_len = (data.len() as u64).wrapping_mul(8);
    msg.push(0x80);
    while msg.len() % 64 != 56 {
        msg.push(0);
    }
    msg.extend_from_slice(&bit_len.to_be_bytes());

    for chunk in msg.chunks_exact(64) {
        let mut w = [0u32; 64];
        for i in 0..16 {
            w[i] = u32::from_be_bytes([chunk[4 * i], chunk[4 * i + 1], chunk[4 * i + 2], chunk[4 * i + 3]]);
        }
        for i in 16..64 {
            let s0 = w[i - 15].rotate_right(7) ^ w[i - 15].rotate_right(18) ^ (w[i - 15] >> 3);
            let s1 = w[i - 2].rotate_right(17) ^ w[i - 2].rotate_right(19) ^ (w[i - 2] >> 10);
            w[i] = w[i - 16].wrapping_add(s0).wrapping_add(w[i - 7]).wrapping_add(s1);
        }
        let mut a = h[0];
        let mut b = h[1];
        let mut c = h[2];
        let mut d = h[3];
        let mut e = h[4];
        let mut f = h[5];
        let mut g = h[6];
        let mut hh = h[7];
        for i in 0..64 {
            let s1 = e.rotate_right(6) ^ e.rotate_right(11) ^ e.rotate_right(25);
            let ch = (e & f) ^ ((!e) & g);
            let t1 = hh.wrapping_add(s1).wrapping_add(ch).wrapping_add(K[i]).wrapping_add(w[i]);
            let s0 = a.rotate_right(2) ^ a.rotate_right(13) ^ a.rotate_right(22);
            let maj = (a & b) ^ (a & c) ^ (b & c);
            let t2 = s0.wrapping_add(maj);
            hh = g;
            g = f;
            f = e;
            e = d.wrapping_add(t1);
            d = c;
            c = b;
            b = a;
            a = t1.wrapping_add(t2);
        }
        h[0] = h[0].wrapping_add(a);
        h[1] = h[1].wrapping_add(b);
        h[2] = h[2].wrapping_add(c);
        h[3] = h[3].wrapping_add(d);
        h[4] = h[4].wrapping_add(e);
        h[5] = h[5].wrapping_add(f);
        h[6] = h[6].wrapping_add(g);
        h[7] = h[7].wrapping_add(hh);
    }
    let mut out = String::with_capacity(64);
    for v in h.iter() {
        out.push_str(&format!("{:08x}", v));
    }
    out
}

/// Emits the committed golden artifact JSON (`golden_tape.json`).
pub fn golden_json(rustc: &str, commit: &str) -> String {
    let mut s = String::new();
    s.push_str("{\n");
    s.push_str("  \"schema\": \"qs-lob-golden-tape/1\",\n");
    s.push_str(&format!("  \"seed\": {},\n", GOLDEN_SEED));
    s.push_str(&format!("  \"n_orders\": {},\n", GOLDEN_N_ORDERS));
    s.push_str(&format!("  \"record_layout\": \"{}\",\n", RECORD_LAYOUT));
    s.push_str(&format!("  \"record_bytes\": {},\n", RECORD_BYTES));
    s.push_str(&format!("  \"rustc\": \"{}\",\n", rustc));
    s.push_str(&format!("  \"commit\": \"{}\",\n", commit));
    s.push_str("  \"regimes\": {\n");
    for (i, rg) in Regime::ALL.iter().enumerate() {
        let (tape, fills, active) = run_tape(*rg, GOLDEN_SEED, GOLDEN_N_ORDERS);
        s.push_str(&format!(
            "    \"{}\": {{\"sha256\": \"{}\", \"n_fills\": {}, \"tape_bytes\": {}, \"active_orders\": {}}}{}\n",
            rg.name(),
            sha256_hex(&tape),
            fills,
            tape.len(),
            active,
            if i + 1 < Regime::ALL.len() { "," } else { "" }
        ));
    }
    s.push_str("  }\n}\n");
    s
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn sha256_known_vectors() {
        assert_eq!(
            sha256_hex(b""),
            "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
        );
        assert_eq!(
            sha256_hex(b"abc"),
            "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
        );
    }

    #[test]
    fn golden_tape_is_deterministic_and_nonempty() {
        for rg in Regime::ALL {
            let (a, fa, _) = run_tape(rg, GOLDEN_SEED, 20_000);
            let (b, fb, _) = run_tape(rg, GOLDEN_SEED, 20_000);
            assert_eq!(a, b);
            assert_eq!(fa, fb);
            assert!(fa > 100);
            assert_eq!(a.len(), (fa as usize) * RECORD_BYTES);
        }
    }
}
