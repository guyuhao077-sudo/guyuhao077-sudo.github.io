//! Zero-Allocation Integer-Tick Price-Time Priority Limit Order Book (LOB)
//! + Avellaneda–Stoikov (2008) Optimal Market-Making Engine.
//!
//! Designed for bit-exact deterministic parity with the browser TypedArray engine
//! (`lob_simulator.html` `<script id="lob-engine">`).

pub mod golden;

pub const TICK_SIZE: f64 = 0.01;
pub const INV_TICK: f64 = 100.0;
pub const BASE_TICK: i32 = 5000; // $50.00
pub const NUM_LEVELS: usize = 10000; // $50.00 .. $149.99
pub const MAX_TICK: i32 = BASE_TICK + (NUM_LEVELS as i32) - 1;
pub const CAP: usize = 16384; // Power of 2 for O(1) bitmask slot decode
pub const CAP_MASK: i32 = (CAP as i32) - 1;

pub const SIDE_BUY: i32 = 0;
pub const SIDE_SELL: i32 = 1;

pub const OWNER_LP: i32 = 0;
pub const OWNER_MM: i32 = 1;
pub const OWNER_NOISE: i32 = 2;
pub const OWNER_TOXIC: i32 = 3;

pub const DT: f64 = 0.001;
pub const SQRT_DT: f64 = 0.03162277660168379; // sqrt(0.001) exact IEEE-754 f64
pub const TAU: f64 = 0.20; // Stationary rolling risk horizon (200 steps of 1000-step session)
pub const TWO_PI: f64 = 6.283185307179586;

pub const LP_RING_SIZE: usize = 56;
pub const MARKOUT_H: usize = 10;
pub const MM_QUOTE_SIZE: i32 = 2;

#[inline]
pub fn clamp_tick(t: i32) -> i32 {
    if t < BASE_TICK {
        BASE_TICK
    } else if t > MAX_TICK {
        MAX_TICK
    } else {
        t
    }
}

#[inline]
pub fn clamp_f64(x: f64, lo: f64, hi: f64) -> f64 {
    if x < lo {
        lo
    } else if x > hi {
        hi
    } else {
        x
    }
}

/// Deterministic 32-bit PRNG (Mulberry32) — 100% bit-identical to JS `Math.imul` / `>>> 0`.
#[derive(Clone, Debug)]
pub struct Mulberry32 {
    pub state: u32,
}

impl Mulberry32 {
    pub fn new(seed: u32) -> Self {
        Self { state: seed }
    }

    #[inline]
    pub fn next_u32(&mut self) -> u32 {
        self.state = self.state.wrapping_add(0x6D2B79F5);
        let mut t = self.state;
        t = (t ^ (t >> 15)).wrapping_mul(t | 1);
        t ^= t.wrapping_add((t ^ (t >> 7)).wrapping_mul(t | 61));
        t ^ (t >> 14)
    }

    #[inline]
    pub fn next_f64(&mut self) -> f64 {
        (self.next_u32() as f64) / 4294967296.0
    }

    #[inline]
    pub fn next_open_f64(&mut self) -> f64 {
        ((self.next_u32() as f64) + 0.5) / 4294967296.0
    }

    #[inline]
    pub fn next_normal(&mut self) -> f64 {
        let u1 = self.next_open_f64();
        let u2 = self.next_f64();
        (-2.0 * u1.ln()).sqrt() * (TWO_PI * u2).cos()
    }
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Fill {
    pub step: i32,
    pub price_tick: i32,
    pub qty: i32,
    pub taker_side: i32,
    pub resting_owner: i32,
    pub taker_owner: i32,
    pub resting_order_id: i32,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct LevelSnapshot {
    pub tick: i32,
    pub price: f64,
    pub volume: i32,
    pub mm_volume: i32,
}

#[derive(Clone, Debug)]
pub struct L2Snapshot {
    pub bids: Vec<LevelSnapshot>,
    pub asks: Vec<LevelSnapshot>,
}

/// Structure-of-Arrays (SoA) zero-allocation Price-Time Priority Limit Order Book.
pub struct OrderBook {
    // Per-price-level intrusive FIFO queue heads/tails and aggregate volumes
    pub bid_head: Vec<i32>,
    pub bid_tail: Vec<i32>,
    pub bid_vol: Vec<i32>,
    pub bid_mm_vol: Vec<i32>,

    pub ask_head: Vec<i32>,
    pub ask_tail: Vec<i32>,
    pub ask_vol: Vec<i32>,
    pub ask_mm_vol: Vec<i32>,

    // Order slab (SoA)
    pub ord_id: Vec<i32>,
    pub ord_gen: Vec<i32>,
    pub ord_side: Vec<i32>,
    pub ord_lvl: Vec<i32>,
    pub ord_qty: Vec<i32>,
    pub ord_owner: Vec<i32>,
    pub ord_prev: Vec<i32>,
    pub ord_next: Vec<i32>,
    pub ord_active: Vec<i32>,

    // O(1) free slot stack
    pub free_stack: Vec<i32>,
    pub free_top: usize,

    // Book top-of-book indices in 0..NUM_LEVELS (-1 if no bids, NUM_LEVELS as i32 if no asks)
    pub best_bid: i32,
    pub best_ask: i32,
    pub last_mid: f64,
    pub active_orders: i32,
    pub total_fills: u64,
}

impl OrderBook {
    pub fn new(initial_mid: f64) -> Self {
        let mut free_stack = vec![0i32; CAP];
        for i in 0..CAP {
            free_stack[i] = (CAP - 1 - i) as i32;
        }
        Self {
            bid_head: vec![-1; NUM_LEVELS],
            bid_tail: vec![-1; NUM_LEVELS],
            bid_vol: vec![0; NUM_LEVELS],
            bid_mm_vol: vec![0; NUM_LEVELS],

            ask_head: vec![-1; NUM_LEVELS],
            ask_tail: vec![-1; NUM_LEVELS],
            ask_vol: vec![0; NUM_LEVELS],
            ask_mm_vol: vec![0; NUM_LEVELS],

            ord_id: vec![0; CAP],
            ord_gen: vec![1; CAP],
            ord_side: vec![0; CAP],
            ord_lvl: vec![0; CAP],
            ord_qty: vec![0; CAP],
            ord_owner: vec![0; CAP],
            ord_prev: vec![-1; CAP],
            ord_next: vec![-1; CAP],
            ord_active: vec![0; CAP],

            free_stack,
            free_top: CAP,

            best_bid: -1,
            best_ask: NUM_LEVELS as i32,
            last_mid: initial_mid,
            active_orders: 0,
            total_fills: 0,
        }
    }

    #[inline]
    pub fn best_bid_tick(&self) -> Option<i32> {
        if self.best_bid >= 0 {
            Some(BASE_TICK + self.best_bid)
        } else {
            None
        }
    }

    #[inline]
    pub fn best_ask_tick(&self) -> Option<i32> {
        if self.best_ask < NUM_LEVELS as i32 {
            Some(BASE_TICK + self.best_ask)
        } else {
            None
        }
    }

    #[inline]
    pub fn best_bid_price(&self) -> f64 {
        if self.best_bid >= 0 {
            ((BASE_TICK + self.best_bid) as f64) * TICK_SIZE
        } else {
            self.last_mid - TICK_SIZE
        }
    }

    #[inline]
    pub fn best_ask_price(&self) -> f64 {
        if self.best_ask < NUM_LEVELS as i32 {
            ((BASE_TICK + self.best_ask) as f64) * TICK_SIZE
        } else {
            self.last_mid + TICK_SIZE
        }
    }

    #[inline]
    pub fn mid_price(&mut self) -> f64 {
        if self.best_bid >= 0 && self.best_ask < NUM_LEVELS as i32 {
            let m = 0.5 * (self.best_bid_price() + self.best_ask_price());
            self.last_mid = m;
            m
        } else if self.best_bid >= 0 {
            let m = self.best_bid_price() + 0.5 * TICK_SIZE;
            self.last_mid = m;
            m
        } else if self.best_ask < NUM_LEVELS as i32 {
            let m = self.best_ask_price() - 0.5 * TICK_SIZE;
            self.last_mid = m;
            m
        } else {
            self.last_mid
        }
    }

    #[inline]
    pub fn mid_price_readonly(&self) -> f64 {
        if self.best_bid >= 0 && self.best_ask < NUM_LEVELS as i32 {
            0.5 * (self.best_bid_price() + self.best_ask_price())
        } else if self.best_bid >= 0 {
            self.best_bid_price() + 0.5 * TICK_SIZE
        } else if self.best_ask < NUM_LEVELS as i32 {
            self.best_ask_price() - 0.5 * TICK_SIZE
        } else {
            self.last_mid
        }
    }

    #[inline]
    pub fn micro_price(&self) -> f64 {
        if self.best_bid >= 0 && self.best_ask < NUM_LEVELS as i32 {
            let vb = self.bid_vol[self.best_bid as usize] as f64;
            let va = self.ask_vol[self.best_ask as usize] as f64;
            let pb = self.best_bid_price();
            let pa = self.best_ask_price();
            if vb + va > 0.0 {
                (vb * pa + va * pb) / (vb + va)
            } else {
                0.5 * (pb + pa)
            }
        } else {
            self.mid_price_readonly()
        }
    }

    #[inline]
    pub fn obi(&self) -> f64 {
        if self.best_bid >= 0 && self.best_ask < NUM_LEVELS as i32 {
            let vb = self.bid_vol[self.best_bid as usize] as f64;
            let va = self.ask_vol[self.best_ask as usize] as f64;
            if vb + va > 0.0 {
                (vb - va) / (vb + va)
            } else {
                0.0
            }
        } else {
            0.0
        }
    }

    #[inline]
    pub fn spread_bps(&self) -> f64 {
        if self.best_bid >= 0 && self.best_ask < NUM_LEVELS as i32 {
            let pb = self.best_bid_price();
            let pa = self.best_ask_price();
            let mid = 0.5 * (pb + pa);
            if mid > 0.0 {
                ((pa - pb) / mid) * 10000.0
            } else {
                0.0
            }
        } else {
            0.0
        }
    }

    #[inline]
    fn alloc_slot(&mut self) -> Option<usize> {
        if self.free_top == 0 {
            return None;
        }
        self.free_top -= 1;
        Some(self.free_stack[self.free_top] as usize)
    }

    #[inline]
    fn free_slot(&mut self, slot: usize) {
        self.ord_active[slot] = 0;
        self.ord_prev[slot] = -1;
        self.ord_next[slot] = -1;
        self.ord_qty[slot] = 0;
        let g = self.ord_gen[slot] + 1;
        self.ord_gen[slot] = if g > 130000 { 1 } else { g };
        self.free_stack[self.free_top] = slot as i32;
        self.free_top += 1;
        self.active_orders -= 1;
    }

    #[inline]
    fn advance_best_bid(&mut self) {
        let mut idx = self.best_bid;
        while idx >= 0 && self.bid_head[idx as usize] == -1 {
            idx -= 1;
        }
        self.best_bid = idx;
    }

    #[inline]
    fn advance_best_ask(&mut self) {
        let mut idx = self.best_ask;
        let max_l = NUM_LEVELS as i32;
        while idx < max_l && self.ask_head[idx as usize] == -1 {
            idx += 1;
        }
        self.best_ask = idx;
    }

    #[inline]
    fn insert_resting(&mut self, side: i32, lvl: usize, qty: i32, owner: i32) -> i32 {
        let slot = match self.alloc_slot() {
            Some(s) => s,
            None => return -1,
        };
        let id = self.ord_gen[slot] * (CAP as i32) + (slot as i32);
        self.ord_id[slot] = id;
        self.ord_side[slot] = side;
        self.ord_lvl[slot] = lvl as i32;
        self.ord_qty[slot] = qty;
        self.ord_owner[slot] = owner;
        self.ord_active[slot] = 1;
        self.ord_next[slot] = -1;
        self.active_orders += 1;

        if side == SIDE_BUY {
            let tail = self.bid_tail[lvl];
            if tail == -1 {
                self.bid_head[lvl] = slot as i32;
                self.bid_tail[lvl] = slot as i32;
                self.ord_prev[slot] = -1;
            } else {
                self.ord_next[tail as usize] = slot as i32;
                self.ord_prev[slot] = tail;
                self.bid_tail[lvl] = slot as i32;
            }
            self.bid_vol[lvl] += qty;
            if owner == OWNER_MM {
                self.bid_mm_vol[lvl] += qty;
            }
            if (lvl as i32) > self.best_bid {
                self.best_bid = lvl as i32;
            }
        } else {
            let tail = self.ask_tail[lvl];
            if tail == -1 {
                self.ask_head[lvl] = slot as i32;
                self.ask_tail[lvl] = slot as i32;
                self.ord_prev[slot] = -1;
            } else {
                self.ord_next[tail as usize] = slot as i32;
                self.ord_prev[slot] = tail;
                self.ask_tail[lvl] = slot as i32;
            }
            self.ask_vol[lvl] += qty;
            if owner == OWNER_MM {
                self.ask_mm_vol[lvl] += qty;
            }
            if (lvl as i32) < self.best_ask {
                self.best_ask = lvl as i32;
            }
        }
        id
    }

    #[inline]
    pub fn cancel(&mut self, order_id: i32) -> bool {
        if order_id <= 0 {
            return false;
        }
        let slot = (order_id & CAP_MASK) as usize;
        if self.ord_active[slot] == 0 || self.ord_id[slot] != order_id {
            return false;
        }
        let side = self.ord_side[slot];
        let lvl = self.ord_lvl[slot] as usize;
        let qty = self.ord_qty[slot];
        let owner = self.ord_owner[slot];
        let prev = self.ord_prev[slot];
        let next = self.ord_next[slot];

        if side == SIDE_BUY {
            if prev == -1 {
                self.bid_head[lvl] = next;
            } else {
                self.ord_next[prev as usize] = next;
            }
            if next == -1 {
                self.bid_tail[lvl] = prev;
            } else {
                self.ord_prev[next as usize] = prev;
            }
            self.bid_vol[lvl] -= qty;
            if owner == OWNER_MM {
                self.bid_mm_vol[lvl] -= qty;
            }
            self.free_slot(slot);
            if self.bid_head[lvl] == -1 && (lvl as i32) == self.best_bid {
                self.advance_best_bid();
            }
        } else {
            if prev == -1 {
                self.ask_head[lvl] = next;
            } else {
                self.ord_next[prev as usize] = next;
            }
            if next == -1 {
                self.ask_tail[lvl] = prev;
            } else {
                self.ord_prev[next as usize] = prev;
            }
            self.ask_vol[lvl] -= qty;
            if owner == OWNER_MM {
                self.ask_mm_vol[lvl] -= qty;
            }
            self.free_slot(slot);
            if self.ask_head[lvl] == -1 && (lvl as i32) == self.best_ask {
                self.advance_best_ask();
            }
        }
        true
    }

    /// Core Price-Time Priority Matching Engine.
    /// `limit_lvl`: inclusive price level limit (`NUM_LEVELS` for MarketBuy, `-1` for MarketSell).
    /// `rest_remainder`: `true` for Limit orders, `false` for Market / IOC orders.
    /// Returns resting `order_id` (`-1` if fully filled or non-resting).
    #[inline]
    pub fn submit_order<F>(
        &mut self,
        step: i32,
        side: i32,
        limit_tick: i32,
        mut qty: i32,
        owner: i32,
        rest_remainder: bool,
        mut on_fill: F,
    ) -> i32
    where
        F: FnMut(&mut OrderBook, Fill),
    {
        if qty <= 0 {
            return -1;
        }
        let max_l = NUM_LEVELS as i32;

        if side == SIDE_BUY {
            let lim_lvl = if rest_remainder {
                clamp_tick(limit_tick) - BASE_TICK
            } else if limit_tick > MAX_TICK {
                max_l - 1
            } else if limit_tick < BASE_TICK {
                -1
            } else {
                limit_tick - BASE_TICK
            };

            while qty > 0 && self.best_ask < max_l && self.best_ask <= lim_lvl {
                let lvl = self.best_ask as usize;
                let head = self.ask_head[lvl];
                if head == -1 {
                    self.advance_best_ask();
                    continue;
                }
                let h = head as usize;
                let rest_qty = self.ord_qty[h];
                let fill_qty = if qty < rest_qty { qty } else { rest_qty };
                let rest_owner = self.ord_owner[h];
                let rest_id = self.ord_id[h];
                let fill = Fill {
                    step,
                    price_tick: BASE_TICK + (lvl as i32),
                    qty: fill_qty,
                    taker_side: SIDE_BUY,
                    resting_owner: rest_owner,
                    taker_owner: owner,
                    resting_order_id: rest_id,
                };

                // Fire callback BEFORE mutating top-of-book so s_pre is exact pre-fill mid
                on_fill(self, fill);

                qty -= fill_qty;
                self.ord_qty[h] -= fill_qty;
                self.ask_vol[lvl] -= fill_qty;
                if rest_owner == OWNER_MM {
                    self.ask_mm_vol[lvl] -= fill_qty;
                }
                self.total_fills += 1;

                if self.ord_qty[h] == 0 {
                    let next = self.ord_next[h];
                    self.ask_head[lvl] = next;
                    if next == -1 {
                        self.ask_tail[lvl] = -1;
                    } else {
                        self.ord_prev[next as usize] = -1;
                    }
                    self.free_slot(h);
                    if self.ask_head[lvl] == -1 {
                        self.advance_best_ask();
                    }
                }
            }

            if qty > 0 && rest_remainder {
                self.insert_resting(SIDE_BUY, lim_lvl as usize, qty, owner)
            } else {
                -1
            }
        } else {
            let lim_lvl = if rest_remainder {
                clamp_tick(limit_tick) - BASE_TICK
            } else if limit_tick < BASE_TICK {
                0
            } else if limit_tick > MAX_TICK {
                max_l
            } else {
                limit_tick - BASE_TICK
            };

            while qty > 0 && self.best_bid >= 0 && self.best_bid >= lim_lvl {
                let lvl = self.best_bid as usize;
                let head = self.bid_head[lvl];
                if head == -1 {
                    self.advance_best_bid();
                    continue;
                }
                let h = head as usize;
                let rest_qty = self.ord_qty[h];
                let fill_qty = if qty < rest_qty { qty } else { rest_qty };
                let rest_owner = self.ord_owner[h];
                let rest_id = self.ord_id[h];
                let fill = Fill {
                    step,
                    price_tick: BASE_TICK + (lvl as i32),
                    qty: fill_qty,
                    taker_side: SIDE_SELL,
                    resting_owner: rest_owner,
                    taker_owner: owner,
                    resting_order_id: rest_id,
                };

                on_fill(self, fill);

                qty -= fill_qty;
                self.ord_qty[h] -= fill_qty;
                self.bid_vol[lvl] -= fill_qty;
                if rest_owner == OWNER_MM {
                    self.bid_mm_vol[lvl] -= fill_qty;
                }
                self.total_fills += 1;

                if self.ord_qty[h] == 0 {
                    let next = self.ord_next[h];
                    self.bid_head[lvl] = next;
                    if next == -1 {
                        self.bid_tail[lvl] = -1;
                    } else {
                        self.ord_prev[next as usize] = -1;
                    }
                    self.free_slot(h);
                    if self.bid_head[lvl] == -1 {
                        self.advance_best_bid();
                    }
                }
            }

            if qty > 0 && rest_remainder {
                self.insert_resting(SIDE_SELL, lim_lvl as usize, qty, owner)
            } else {
                -1
            }
        }
    }

    pub fn limit_buy<F>(&mut self, step: i32, tick: i32, qty: i32, owner: i32, on_fill: F) -> i32
    where
        F: FnMut(&mut OrderBook, Fill),
    {
        self.submit_order(step, SIDE_BUY, tick, qty, owner, true, on_fill)
    }

    pub fn limit_sell<F>(&mut self, step: i32, tick: i32, qty: i32, owner: i32, on_fill: F) -> i32
    where
        F: FnMut(&mut OrderBook, Fill),
    {
        self.submit_order(step, SIDE_SELL, tick, qty, owner, true, on_fill)
    }

    pub fn market_buy<F>(&mut self, step: i32, qty: i32, owner: i32, on_fill: F)
    where
        F: FnMut(&mut OrderBook, Fill),
    {
        self.submit_order(step, SIDE_BUY, MAX_TICK + 1, qty, owner, false, on_fill);
    }

    pub fn market_sell<F>(&mut self, step: i32, qty: i32, owner: i32, on_fill: F)
    where
        F: FnMut(&mut OrderBook, Fill),
    {
        self.submit_order(step, SIDE_SELL, BASE_TICK - 1, qty, owner, false, on_fill);
    }

    pub fn ioc_buy<F>(&mut self, step: i32, tick: i32, qty: i32, owner: i32, on_fill: F)
    where
        F: FnMut(&mut OrderBook, Fill),
    {
        self.submit_order(step, SIDE_BUY, tick, qty, owner, false, on_fill);
    }

    pub fn ioc_sell<F>(&mut self, step: i32, tick: i32, qty: i32, owner: i32, on_fill: F)
    where
        F: FnMut(&mut OrderBook, Fill),
    {
        self.submit_order(step, SIDE_SELL, tick, qty, owner, false, on_fill);
    }

    pub fn l2_snapshot(&self, depth: usize) -> L2Snapshot {
        let mut bids = Vec::with_capacity(depth);
        let mut idx = self.best_bid;
        while idx >= 0 && bids.len() < depth {
            let u = idx as usize;
            let v = self.bid_vol[u];
            if v > 0 {
                let t = BASE_TICK + idx;
                bids.push(LevelSnapshot {
                    tick: t,
                    price: (t as f64) * TICK_SIZE,
                    volume: v,
                    mm_volume: self.bid_mm_vol[u],
                });
            }
            idx -= 1;
        }

        let mut asks = Vec::with_capacity(depth);
        let mut aidx = self.best_ask;
        let max_l = NUM_LEVELS as i32;
        while aidx < max_l && asks.len() < depth {
            let u = aidx as usize;
            let v = self.ask_vol[u];
            if v > 0 {
                let t = BASE_TICK + aidx;
                asks.push(LevelSnapshot {
                    tick: t,
                    price: (t as f64) * TICK_SIZE,
                    volume: v,
                    mm_volume: self.ask_mm_vol[u],
                });
            }
            aidx += 1;
        }

        L2Snapshot { bids, asks }
    }
}

/// Avellaneda–Stoikov (2008) closed-form optimal quote computation.
#[derive(Clone, Copy, Debug)]
pub struct AsQuote {
    pub reservation_price: f64,
    pub optimal_spread: f64,
    pub bid_tick: i32,
    pub ask_tick: i32,
}

#[inline]
pub fn compute_as_quote(
    mid: f64,
    q: i32,
    sigma: f64,
    gamma: f64,
    kappa: f64,
    tau: f64,
) -> AsQuote {
    let g = if gamma < 1e-6 { 1e-6 } else { gamma };
    let k = if kappa < 0.5 { 0.5 } else { kappa };
    let var_term = g * sigma * sigma * tau;
    let r = mid - (q as f64) * var_term;
    let spread = var_term + (2.0 / g) * (g / k).ln_1p();
    let half = 0.5 * spread;

    let mut bid_t = clamp_tick(((r - half) * INV_TICK + 1e-9).floor() as i32);
    let mut ask_t = clamp_tick(((r + half) * INV_TICK - 1e-9).ceil() as i32);
    if bid_t >= ask_t {
        if ask_t < MAX_TICK {
            ask_t = bid_t + 1;
        } else {
            bid_t = ask_t - 1;
        }
    }

    AsQuote {
        reservation_price: r,
        optimal_spread: spread,
        bid_tick: bid_t,
        ask_tick: ask_t,
    }
}

/// Exact Telescopic P&L Attribution Tracker for a Market Maker.
/// Invariant at every step:
///   total_equity(mid) == cash + q * mid == realized_spread - adverse_selection + inventory_mtm
#[derive(Clone, Debug)]
pub struct MmAccount {
    pub q: i32,
    pub cash: f64,
    pub realized_spread: f64,
    pub adverse_selection: f64,
    pub inventory_mtm: f64,
    pub last_marked_mid: f64,
    pub recent_q: i32,
    pub markout_dq: [i32; MARKOUT_H],
    pub fill_count: i32,
    pub toxic_fill_count: i32,
    pub bid_order_id: i32,
    pub ask_order_id: i32,
    pub last_bid_tick: i32,
    pub last_ask_tick: i32,
    pub last_reservation: f64,
    pub last_optimal_spread: f64,
}

impl MmAccount {
    pub fn new(initial_mid: f64) -> Self {
        Self {
            q: 0,
            cash: 0.0,
            realized_spread: 0.0,
            adverse_selection: 0.0,
            inventory_mtm: 0.0,
            last_marked_mid: initial_mid,
            recent_q: 0,
            markout_dq: [0; MARKOUT_H],
            fill_count: 0,
            toxic_fill_count: 0,
            bid_order_id: -1,
            ask_order_id: -1,
            last_bid_tick: -1,
            last_ask_tick: -1,
            last_reservation: initial_mid,
            last_optimal_spread: 0.0,
        }
    }

    #[inline]
    pub fn expire_markout_bucket(&mut self, step: i32) {
        let slot = (step as usize) % MARKOUT_H;
        self.recent_q -= self.markout_dq[slot];
        self.markout_dq[slot] = 0;
    }

    #[inline]
    pub fn mark_to_mid(&mut self, current_mid: f64) {
        let ds = current_mid - self.last_marked_mid;
        if ds != 0.0 {
            self.adverse_selection -= (self.recent_q as f64) * ds;
            self.inventory_mtm += ((self.q - self.recent_q) as f64) * ds;
            self.last_marked_mid = current_mid;
        }
    }

    #[inline]
    pub fn record_fill(&mut self, step: i32, s_pre: f64, price_tick: i32, dq: i32, is_toxic: bool) {
        self.mark_to_mid(s_pre);
        let fill_price = (price_tick as f64) * TICK_SIZE;
        let dqf = dq as f64;
        self.cash -= dqf * fill_price;
        self.q += dq;
        self.realized_spread += dqf * (s_pre - fill_price);
        let slot = (step as usize) % MARKOUT_H;
        self.markout_dq[slot] += dq;
        self.recent_q += dq;
        self.fill_count += 1;
        if is_toxic {
            self.toxic_fill_count += 1;
        }
    }

    #[inline]
    pub fn total_equity(&self, mid: f64) -> f64 {
        self.cash + (self.q as f64) * mid
    }

    #[inline]
    pub fn attributed_equity(&self) -> f64 {
        self.realized_spread - self.adverse_selection + self.inventory_mtm
    }
}

#[derive(Clone, Copy, Debug)]
pub struct SimConfig {
    pub seed: u32,
    pub sigma: f64,
    pub gamma: f64,
    pub kappa: f64,
    pub toxicity: f64,
    pub q_max: i32,
}

#[derive(Clone, Copy, Debug)]
pub struct RecordedFill {
    pub step: i32,
    pub price_tick: i32,
    pub qty: i32,
    pub dq: i32,
    pub taker_side: i32,
    pub taker_owner: i32,
}

pub struct LobSimulator {
    pub cfg: SimConfig,
    pub rng: Mulberry32,
    pub step_count: i32,
    pub fair_value: f64,

    pub book: OrderBook,
    pub mm: MmAccount,
    pub lp_ring: [i32; LP_RING_SIZE],
    pub lp_head: usize,

    pub naive_book: OrderBook,
    pub naive_mm: MmAccount,
    pub naive_lp_ring: [i32; LP_RING_SIZE],
    pub naive_lp_head: usize,

    pub recent_mm_fills: Vec<RecordedFill>,
}

impl LobSimulator {
    pub fn new(cfg: SimConfig) -> Self {
        let initial_mid = 100.0;
        let mut sim = Self {
            cfg,
            rng: Mulberry32::new(cfg.seed),
            step_count: 0,
            fair_value: initial_mid,
            book: OrderBook::new(initial_mid),
            mm: MmAccount::new(initial_mid),
            lp_ring: [-1; LP_RING_SIZE],
            lp_head: 0,
            naive_book: OrderBook::new(initial_mid),
            naive_mm: MmAccount::new(initial_mid),
            naive_lp_ring: [-1; LP_RING_SIZE],
            naive_lp_head: 0,
            recent_mm_fills: Vec::with_capacity(64),
        };
        sim.seed_initial_books();
        sim
    }

    fn seed_initial_books(&mut self) {
        let center_tick = 10000; // $100.00
        for offset in 5..=18 {
            let sz = 4 + (offset % 5);
            let bid_t = center_tick - offset;
            let ask_t = center_tick + offset;
            let id_b = self.book.limit_buy(0, bid_t, sz, OWNER_LP, |_, _| {});
            self.push_lp_ring(id_b);
            let id_a = self.book.limit_sell(0, ask_t, sz, OWNER_LP, |_, _| {});
            self.push_lp_ring(id_a);

            let nid_b = self.naive_book.limit_buy(0, bid_t, sz, OWNER_LP, |_, _| {});
            self.push_naive_lp_ring(nid_b);
            let nid_a = self.naive_book.limit_sell(0, ask_t, sz, OWNER_LP, |_, _| {});
            self.push_naive_lp_ring(nid_a);
        }
        let m1 = self.book.mid_price();
        self.mm.last_marked_mid = m1;
        let m2 = self.naive_book.mid_price();
        self.naive_mm.last_marked_mid = m2;
    }

    #[inline]
    fn push_lp_ring(&mut self, new_id: i32) {
        let old = self.lp_ring[self.lp_head];
        if old > 0 {
            self.book.cancel(old);
        }
        self.lp_ring[self.lp_head] = new_id;
        self.lp_head = (self.lp_head + 1) % LP_RING_SIZE;
    }

    #[inline]
    fn push_naive_lp_ring(&mut self, new_id: i32) {
        let old = self.naive_lp_ring[self.naive_lp_head];
        if old > 0 {
            self.naive_book.cancel(old);
        }
        self.naive_lp_ring[self.naive_lp_head] = new_id;
        self.naive_lp_head = (self.naive_lp_head + 1) % LP_RING_SIZE;
    }

    fn record_as_fill(
        book: &mut OrderBook,
        mm: &mut MmAccount,
        recent_fills: &mut Vec<RecordedFill>,
        fill: Fill,
    ) {
        if fill.resting_owner == OWNER_MM {
            let s_pre = book.mid_price_readonly();
            let dq = if fill.taker_side == SIDE_BUY {
                -fill.qty
            } else {
                fill.qty
            };
            mm.record_fill(
                fill.step,
                s_pre,
                fill.price_tick,
                dq,
                fill.taker_owner == OWNER_TOXIC,
            );
            recent_fills.push(RecordedFill {
                step: fill.step,
                price_tick: fill.price_tick,
                qty: fill.qty,
                dq,
                taker_side: fill.taker_side,
                taker_owner: fill.taker_owner,
            });
            if recent_fills.len() > 64 {
                recent_fills.drain(0..32);
            }
        } else if fill.taker_owner == OWNER_MM {
            let s_pre = book.mid_price_readonly();
            let dq = if fill.taker_side == SIDE_BUY {
                fill.qty
            } else {
                -fill.qty
            };
            mm.record_fill(fill.step, s_pre, fill.price_tick, dq, false);
            recent_fills.push(RecordedFill {
                step: fill.step,
                price_tick: fill.price_tick,
                qty: fill.qty,
                dq,
                taker_side: fill.taker_side,
                taker_owner: fill.taker_owner,
            });
            if recent_fills.len() > 64 {
                recent_fills.drain(0..32);
            }
        }
    }

    fn record_naive_fill(book: &mut OrderBook, mm: &mut MmAccount, fill: Fill) {
        if fill.resting_owner == OWNER_MM {
            let s_pre = book.mid_price_readonly();
            let dq = if fill.taker_side == SIDE_BUY {
                -fill.qty
            } else {
                fill.qty
            };
            mm.record_fill(
                fill.step,
                s_pre,
                fill.price_tick,
                dq,
                fill.taker_owner == OWNER_TOXIC,
            );
        } else if fill.taker_owner == OWNER_MM {
            let s_pre = book.mid_price_readonly();
            let dq = if fill.taker_side == SIDE_BUY {
                fill.qty
            } else {
                -fill.qty
            };
            mm.record_fill(fill.step, s_pre, fill.price_tick, dq, false);
        }
    }

    pub fn step(&mut self) {
        self.step_count += 1;
        let step = self.step_count;

        self.mm.expire_markout_bucket(step);
        self.naive_mm.expire_markout_bucket(step);

        // 1. Latent fair value V(t) Brownian step
        let z = self.rng.next_normal();
        self.fair_value = clamp_f64(
            self.fair_value + self.cfg.sigma * SQRT_DT * z,
            55.0,
            145.0,
        );

        // 2a. Avellaneda–Stoikov MM quote cancel & replace on main book
        let mid = self.book.mid_price();
        self.mm.mark_to_mid(mid);

        if self.mm.bid_order_id > 0 {
            self.book.cancel(self.mm.bid_order_id);
            self.mm.bid_order_id = -1;
        }
        if self.mm.ask_order_id > 0 {
            self.book.cancel(self.mm.ask_order_id);
            self.mm.ask_order_id = -1;
        }

        let mid_after_cancel = self.book.mid_price();
        self.mm.mark_to_mid(mid_after_cancel);

        let q_as = compute_as_quote(
            mid_after_cancel,
            self.mm.q,
            self.cfg.sigma,
            self.cfg.gamma,
            self.cfg.kappa,
            TAU,
        );
        self.mm.last_reservation = q_as.reservation_price;
        self.mm.last_optimal_spread = q_as.optimal_spread;

        let q_max = self.cfg.q_max;
        let bid_room = q_max - self.mm.q;
        let ask_room = q_max + self.mm.q;
        let bid_sz = if bid_room > MM_QUOTE_SIZE {
            MM_QUOTE_SIZE
        } else if bid_room > 0 {
            bid_room
        } else {
            0
        };
        let ask_sz = if ask_room > MM_QUOTE_SIZE {
            MM_QUOTE_SIZE
        } else if ask_room > 0 {
            ask_room
        } else {
            0
        };

        if bid_sz > 0 {
            let mm_ref = &mut self.mm;
            let fills_ref = &mut self.recent_mm_fills;
            let id = self.book.limit_buy(step, q_as.bid_tick, bid_sz, OWNER_MM, |b, f| {
                Self::record_as_fill(b, mm_ref, fills_ref, f);
            });
            self.mm.bid_order_id = id;
            self.mm.last_bid_tick = q_as.bid_tick;
            let m_now = self.book.mid_price();
            self.mm.mark_to_mid(m_now);
        } else {
            self.mm.last_bid_tick = -1;
        }

        if ask_sz > 0 {
            let mm_ref = &mut self.mm;
            let fills_ref = &mut self.recent_mm_fills;
            let id = self.book.limit_sell(step, q_as.ask_tick, ask_sz, OWNER_MM, |b, f| {
                Self::record_as_fill(b, mm_ref, fills_ref, f);
            });
            self.mm.ask_order_id = id;
            self.mm.last_ask_tick = q_as.ask_tick;
            let m_now = self.book.mid_price();
            self.mm.mark_to_mid(m_now);
        } else {
            self.mm.last_ask_tick = -1;
        }

        // 2b. Naive Symmetric Quoter Baseline on twin book (r = mid, ZERO inventory skew!)
        let mid_n = self.naive_book.mid_price();
        self.naive_mm.mark_to_mid(mid_n);

        if self.naive_mm.bid_order_id > 0 {
            self.naive_book.cancel(self.naive_mm.bid_order_id);
            self.naive_mm.bid_order_id = -1;
        }
        if self.naive_mm.ask_order_id > 0 {
            self.naive_book.cancel(self.naive_mm.ask_order_id);
            self.naive_mm.ask_order_id = -1;
        }

        let mid_n_after = self.naive_book.mid_price();
        self.naive_mm.mark_to_mid(mid_n_after);

        let q_naive = compute_as_quote(
            mid_n_after,
            0, // Zero inventory skew!
            self.cfg.sigma,
            self.cfg.gamma,
            self.cfg.kappa,
            TAU,
        );
        self.naive_mm.last_reservation = mid_n_after;
        self.naive_mm.last_optimal_spread = q_naive.optimal_spread;

        let naive_q_max = q_max * 5;
        let n_bid_room = naive_q_max - self.naive_mm.q;
        let n_ask_room = naive_q_max + self.naive_mm.q;
        let n_bid_sz = if n_bid_room > MM_QUOTE_SIZE {
            MM_QUOTE_SIZE
        } else if n_bid_room > 0 {
            n_bid_room
        } else {
            0
        };
        let n_ask_sz = if n_ask_room > MM_QUOTE_SIZE {
            MM_QUOTE_SIZE
        } else if n_ask_room > 0 {
            n_ask_room
        } else {
            0
        };

        if n_bid_sz > 0 {
            let nmm_ref = &mut self.naive_mm;
            let id = self
                .naive_book
                .limit_buy(step, q_naive.bid_tick, n_bid_sz, OWNER_MM, |b, f| {
                    Self::record_naive_fill(b, nmm_ref, f);
                });
            self.naive_mm.bid_order_id = id;
            let m_now = self.naive_book.mid_price();
            self.naive_mm.mark_to_mid(m_now);
        }
        if n_ask_sz > 0 {
            let nmm_ref = &mut self.naive_mm;
            let id = self
                .naive_book
                .limit_sell(step, q_naive.ask_tick, n_ask_sz, OWNER_MM, |b, f| {
                    Self::record_naive_fill(b, nmm_ref, f);
                });
            self.naive_mm.ask_order_id = id;
            let m_now = self.naive_book.mid_price();
            self.naive_mm.mark_to_mid(m_now);
        }

        // 3. Background LP replenishment (outer passive depth around V(t), never penny-jumping)
        let fair_tick = clamp_tick((self.fair_value * INV_TICK + 0.5).floor() as i32);
        let lp_off_b = 5 + (self.rng.next_u32() % 14) as i32;
        let lp_sz_b = 3 + (self.rng.next_u32() % 6) as i32;
        let lp_off_a = 5 + (self.rng.next_u32() % 14) as i32;
        let lp_sz_a = 3 + (self.rng.next_u32() % 6) as i32;

        let raw_bid_t = clamp_tick(fair_tick - lp_off_b);
        let raw_ask_t = clamp_tick(fair_tick + lp_off_a);

        // Main book passive LP insertion (skip if crossed, always rotate ring so stale quotes expire)
        let id_b = if self.book.best_ask_tick().map_or(true, |ba| raw_bid_t < ba) {
            self.book.limit_buy(step, raw_bid_t, lp_sz_b, OWNER_LP, |_, _| {})
        } else {
            -1
        };
        self.push_lp_ring(id_b);

        let id_a = if self.book.best_bid_tick().map_or(true, |bb| raw_ask_t > bb) {
            self.book.limit_sell(step, raw_ask_t, lp_sz_a, OWNER_LP, |_, _| {})
        } else {
            -1
        };
        self.push_lp_ring(id_a);

        // Twin book passive LP insertion
        let nid_b = if self.naive_book.best_ask_tick().map_or(true, |ba| raw_bid_t < ba) {
            self.naive_book.limit_buy(step, raw_bid_t, lp_sz_b, OWNER_LP, |_, _| {})
        } else {
            -1
        };
        self.push_naive_lp_ring(nid_b);

        let nid_a = if self.naive_book.best_bid_tick().map_or(true, |bb| raw_ask_t > bb) {
            self.naive_book.limit_sell(step, raw_ask_t, lp_sz_a, OWNER_LP, |_, _| {})
        } else {
            -1
        };
        self.push_naive_lp_ring(nid_a);

        // 4. Liquidity Takers: Uninformed Noise (Exp(kappa)) + Informed/Toxic Snipers
        let n_takers = 1 + (self.rng.next_u32() % 3) as i32;
        let k_eff = if self.cfg.kappa < 0.5 {
            0.5
        } else {
            self.cfg.kappa
        };

        for _ in 0..n_takers {
            let u_tox = self.rng.next_f64();
            let u_side = self.rng.next_f64();
            let u_exp = self.rng.next_open_f64();
            let qty_noise = 1 + (self.rng.next_u32() % 3) as i32;
            let qty_tox = 2 + (self.rng.next_u32() % 3) as i32;

            // 4a. Dispatch to main book (AS MM)
            if u_tox < self.cfg.toxicity {
                if self.book.best_ask < NUM_LEVELS as i32
                    && self.fair_value > self.book.best_ask_price() + 1e-9
                {
                    let lim_t = clamp_tick((self.fair_value * INV_TICK + 1e-9).floor() as i32);
                    let mm_ref = &mut self.mm;
                    let fills_ref = &mut self.recent_mm_fills;
                    self.book.ioc_buy(step, lim_t, qty_tox, OWNER_TOXIC, |b, f| {
                        Self::record_as_fill(b, mm_ref, fills_ref, f);
                    });
                } else if self.book.best_bid >= 0
                    && self.fair_value < self.book.best_bid_price() - 1e-9
                {
                    let lim_t = clamp_tick((self.fair_value * INV_TICK - 1e-9).ceil() as i32);
                    let mm_ref = &mut self.mm;
                    let fills_ref = &mut self.recent_mm_fills;
                    self.book.ioc_sell(step, lim_t, qty_tox, OWNER_TOXIC, |b, f| {
                        Self::record_as_fill(b, mm_ref, fills_ref, f);
                    });
                }
            } else {
                let dist = -u_exp.ln() / k_eff;
                let ref_mid = self.book.mid_price();
                if u_side < 0.5 {
                    let lim_t = clamp_tick(((ref_mid + dist) * INV_TICK + 0.5).floor() as i32);
                    let mm_ref = &mut self.mm;
                    let fills_ref = &mut self.recent_mm_fills;
                    self.book.ioc_buy(step, lim_t, qty_noise, OWNER_NOISE, |b, f| {
                        Self::record_as_fill(b, mm_ref, fills_ref, f);
                    });
                } else {
                    let lim_t = clamp_tick(((ref_mid - dist) * INV_TICK + 0.5).floor() as i32);
                    let mm_ref = &mut self.mm;
                    let fills_ref = &mut self.recent_mm_fills;
                    self.book.ioc_sell(step, lim_t, qty_noise, OWNER_NOISE, |b, f| {
                        Self::record_as_fill(b, mm_ref, fills_ref, f);
                    });
                }
            }
            let m_after_t = self.book.mid_price();
            self.mm.mark_to_mid(m_after_t);

            // 4b. Dispatch identical taker draw to twin book (Naive MM)
            if u_tox < self.cfg.toxicity {
                if self.naive_book.best_ask < NUM_LEVELS as i32
                    && self.fair_value > self.naive_book.best_ask_price() + 1e-9
                {
                    let lim_t = clamp_tick((self.fair_value * INV_TICK + 1e-9).floor() as i32);
                    let nmm_ref = &mut self.naive_mm;
                    self.naive_book
                        .ioc_buy(step, lim_t, qty_tox, OWNER_TOXIC, |b, f| {
                            Self::record_naive_fill(b, nmm_ref, f);
                        });
                } else if self.naive_book.best_bid >= 0
                    && self.fair_value < self.naive_book.best_bid_price() - 1e-9
                {
                    let lim_t = clamp_tick((self.fair_value * INV_TICK - 1e-9).ceil() as i32);
                    let nmm_ref = &mut self.naive_mm;
                    self.naive_book
                        .ioc_sell(step, lim_t, qty_tox, OWNER_TOXIC, |b, f| {
                            Self::record_naive_fill(b, nmm_ref, f);
                        });
                }
            } else {
                let dist = -u_exp.ln() / k_eff;
                let ref_mid = self.naive_book.mid_price();
                if u_side < 0.5 {
                    let lim_t = clamp_tick(((ref_mid + dist) * INV_TICK + 0.5).floor() as i32);
                    let nmm_ref = &mut self.naive_mm;
                    self.naive_book
                        .ioc_buy(step, lim_t, qty_noise, OWNER_NOISE, |b, f| {
                            Self::record_naive_fill(b, nmm_ref, f);
                        });
                } else {
                    let lim_t = clamp_tick(((ref_mid - dist) * INV_TICK + 0.5).floor() as i32);
                    let nmm_ref = &mut self.naive_mm;
                    self.naive_book
                        .ioc_sell(step, lim_t, qty_noise, OWNER_NOISE, |b, f| {
                            Self::record_naive_fill(b, nmm_ref, f);
                        });
                }
            }
            let mn_after_t = self.naive_book.mid_price();
            self.naive_mm.mark_to_mid(mn_after_t);
        }

        // 5. Final end-of-step mark-to-mid
        let m_end = self.book.mid_price();
        self.mm.mark_to_mid(m_end);
        let mn_end = self.naive_book.mid_price();
        self.naive_mm.mark_to_mid(mn_end);
    }

    /// Injects an acute flash-crash liquidity sweep on both books.
    pub fn inject_flash_crash(&mut self) {
        let step = self.step_count;
        self.fair_value = clamp_f64(self.fair_value - 1.50, 55.0, 145.0);

        {
            let mm_ref = &mut self.mm;
            let fills_ref = &mut self.recent_mm_fills;
            self.book.market_sell(step, 55, OWNER_TOXIC, |b, f| {
                Self::record_as_fill(b, mm_ref, fills_ref, f);
            });
        }
        let m_end = self.book.mid_price();
        self.mm.mark_to_mid(m_end);

        {
            let nmm_ref = &mut self.naive_mm;
            self.naive_book.market_sell(step, 55, OWNER_TOXIC, |b, f| {
                Self::record_naive_fill(b, nmm_ref, f);
            });
        }
        let mn_end = self.naive_book.mid_price();
        self.naive_mm.mark_to_mid(mn_end);

        // Immediately seed deep distressed bids below new fair value so book recovers naturally
        let f_tick = clamp_tick((self.fair_value * INV_TICK + 0.5).floor() as i32);
        for offset in 3..=10 {
            let bt = clamp_tick(f_tick - offset);
            let at = clamp_tick(f_tick + offset);
            let id_b = self.book.limit_buy(step, bt, 5, OWNER_LP, |_, _| {});
            self.push_lp_ring(id_b);
            let id_a = self.book.limit_sell(step, at, 5, OWNER_LP, |_, _| {});
            self.push_lp_ring(id_a);

            let nid_b = self.naive_book.limit_buy(step, bt, 5, OWNER_LP, |_, _| {});
            self.push_naive_lp_ring(nid_b);
            let nid_a = self.naive_book.limit_sell(step, at, 5, OWNER_LP, |_, _| {});
            self.push_naive_lp_ring(nid_a);
        }
        let m2 = self.book.mid_price();
        self.mm.mark_to_mid(m2);
        let mn2 = self.naive_book.mid_price();
        self.naive_mm.mark_to_mid(mn2);
    }

    pub fn run_steps(&mut self, n: usize) {
        for _ in 0..n {
            self.step();
        }
    }
}

/// Pure LOB throughput benchmark: executes `num_events` mixed Limit, Cancel, IOC, and Market events.
pub fn run_lob_benchmark(num_events: usize) -> (u64, f64, i32) {
    let mut book = OrderBook::new(100.0);
    let mut rng = Mulberry32::new(20261220);
    let mut ring = [-1i32; 512];
    let mut head = 0usize;

    // Seed initial ladder
    for off in 1..=25 {
        let b = book.limit_buy(0, 10000 - off, 10, OWNER_LP, |_, _| {});
        ring[head] = b;
        head = (head + 1) & 511;
        let a = book.limit_sell(0, 10000 + off, 10, OWNER_LP, |_, _| {});
        ring[head] = a;
        head = (head + 1) & 511;
    }

    let mut center: i32 = 10000;
    for i in 0..num_events {
        let r = rng.next_u32();
        let op = r & 7;
        if (r & 31) == 0 {
            center = clamp_tick(center + if (r & 32) == 0 { 1 } else { -1 });
        }
        let qty = 1 + ((r >> 6) & 7) as i32;
        let off = ((r >> 9) & 15) as i32;

        if op < 3 {
            // Limit Buy
            let id = book.limit_buy(i as i32, center - off + 2, qty, OWNER_LP, |_, _| {});
            if id > 0 {
                let old = ring[head];
                if old > 0 {
                    book.cancel(old);
                }
                ring[head] = id;
                head = (head + 1) & 511;
            }
        } else if op < 6 {
            // Limit Sell
            let id = book.limit_sell(i as i32, center + off - 2, qty, OWNER_LP, |_, _| {});
            if id > 0 {
                let old = ring[head];
                if old > 0 {
                    book.cancel(old);
                }
                ring[head] = id;
                head = (head + 1) & 511;
            }
        } else if op == 6 {
            // Cancel random older slot
            let idx = ((r >> 13) & 511) as usize;
            let oid = ring[idx];
            if oid > 0 {
                book.cancel(oid);
                ring[idx] = -1;
            }
        } else {
            // IOC / Market sweep
            if (r & 64) == 0 {
                book.ioc_buy(i as i32, center + 4, qty, OWNER_NOISE, |_, _| {});
            } else {
                book.ioc_sell(i as i32, center - 4, qty, OWNER_NOISE, |_, _| {});
            }
        }
    }

    let final_mid = book.mid_price();
    (book.total_fills, final_mid, book.active_orders)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_fifo_price_time_priority_and_partial_fill() {
        let mut book = OrderBook::new(100.0);
        let a1 = book.limit_sell(1, 10005, 5, OWNER_LP, |_, _| {});
        let a2 = book.limit_sell(2, 10005, 7, OWNER_MM, |_, _| {});
        let a3 = book.limit_sell(3, 10006, 4, OWNER_LP, |_, _| {});
        assert!(a1 > 0 && a2 > 0 && a3 > 0);
        assert_eq!(book.best_ask_tick(), Some(10005));
        assert_eq!(book.ask_vol[(10005 - BASE_TICK) as usize], 12);
        assert_eq!(book.ask_mm_vol[(10005 - BASE_TICK) as usize], 7);

        let mut fills = Vec::new();
        // Buy 8 at limit 10005: must fill ALL 5 of a1 first (FIFO), then 3 of a2!
        let rem = book.limit_buy(4, 10005, 8, OWNER_NOISE, |_, f| fills.push(f));
        assert_eq!(rem, -1); // fully filled
        assert_eq!(fills.len(), 2);
        assert_eq!(fills[0].resting_order_id, a1);
        assert_eq!(fills[0].qty, 5);
        assert_eq!(fills[0].price_tick, 10005);
        assert_eq!(fills[1].resting_order_id, a2);
        assert_eq!(fills[1].qty, 3);
        assert_eq!(fills[1].price_tick, 10005);

        // Remaining 4 of a2 stays on book
        assert_eq!(book.ask_vol[(10005 - BASE_TICK) as usize], 4);
        assert_eq!(book.ask_mm_vol[(10005 - BASE_TICK) as usize], 4);
        assert_eq!(book.best_ask_tick(), Some(10005));
        assert!(!book.cancel(a1)); // already filled
        assert!(book.cancel(a2)); // remaining 4 canceled
        assert_eq!(book.ask_vol[(10005 - BASE_TICK) as usize], 0);
        assert_eq!(book.ask_mm_vol[(10005 - BASE_TICK) as usize], 0);
        assert_eq!(book.best_ask_tick(), Some(10006));
    }

    #[test]
    fn test_full_sweep_cancel_and_crossed_book_invariant() {
        let mut book = OrderBook::new(100.0);
        let b1 = book.limit_buy(1, 9998, 3, OWNER_LP, |_, _| {});
        let b2 = book.limit_buy(1, 9999, 4, OWNER_LP, |_, _| {});
        let b3 = book.limit_buy(1, 9999, 6, OWNER_LP, |_, _| {});
        assert!(book.cancel(b2)); // cancel head of 9999
        assert!(!book.cancel(b2)); // double cancel returns false
        assert_eq!(book.bid_vol[(9999 - BASE_TICK) as usize], 6);

        // Aggressive LimitSell at 9997 qty 12 crosses 9999 (6) + 9998 (3) and rests 3 at 9997!
        let mut fills = Vec::new();
        let rest_id = book.limit_sell(2, 9997, 12, OWNER_MM, |_, f| fills.push(f));
        assert!(rest_id > 0);
        assert_eq!(fills.len(), 2);
        assert_eq!(fills[0].price_tick, 9999);
        assert_eq!(fills[0].qty, 6);
        assert_eq!(fills[0].resting_order_id, b3);
        assert_eq!(fills[1].price_tick, 9998);
        assert_eq!(fills[1].qty, 3);
        assert_eq!(fills[1].resting_order_id, b1);

        assert_eq!(book.best_bid_tick(), None);
        assert_eq!(book.best_ask_tick(), Some(9997));
        assert_eq!(book.ask_vol[(9997 - BASE_TICK) as usize], 3);

        // IOC buy at 9997 for qty 10 fills 3 and discards 7 (never rests!)
        let mut ioc_fills = Vec::new();
        book.ioc_buy(3, 9997, 10, OWNER_NOISE, |_, f| ioc_fills.push(f));
        assert_eq!(ioc_fills.len(), 1);
        assert_eq!(ioc_fills[0].qty, 3);
        assert_eq!(book.best_bid_tick(), None);
        assert_eq!(book.best_ask_tick(), None);
        assert_eq!(book.active_orders, 0);
    }

    #[test]
    fn test_micro_price_and_obi() {
        let mut book = OrderBook::new(100.0);
        book.limit_buy(0, 9999, 30, OWNER_LP, |_, _| {}); // P_b = 99.99, V_b = 30
        book.limit_sell(0, 10001, 10, OWNER_LP, |_, _| {}); // P_a = 100.01, V_a = 10
        assert!((book.mid_price() - 100.00).abs() < 1e-12);
        // micro = (30*100.01 + 10*99.99) / 40 = 100.005
        assert!((book.micro_price() - 100.005).abs() < 1e-12);
        // obi = (30 - 10) / 40 = 0.5
        assert!((book.obi() - 0.5).abs() < 1e-12);
        assert!((book.spread_bps() - 2.0).abs() < 1e-9);
    }

    #[test]
    fn test_avellaneda_stoikov_skew_and_spread() {
        let q0 = compute_as_quote(100.0, 0, 0.8, 0.15, 25.0, 1.0);
        let q_long = compute_as_quote(100.0, 5, 0.8, 0.15, 25.0, 1.0);
        let q_short = compute_as_quote(100.0, -5, 0.8, 0.15, 25.0, 1.0);

        assert!((q0.reservation_price - 100.0).abs() < 1e-12);
        assert!(q_long.reservation_price < 100.0);
        assert!(q_short.reservation_price > 100.0);
        assert!((q_long.reservation_price - (100.0 - 5.0 * 0.15 * 0.64)).abs() < 1e-12);
        assert!(q_long.bid_tick < q0.bid_tick);
        assert!(q_short.ask_tick > q0.ask_tick);
        assert!(q0.bid_tick < q0.ask_tick);

        // Higher volatility widens optimal spread; higher kappa tightens spread
        let q_high_vol = compute_as_quote(100.0, 0, 1.6, 0.15, 25.0, 1.0);
        let q_high_kappa = compute_as_quote(100.0, 0, 0.8, 0.15, 60.0, 1.0);
        assert!(q_high_vol.optimal_spread > q0.optimal_spread);
        assert!(q_high_kappa.optimal_spread < q0.optimal_spread);
    }

    #[test]
    fn test_pnl_conservation_and_inventory_cap_and_book_invariant() {
        let regimes = [
            SimConfig { seed: 42, sigma: 0.65, gamma: 0.15, kappa: 30.0, toxicity: 0.10, q_max: 15 },
            SimConfig { seed: 101, sigma: 0.95, gamma: 0.12, kappa: 28.0, toxicity: 0.65, q_max: 15 },
            SimConfig { seed: 777, sigma: 1.20, gamma: 0.45, kappa: 25.0, toxicity: 0.30, q_max: 12 },
        ];

        for cfg in regimes {
            let mut sim = LobSimulator::new(cfg);
            for s in 0..2000 {
                sim.step();
                if s == 1000 {
                    sim.inject_flash_crash();
                }
                // Strict crossed-book invariant
                if let (Some(bb), Some(ba)) = (sim.book.best_bid_tick(), sim.book.best_ask_tick()) {
                    assert!(bb < ba, "Crossed book detected: bid {} >= ask {}", bb, ba);
                }
                // Hard inventory cap invariant
                assert!(
                    sim.mm.q.abs() <= cfg.q_max,
                    "Inventory cap breached: |{}| > {}",
                    sim.mm.q,
                    cfg.q_max
                );
                // Exact P&L attribution reconciliation (< 1e-9!)
                let mid = sim.book.mid_price();
                let mtm = sim.mm.total_equity(mid);
                let attr = sim.mm.attributed_equity();
                assert!(
                    (mtm - attr).abs() < 1e-9,
                    "P&L mismatch at step {}: mtm={} attr={} diff={}",
                    s,
                    mtm,
                    attr,
                    (mtm - attr).abs()
                );
                let nmid = sim.naive_book.mid_price();
                let nmtm = sim.naive_mm.total_equity(nmid);
                let nattr = sim.naive_mm.attributed_equity();
                assert!((nmtm - nattr).abs() < 1e-9);
            }
            assert!(sim.mm.fill_count > 10, "Expected realistic MM fills");
        }
    }

    #[test]
    fn test_adverse_selection_increases_with_toxicity() {
        let mut calm = LobSimulator::new(SimConfig {
            seed: 2026,
            sigma: 0.90,
            gamma: 0.12,
            kappa: 28.0,
            toxicity: 0.0,
            q_max: 20,
        });
        calm.run_steps(2000);

        let mut toxic = LobSimulator::new(SimConfig {
            seed: 2026,
            sigma: 0.90,
            gamma: 0.12,
            kappa: 28.0,
            toxicity: 0.65,
            q_max: 20,
        });
        toxic.run_steps(2000);

        assert!(
            toxic.mm.adverse_selection > calm.mm.adverse_selection,
            "Expected toxic adverse selection ({}) > calm ({})",
            toxic.mm.adverse_selection,
            calm.mm.adverse_selection
        );
    }
}
