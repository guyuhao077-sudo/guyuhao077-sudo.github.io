/*
 * Zero-Dependency C11 WebAssembly Price-Time Priority Limit Order Book (SoA)
 * Bit-identical deterministic mirror of rust_lob/src/lib.rs and lob_simulator.html.
 *
 * Build:
 *   /opt/homebrew/opt/llvm/bin/clang --target=wasm32 -O3 -nostdlib \
 *     -Wl,--no-entry -Wl,--export-all \
 *     -o 14-lob-market-maker/lob_wasm.wasm 14-lob-market-maker/lob_wasm.c
 */

#include <stdint.h>
#include <stddef.h>

#define BASE_TICK   5000
#define NUM_LEVELS  10000
#define MAX_TICK    (BASE_TICK + NUM_LEVELS - 1)
#define CAP         16384
#define CAP_MASK    (CAP - 1)
#define FILL_CAP    131072
#define RING_SIZE   512
#define RING_MASK   (RING_SIZE - 1)

#define SIDE_BUY    0
#define SIDE_SELL   1

#define REGIME_CALM     0u
#define REGIME_BALANCED 1u
#define REGIME_TOXIC    2u

#define QLOB_MAGIC  0x424F4C51u /* 'QLOB' little-endian: 51 4C 4F 42 */
#define QLYT_MAGIC  0x54594C51u /* 'QLYT' little-endian */

/* Minimal freestanding builtins in case clang -O3 lowers loops to memset/memcpy */
void *memset(void *dst, int val, size_t n) {
    uint8_t *p = (uint8_t *)dst;
    uint8_t v = (uint8_t)val;
    for (size_t i = 0; i < n; i++) {
        p[i] = v;
    }
    return dst;
}

void *memcpy(void *dst, const void *src, size_t n) {
    uint8_t *d = (uint8_t *)dst;
    const uint8_t *s = (const uint8_t *)src;
    for (size_t i = 0; i < n; i++) {
        d[i] = s[i];
    }
    return dst;
}

/* Canonical integer-only little-endian fill record (20 bytes, zero floats) */
typedef struct {
    uint32_t fill_seq;
    uint32_t order_id;
    uint8_t  side;
    uint8_t  pad[3];
    int32_t  price_ticks;
    uint32_t qty;
} QsFillRecord;

_Static_assert(sizeof(QsFillRecord) == 20, "QsFillRecord must be 20 bytes");
_Static_assert(offsetof(QsFillRecord, fill_seq) == 0, "fill_seq offset");
_Static_assert(offsetof(QsFillRecord, order_id) == 4, "order_id offset");
_Static_assert(offsetof(QsFillRecord, side) == 8, "side offset");
_Static_assert(offsetof(QsFillRecord, pad) == 9, "pad offset");
_Static_assert(offsetof(QsFillRecord, price_ticks) == 12, "price_ticks offset");
_Static_assert(offsetof(QsFillRecord, qty) == 16, "qty offset");

/* Header region (64 bytes) */
typedef struct {
    uint32_t magic;
    uint32_t version;
    uint32_t seed;
    uint32_t regime_id;
    uint32_t num_events;
    uint32_t steps_done;
    uint32_t total_fills;
    uint32_t fill_cap;
    int32_t  active_orders;
    int32_t  best_bid_tick;
    int32_t  best_ask_tick;
    int32_t  center_tick;
    int32_t  base_tick;
    int32_t  num_levels;
    int32_t  cap;
    uint32_t tape_overflow;
} QsHeader;

_Static_assert(sizeof(QsHeader) == 64, "QsHeader must be 64 bytes");

typedef struct {
    int32_t bid_head[NUM_LEVELS];
    int32_t bid_tail[NUM_LEVELS];
    int32_t bid_vol[NUM_LEVELS];
} QsBidLevels;

typedef struct {
    int32_t ask_head[NUM_LEVELS];
    int32_t ask_tail[NUM_LEVELS];
    int32_t ask_vol[NUM_LEVELS];
} QsAskLevels;

typedef struct {
    int32_t ord_id[CAP];
    int32_t ord_gen[CAP];
    int32_t ord_side[CAP];
    int32_t ord_lvl[CAP];
    int32_t ord_qty[CAP];
    int32_t ord_prev[CAP];
    int32_t ord_next[CAP];
    int32_t ord_active[CAP];
    int32_t free_stack[CAP];
} QsOrderPool;

/* Contiguous 5-region SoA Arena in WASM linear memory */
typedef struct {
    QsHeader     hdr;
    QsBidLevels  bids;
    QsAskLevels  asks;
    QsOrderPool  pool;
    QsFillRecord tape[FILL_CAP];
} QsArena;

static QsArena g_arena;

/* Runtime scratch state outside the 5 inspected arena regions */
static int32_t  g_ring[RING_SIZE];
static uint32_t g_ring_head = 0;
static uint32_t g_rng_state = 0;
static uint32_t g_free_top = 0;
static int32_t  g_best_bid = -1;
static int32_t  g_best_ask = NUM_LEVELS;
static int32_t  g_toxic_dir = 1;

/* Self-describing layout metadata returned by qs_layout() */
typedef struct {
    uint32_t region_id;    /* 0=Header, 1=Bid Levels, 2=Ask Levels, 3=Order Pool, 4=Fill Tape */
    uint32_t byte_offset;
    uint32_t byte_size;
    uint32_t elem_count;
    uint32_t stride;
} QsRegionDesc;

typedef struct {
    uint32_t region_id;
    uint32_t field_id;
    uint32_t byte_offset;
    uint32_t elem_size;
    uint32_t type_code;    /* 0=u32, 1=i32, 2=u8, 3=pad3, 4=magic4, 5=ticks_i32 */
    uint32_t count;
    uint32_t stride;
} QsFieldDesc;

typedef struct {
    uint32_t magic;
    uint32_t version;
    uint32_t arena_offset;
    uint32_t arena_size;
    uint32_t num_regions;
    uint32_t regions_offset;
    uint32_t region_stride;
    uint32_t num_fields;
    uint32_t fields_offset;
    uint32_t field_stride;
} QsLayoutHeader;

#define NUM_REGIONS 5
#define NUM_FIELDS  37

static QsRegionDesc   g_regions[NUM_REGIONS];
static QsFieldDesc    g_fields[NUM_FIELDS];
static QsLayoutHeader g_layout_hdr;
static uint32_t       g_layout_ready = 0;

static void init_layout_table(void) {
    if (g_layout_ready) return;
    uint32_t base = (uint32_t)(uintptr_t)&g_arena;

    g_regions[0] = (QsRegionDesc){ 0u, base + (uint32_t)offsetof(QsArena, hdr),  (uint32_t)sizeof(QsHeader),    16u,                  4u };
    g_regions[1] = (QsRegionDesc){ 1u, base + (uint32_t)offsetof(QsArena, bids), (uint32_t)sizeof(QsBidLevels), (uint32_t)NUM_LEVELS, 4u };
    g_regions[2] = (QsRegionDesc){ 2u, base + (uint32_t)offsetof(QsArena, asks), (uint32_t)sizeof(QsAskLevels), (uint32_t)NUM_LEVELS, 4u };
    g_regions[3] = (QsRegionDesc){ 3u, base + (uint32_t)offsetof(QsArena, pool), (uint32_t)sizeof(QsOrderPool), (uint32_t)CAP,        4u };
    g_regions[4] = (QsRegionDesc){ 4u, base + (uint32_t)offsetof(QsArena, tape), (uint32_t)sizeof(g_arena.tape),(uint32_t)FILL_CAP,   (uint32_t)sizeof(QsFillRecord) };

    uint32_t f = 0;
    uint32_t h_off = base + (uint32_t)offsetof(QsArena, hdr);
    g_fields[f++] = (QsFieldDesc){ 0u,  0u, h_off + (uint32_t)offsetof(QsHeader, magic),         4u, 4u, 1u, 4u };
    g_fields[f++] = (QsFieldDesc){ 0u,  1u, h_off + (uint32_t)offsetof(QsHeader, version),       4u, 0u, 1u, 4u };
    g_fields[f++] = (QsFieldDesc){ 0u,  2u, h_off + (uint32_t)offsetof(QsHeader, seed),          4u, 0u, 1u, 4u };
    g_fields[f++] = (QsFieldDesc){ 0u,  3u, h_off + (uint32_t)offsetof(QsHeader, regime_id),     4u, 0u, 1u, 4u };
    g_fields[f++] = (QsFieldDesc){ 0u,  4u, h_off + (uint32_t)offsetof(QsHeader, num_events),    4u, 0u, 1u, 4u };
    g_fields[f++] = (QsFieldDesc){ 0u,  5u, h_off + (uint32_t)offsetof(QsHeader, steps_done),    4u, 0u, 1u, 4u };
    g_fields[f++] = (QsFieldDesc){ 0u,  6u, h_off + (uint32_t)offsetof(QsHeader, total_fills),   4u, 0u, 1u, 4u };
    g_fields[f++] = (QsFieldDesc){ 0u,  7u, h_off + (uint32_t)offsetof(QsHeader, fill_cap),      4u, 0u, 1u, 4u };
    g_fields[f++] = (QsFieldDesc){ 0u,  8u, h_off + (uint32_t)offsetof(QsHeader, active_orders), 4u, 1u, 1u, 4u };
    g_fields[f++] = (QsFieldDesc){ 0u,  9u, h_off + (uint32_t)offsetof(QsHeader, best_bid_tick), 4u, 5u, 1u, 4u };
    g_fields[f++] = (QsFieldDesc){ 0u, 10u, h_off + (uint32_t)offsetof(QsHeader, best_ask_tick), 4u, 5u, 1u, 4u };
    g_fields[f++] = (QsFieldDesc){ 0u, 11u, h_off + (uint32_t)offsetof(QsHeader, center_tick),   4u, 5u, 1u, 4u };
    g_fields[f++] = (QsFieldDesc){ 0u, 12u, h_off + (uint32_t)offsetof(QsHeader, base_tick),     4u, 5u, 1u, 4u };
    g_fields[f++] = (QsFieldDesc){ 0u, 13u, h_off + (uint32_t)offsetof(QsHeader, num_levels),    4u, 1u, 1u, 4u };
    g_fields[f++] = (QsFieldDesc){ 0u, 14u, h_off + (uint32_t)offsetof(QsHeader, cap),           4u, 1u, 1u, 4u };
    g_fields[f++] = (QsFieldDesc){ 0u, 15u, h_off + (uint32_t)offsetof(QsHeader, tape_overflow), 4u, 0u, 1u, 4u };

    uint32_t b_off = base + (uint32_t)offsetof(QsArena, bids);
    g_fields[f++] = (QsFieldDesc){ 1u, 16u, b_off + (uint32_t)offsetof(QsBidLevels, bid_head), 4u, 1u, (uint32_t)NUM_LEVELS, 4u };
    g_fields[f++] = (QsFieldDesc){ 1u, 17u, b_off + (uint32_t)offsetof(QsBidLevels, bid_tail), 4u, 1u, (uint32_t)NUM_LEVELS, 4u };
    g_fields[f++] = (QsFieldDesc){ 1u, 18u, b_off + (uint32_t)offsetof(QsBidLevels, bid_vol),  4u, 1u, (uint32_t)NUM_LEVELS, 4u };

    uint32_t a_off = base + (uint32_t)offsetof(QsArena, asks);
    g_fields[f++] = (QsFieldDesc){ 2u, 19u, a_off + (uint32_t)offsetof(QsAskLevels, ask_head), 4u, 1u, (uint32_t)NUM_LEVELS, 4u };
    g_fields[f++] = (QsFieldDesc){ 2u, 20u, a_off + (uint32_t)offsetof(QsAskLevels, ask_tail), 4u, 1u, (uint32_t)NUM_LEVELS, 4u };
    g_fields[f++] = (QsFieldDesc){ 2u, 21u, a_off + (uint32_t)offsetof(QsAskLevels, ask_vol),  4u, 1u, (uint32_t)NUM_LEVELS, 4u };

    uint32_t p_off = base + (uint32_t)offsetof(QsArena, pool);
    g_fields[f++] = (QsFieldDesc){ 3u, 22u, p_off + (uint32_t)offsetof(QsOrderPool, ord_id),     4u, 1u, (uint32_t)CAP, 4u };
    g_fields[f++] = (QsFieldDesc){ 3u, 23u, p_off + (uint32_t)offsetof(QsOrderPool, ord_gen),    4u, 1u, (uint32_t)CAP, 4u };
    g_fields[f++] = (QsFieldDesc){ 3u, 24u, p_off + (uint32_t)offsetof(QsOrderPool, ord_side),   4u, 1u, (uint32_t)CAP, 4u };
    g_fields[f++] = (QsFieldDesc){ 3u, 25u, p_off + (uint32_t)offsetof(QsOrderPool, ord_lvl),    4u, 1u, (uint32_t)CAP, 4u };
    g_fields[f++] = (QsFieldDesc){ 3u, 26u, p_off + (uint32_t)offsetof(QsOrderPool, ord_qty),    4u, 1u, (uint32_t)CAP, 4u };
    g_fields[f++] = (QsFieldDesc){ 3u, 27u, p_off + (uint32_t)offsetof(QsOrderPool, ord_prev),   4u, 1u, (uint32_t)CAP, 4u };
    g_fields[f++] = (QsFieldDesc){ 3u, 28u, p_off + (uint32_t)offsetof(QsOrderPool, ord_next),   4u, 1u, (uint32_t)CAP, 4u };
    g_fields[f++] = (QsFieldDesc){ 3u, 29u, p_off + (uint32_t)offsetof(QsOrderPool, ord_active), 4u, 1u, (uint32_t)CAP, 4u };
    g_fields[f++] = (QsFieldDesc){ 3u, 30u, p_off + (uint32_t)offsetof(QsOrderPool, free_stack), 4u, 1u, (uint32_t)CAP, 4u };

    uint32_t t_off = base + (uint32_t)offsetof(QsArena, tape);
    uint32_t t_str = (uint32_t)sizeof(QsFillRecord);
    g_fields[f++] = (QsFieldDesc){ 4u, 31u, t_off + (uint32_t)offsetof(QsFillRecord, fill_seq),    4u, 0u, (uint32_t)FILL_CAP, t_str };
    g_fields[f++] = (QsFieldDesc){ 4u, 32u, t_off + (uint32_t)offsetof(QsFillRecord, order_id),    4u, 0u, (uint32_t)FILL_CAP, t_str };
    g_fields[f++] = (QsFieldDesc){ 4u, 33u, t_off + (uint32_t)offsetof(QsFillRecord, side),        1u, 2u, (uint32_t)FILL_CAP, t_str };
    g_fields[f++] = (QsFieldDesc){ 4u, 34u, t_off + (uint32_t)offsetof(QsFillRecord, pad),         3u, 3u, (uint32_t)FILL_CAP, t_str };
    g_fields[f++] = (QsFieldDesc){ 4u, 35u, t_off + (uint32_t)offsetof(QsFillRecord, price_ticks), 4u, 5u, (uint32_t)FILL_CAP, t_str };
    g_fields[f++] = (QsFieldDesc){ 4u, 36u, t_off + (uint32_t)offsetof(QsFillRecord, qty),         4u, 0u, (uint32_t)FILL_CAP, t_str };

    g_layout_hdr.magic          = QLYT_MAGIC;
    g_layout_hdr.version        = 1u;
    g_layout_hdr.arena_offset   = base;
    g_layout_hdr.arena_size     = (uint32_t)sizeof(QsArena);
    g_layout_hdr.num_regions    = NUM_REGIONS;
    g_layout_hdr.regions_offset = (uint32_t)(uintptr_t)&g_regions[0];
    g_layout_hdr.region_stride  = (uint32_t)sizeof(QsRegionDesc);
    g_layout_hdr.num_fields     = f;
    g_layout_hdr.fields_offset  = (uint32_t)(uintptr_t)&g_fields[0];
    g_layout_hdr.field_stride   = (uint32_t)sizeof(QsFieldDesc);

    g_layout_ready = 1u;
}

uint32_t qs_layout(void) {
    init_layout_table();
    return (uint32_t)(uintptr_t)&g_layout_hdr;
}

static inline int32_t clamp_tick(int32_t t) {
    if (t < BASE_TICK) return BASE_TICK;
    if (t > MAX_TICK) return MAX_TICK;
    return t;
}

static inline uint32_t rng_next_u32(void) {
    g_rng_state += 0x6D2B79F5u;
    uint32_t t = g_rng_state;
    t = (t ^ (t >> 15)) * (t | 1u);
    t ^= t + ((t ^ (t >> 7)) * (t | 61u));
    return t ^ (t >> 14);
}

static inline int32_t alloc_slot(void) {
    if (g_free_top == 0u) return -1;
    g_free_top -= 1u;
    return g_arena.pool.free_stack[g_free_top];
}

static inline void free_slot(int32_t slot) {
    g_arena.pool.ord_active[slot] = 0;
    g_arena.pool.ord_prev[slot] = -1;
    g_arena.pool.ord_next[slot] = -1;
    g_arena.pool.ord_qty[slot] = 0;
    int32_t g = g_arena.pool.ord_gen[slot] + 1;
    g_arena.pool.ord_gen[slot] = (g > 130000) ? 1 : g;
    g_arena.pool.free_stack[g_free_top] = slot;
    g_free_top += 1u;
    g_arena.hdr.active_orders -= 1;
}

static inline void advance_best_bid(void) {
    int32_t idx = g_best_bid;
    while (idx >= 0 && g_arena.bids.bid_head[idx] == -1) {
        idx -= 1;
    }
    g_best_bid = idx;
}

static inline void advance_best_ask(void) {
    int32_t idx = g_best_ask;
    while (idx < NUM_LEVELS && g_arena.asks.ask_head[idx] == -1) {
        idx += 1;
    }
    g_best_ask = idx;
}

static inline void emit_fill(uint32_t rest_id, uint8_t taker_side, int32_t price_ticks, uint32_t fill_qty) {
    uint32_t seq = g_arena.hdr.total_fills;
    if (seq < (uint32_t)FILL_CAP) {
        QsFillRecord *rec = &g_arena.tape[seq];
        rec->fill_seq    = seq;
        rec->order_id    = rest_id;
        rec->side        = taker_side;
        rec->pad[0]      = 0u;
        rec->pad[1]      = 0u;
        rec->pad[2]      = 0u;
        rec->price_ticks = price_ticks;
        rec->qty         = fill_qty;
    } else {
        g_arena.hdr.tape_overflow = 1u;
    }
    g_arena.hdr.total_fills = seq + 1u;
}

static inline int32_t insert_resting(int32_t side, int32_t lvl, int32_t qty) {
    int32_t slot = alloc_slot();
    if (slot < 0) return -1;
    int32_t id = g_arena.pool.ord_gen[slot] * CAP + slot;
    g_arena.pool.ord_id[slot] = id;
    g_arena.pool.ord_side[slot] = side;
    g_arena.pool.ord_lvl[slot] = lvl;
    g_arena.pool.ord_qty[slot] = qty;
    g_arena.pool.ord_active[slot] = 1;
    g_arena.pool.ord_next[slot] = -1;
    g_arena.hdr.active_orders += 1;

    if (side == SIDE_BUY) {
        int32_t tail = g_arena.bids.bid_tail[lvl];
        if (tail == -1) {
            g_arena.bids.bid_head[lvl] = slot;
            g_arena.bids.bid_tail[lvl] = slot;
            g_arena.pool.ord_prev[slot] = -1;
        } else {
            g_arena.pool.ord_next[tail] = slot;
            g_arena.pool.ord_prev[slot] = tail;
            g_arena.bids.bid_tail[lvl] = slot;
        }
        g_arena.bids.bid_vol[lvl] += qty;
        if (lvl > g_best_bid) g_best_bid = lvl;
    } else {
        int32_t tail = g_arena.asks.ask_tail[lvl];
        if (tail == -1) {
            g_arena.asks.ask_head[lvl] = slot;
            g_arena.asks.ask_tail[lvl] = slot;
            g_arena.pool.ord_prev[slot] = -1;
        } else {
            g_arena.pool.ord_next[tail] = slot;
            g_arena.pool.ord_prev[slot] = tail;
            g_arena.asks.ask_tail[lvl] = slot;
        }
        g_arena.asks.ask_vol[lvl] += qty;
        if (lvl < g_best_ask) g_best_ask = lvl;
    }
    return id;
}

static inline int32_t lob_cancel(int32_t order_id) {
    if (order_id <= 0) return 0;
    int32_t slot = order_id & CAP_MASK;
    if (g_arena.pool.ord_active[slot] == 0 || g_arena.pool.ord_id[slot] != order_id) {
        return 0;
    }
    int32_t side = g_arena.pool.ord_side[slot];
    int32_t lvl  = g_arena.pool.ord_lvl[slot];
    int32_t qty  = g_arena.pool.ord_qty[slot];
    int32_t prev = g_arena.pool.ord_prev[slot];
    int32_t next = g_arena.pool.ord_next[slot];

    if (side == SIDE_BUY) {
        if (prev == -1) g_arena.bids.bid_head[lvl] = next;
        else g_arena.pool.ord_next[prev] = next;
        if (next == -1) g_arena.bids.bid_tail[lvl] = prev;
        else g_arena.pool.ord_prev[next] = prev;
        g_arena.bids.bid_vol[lvl] -= qty;
        free_slot(slot);
        if (g_arena.bids.bid_head[lvl] == -1 && lvl == g_best_bid) {
            advance_best_bid();
        }
    } else {
        if (prev == -1) g_arena.asks.ask_head[lvl] = next;
        else g_arena.pool.ord_next[prev] = next;
        if (next == -1) g_arena.asks.ask_tail[lvl] = prev;
        else g_arena.pool.ord_prev[next] = prev;
        g_arena.asks.ask_vol[lvl] -= qty;
        free_slot(slot);
        if (g_arena.asks.ask_head[lvl] == -1 && lvl == g_best_ask) {
            advance_best_ask();
        }
    }
    return 1;
}

static inline int32_t submit_order(int32_t side, int32_t limit_tick, int32_t qty, int32_t rest_remainder) {
    if (qty <= 0) return -1;
    if (side == SIDE_BUY) {
        int32_t lim_lvl;
        if (rest_remainder) lim_lvl = clamp_tick(limit_tick) - BASE_TICK;
        else if (limit_tick > MAX_TICK) lim_lvl = NUM_LEVELS - 1;
        else if (limit_tick < BASE_TICK) lim_lvl = -1;
        else lim_lvl = limit_tick - BASE_TICK;

        while (qty > 0 && g_best_ask < NUM_LEVELS && g_best_ask <= lim_lvl) {
            int32_t lvl = g_best_ask;
            int32_t h = g_arena.asks.ask_head[lvl];
            if (h == -1) {
                advance_best_ask();
                continue;
            }
            int32_t rest_qty = g_arena.pool.ord_qty[h];
            int32_t fill_qty = (qty < rest_qty) ? qty : rest_qty;
            uint32_t rest_id = (uint32_t)g_arena.pool.ord_id[h];

            emit_fill(rest_id, (uint8_t)SIDE_BUY, BASE_TICK + lvl, (uint32_t)fill_qty);

            qty -= fill_qty;
            g_arena.pool.ord_qty[h] -= fill_qty;
            g_arena.asks.ask_vol[lvl] -= fill_qty;

            if (g_arena.pool.ord_qty[h] == 0) {
                int32_t next = g_arena.pool.ord_next[h];
                g_arena.asks.ask_head[lvl] = next;
                if (next == -1) g_arena.asks.ask_tail[lvl] = -1;
                else g_arena.pool.ord_prev[next] = -1;
                free_slot(h);
                if (g_arena.asks.ask_head[lvl] == -1) {
                    advance_best_ask();
                }
            }
        }
        return (qty > 0 && rest_remainder) ? insert_resting(SIDE_BUY, lim_lvl, qty) : -1;
    } else {
        int32_t lim_lvl;
        if (rest_remainder) lim_lvl = clamp_tick(limit_tick) - BASE_TICK;
        else if (limit_tick < BASE_TICK) lim_lvl = 0;
        else if (limit_tick > MAX_TICK) lim_lvl = NUM_LEVELS;
        else lim_lvl = limit_tick - BASE_TICK;

        while (qty > 0 && g_best_bid >= 0 && g_best_bid >= lim_lvl) {
            int32_t lvl = g_best_bid;
            int32_t h = g_arena.bids.bid_head[lvl];
            if (h == -1) {
                advance_best_bid();
                continue;
            }
            int32_t rest_qty = g_arena.pool.ord_qty[h];
            int32_t fill_qty = (qty < rest_qty) ? qty : rest_qty;
            uint32_t rest_id = (uint32_t)g_arena.pool.ord_id[h];

            emit_fill(rest_id, (uint8_t)SIDE_SELL, BASE_TICK + lvl, (uint32_t)fill_qty);

            qty -= fill_qty;
            g_arena.pool.ord_qty[h] -= fill_qty;
            g_arena.bids.bid_vol[lvl] -= fill_qty;

            if (g_arena.pool.ord_qty[h] == 0) {
                int32_t next = g_arena.pool.ord_next[h];
                g_arena.bids.bid_head[lvl] = next;
                if (next == -1) g_arena.bids.bid_tail[lvl] = -1;
                else g_arena.pool.ord_prev[next] = -1;
                free_slot(h);
                if (g_arena.bids.bid_head[lvl] == -1) {
                    advance_best_bid();
                }
            }
        }
        return (qty > 0 && rest_remainder) ? insert_resting(SIDE_SELL, lim_lvl, qty) : -1;
    }
}

static inline void sync_header_top(void) {
    g_arena.hdr.best_bid_tick = (g_best_bid >= 0) ? (BASE_TICK + g_best_bid) : -1;
    g_arena.hdr.best_ask_tick = (g_best_ask < NUM_LEVELS) ? (BASE_TICK + g_best_ask) : -1;
}

void qs_step_init(uint32_t seed, uint32_t regime_id, uint32_t num_events) {
    init_layout_table();

    for (int32_t i = 0; i < NUM_LEVELS; i++) {
        g_arena.bids.bid_head[i] = -1;
        g_arena.bids.bid_tail[i] = -1;
        g_arena.bids.bid_vol[i]  = 0;
        g_arena.asks.ask_head[i] = -1;
        g_arena.asks.ask_tail[i] = -1;
        g_arena.asks.ask_vol[i]  = 0;
    }
    for (int32_t i = 0; i < CAP; i++) {
        g_arena.pool.ord_id[i]     = 0;
        g_arena.pool.ord_gen[i]    = 1;
        g_arena.pool.ord_side[i]   = 0;
        g_arena.pool.ord_lvl[i]    = 0;
        g_arena.pool.ord_qty[i]    = 0;
        g_arena.pool.ord_prev[i]   = -1;
        g_arena.pool.ord_next[i]   = -1;
        g_arena.pool.ord_active[i] = 0;
        g_arena.pool.free_stack[i] = CAP - 1 - i;
    }
    for (int32_t i = 0; i < RING_SIZE; i++) {
        g_ring[i] = -1;
    }

    g_free_top  = (uint32_t)CAP;
    g_best_bid  = -1;
    g_best_ask  = NUM_LEVELS;
    g_ring_head = 0u;
    g_rng_state = seed;
    g_toxic_dir = 1;

    g_arena.hdr.magic         = QLOB_MAGIC;
    g_arena.hdr.version       = 1u;
    g_arena.hdr.seed          = seed;
    g_arena.hdr.regime_id     = regime_id;
    g_arena.hdr.num_events    = num_events;
    g_arena.hdr.steps_done    = 0u;
    g_arena.hdr.total_fills   = 0u;
    g_arena.hdr.fill_cap      = (uint32_t)FILL_CAP;
    g_arena.hdr.active_orders = 0;
    g_arena.hdr.center_tick   = 10000;
    g_arena.hdr.base_tick     = BASE_TICK;
    g_arena.hdr.num_levels    = NUM_LEVELS;
    g_arena.hdr.cap           = CAP;
    g_arena.hdr.tape_overflow = 0u;

    /* Seed initial 25-level symmetric ladder around tick 10000 ($100.00) */
    for (int32_t off = 1; off <= 25; off++) {
        int32_t b = submit_order(SIDE_BUY, 10000 - off, 10, 1);
        g_ring[g_ring_head] = b;
        g_ring_head = (g_ring_head + 1u) & RING_MASK;
        int32_t a = submit_order(SIDE_SELL, 10000 + off, 10, 1);
        g_ring[g_ring_head] = a;
        g_ring_head = (g_ring_head + 1u) & RING_MASK;
    }
    sync_header_top();
}

uint32_t qs_step_batch(uint32_t batch_events) {
    uint32_t regime = g_arena.hdr.regime_id;
    int32_t  center = g_arena.hdr.center_tick;

    for (uint32_t i = 0; i < batch_events; i++) {
        uint32_t r  = rng_next_u32();
        uint32_t op = r & 7u;
        int32_t qty = 1 + (int32_t)((r >> 6) & 7u);
        int32_t off = (int32_t)((r >> 9) & 15u);

        if (regime == REGIME_BALANCED) {
            if ((r & 31u) == 0u) {
                center = clamp_tick(center + (((r & 32u) == 0u) ? 1 : -1));
            }
            if (op < 3u) {
                int32_t id = submit_order(SIDE_BUY, center - off + 2, qty, 1);
                if (id > 0) {
                    int32_t old = g_ring[g_ring_head];
                    if (old > 0) lob_cancel(old);
                    g_ring[g_ring_head] = id;
                    g_ring_head = (g_ring_head + 1u) & RING_MASK;
                }
            } else if (op < 6u) {
                int32_t id = submit_order(SIDE_SELL, center + off - 2, qty, 1);
                if (id > 0) {
                    int32_t old = g_ring[g_ring_head];
                    if (old > 0) lob_cancel(old);
                    g_ring[g_ring_head] = id;
                    g_ring_head = (g_ring_head + 1u) & RING_MASK;
                }
            } else if (op == 6u) {
                uint32_t idx = (r >> 13) & RING_MASK;
                int32_t oid = g_ring[idx];
                if (oid > 0) {
                    lob_cancel(oid);
                    g_ring[idx] = -1;
                }
            } else {
                if ((r & 64u) == 0u) submit_order(SIDE_BUY, center + 4, qty, 0);
                else submit_order(SIDE_SELL, center - 4, qty, 0);
            }
        } else if (regime == REGIME_CALM) {
            if ((r & 63u) == 0u) {
                center = clamp_tick(center + (((r & 64u) == 0u) ? 1 : -1));
            }
            if (op < 3u) {
                int32_t id = submit_order(SIDE_BUY, center - off - 1 + (int32_t)((r >> 22) & 1u), qty, 1);
                if (id > 0) {
                    int32_t old = g_ring[g_ring_head];
                    if (old > 0) lob_cancel(old);
                    g_ring[g_ring_head] = id;
                    g_ring_head = (g_ring_head + 1u) & RING_MASK;
                }
            } else if (op < 6u) {
                int32_t id = submit_order(SIDE_SELL, center + off + 1 - (int32_t)((r >> 22) & 1u), qty, 1);
                if (id > 0) {
                    int32_t old = g_ring[g_ring_head];
                    if (old > 0) lob_cancel(old);
                    g_ring[g_ring_head] = id;
                    g_ring_head = (g_ring_head + 1u) & RING_MASK;
                }
            } else if (op == 6u) {
                uint32_t idx = (r >> 13) & RING_MASK;
                int32_t oid = g_ring[idx];
                if (oid > 0) {
                    lob_cancel(oid);
                    g_ring[idx] = -1;
                }
            } else {
                if ((r & 128u) == 0u) submit_order(SIDE_BUY, center + 3, qty, 0);
                else submit_order(SIDE_SELL, center - 3, qty, 0);
            }
        } else {
            /* REGIME_TOXIC: informed directional bursts */
            if ((r & 255u) == 0u) {
                g_toxic_dir = (((r >> 8) & 1u) == 0u) ? 1 : -1;
            }
            if ((r & 15u) == 0u) {
                int32_t step_dir = (((r >> 4) & 3u) != 0u) ? g_toxic_dir : -g_toxic_dir;
                center = clamp_tick(center + step_dir);
            }
            if (op < 3u) {
                int32_t id = submit_order(SIDE_BUY, center - off + 1, qty, 1);
                if (id > 0) {
                    int32_t old = g_ring[g_ring_head];
                    if (old > 0) lob_cancel(old);
                    g_ring[g_ring_head] = id;
                    g_ring_head = (g_ring_head + 1u) & RING_MASK;
                }
            } else if (op < 6u) {
                int32_t id = submit_order(SIDE_SELL, center + off - 1, qty, 1);
                if (id > 0) {
                    int32_t old = g_ring[g_ring_head];
                    if (old > 0) lob_cancel(old);
                    g_ring[g_ring_head] = id;
                    g_ring_head = (g_ring_head + 1u) & RING_MASK;
                }
            } else if (op == 6u && ((r & 128u) == 0u)) {
                uint32_t idx = (r >> 13) & RING_MASK;
                int32_t oid = g_ring[idx];
                if (oid > 0) {
                    lob_cancel(oid);
                    g_ring[idx] = -1;
                }
            } else {
                int32_t sweep_buy = (((r >> 16) & 3u) != 0u) ? (g_toxic_dir > 0) : (g_toxic_dir < 0);
                int32_t sweep_qty = qty + (int32_t)((r >> 18) & 7u);
                if (sweep_buy) submit_order(SIDE_BUY, center + 6, sweep_qty, 0);
                else submit_order(SIDE_SELL, center - 6, sweep_qty, 0);
            }
        }
    }

    g_arena.hdr.center_tick = center;
    g_arena.hdr.steps_done += batch_events;
    sync_header_top();
    return g_arena.hdr.total_fills;
}

uint32_t qs_run_scenario(uint32_t seed, uint32_t regime_id, uint32_t num_events) {
    qs_step_init(seed, regime_id, num_events);
    return qs_step_batch(num_events);
}

uint32_t qs_tape_ptr(void) {
    return (uint32_t)(uintptr_t)&g_arena.tape[0];
}

uint32_t qs_tape_bytes(void) {
    uint32_t n = g_arena.hdr.total_fills;
    if (n > (uint32_t)FILL_CAP) n = (uint32_t)FILL_CAP;
    return n * (uint32_t)sizeof(QsFillRecord);
}

uint32_t qs_total_fills(void) {
    return g_arena.hdr.total_fills;
}

int32_t qs_active_orders(void) {
    return g_arena.hdr.active_orders;
}

int32_t qs_best_bid_tick(void) {
    return g_arena.hdr.best_bid_tick;
}

int32_t qs_best_ask_tick(void) {
    return g_arena.hdr.best_ask_tick;
}
