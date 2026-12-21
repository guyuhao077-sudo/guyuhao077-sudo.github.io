use rust_lob::{golden, run_lob_benchmark, LobSimulator, SimConfig, TICK_SIZE};
use std::env;
use std::time::Instant;

fn print_usage() {
    eprintln!("Usage:");
    eprintln!("  rust_lob --bench <num_events>");
    eprintln!("  rust_lob --trace <seed> <steps> <sigma> <gamma> <kappa> <toxicity> [q_max]");
    eprintln!("  rust_lob --golden [commit]          (emit golden_tape.json to stdout)");
    eprintln!("  rust_lob --tape <regime> [seed] [n_orders]   (raw canonical tape bytes to stdout)");
}

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 2 {
        print_usage();
        std::process::exit(1);
    }

    match args[1].as_str() {
        "--golden" => {
            let commit = args.get(2).map(|s| s.as_str()).unwrap_or("uncommitted");
            let rustc = args.get(3).map(|s| s.as_str()).unwrap_or("rustc");
            print!("{}", golden::golden_json(rustc, commit));
        }
        "--tape" => {
            use std::io::Write;
            let rg = args
                .get(2)
                .and_then(|s| golden::Regime::from_name(s))
                .expect("regime must be calm|balanced|toxic");
            let seed: u32 = args
                .get(3)
                .and_then(|s| s.parse().ok())
                .unwrap_or(golden::GOLDEN_SEED);
            let n: usize = args
                .get(4)
                .and_then(|s| s.parse().ok())
                .unwrap_or(golden::GOLDEN_N_ORDERS);
            let (tape, _, _) = golden::run_tape(rg, seed, n);
            std::io::stdout().write_all(&tape).expect("stdout");
        }
        "--bench" => {
            let n: usize = args
                .get(2)
                .and_then(|s| s.parse().ok())
                .unwrap_or(200_000);
            // Warmup tiny run to stabilize allocator/branch predictor
            let _ = run_lob_benchmark(10_000);

            let t0 = Instant::now();
            let (fills, final_mid, active_orders) = run_lob_benchmark(n);
            let elapsed_s = t0.elapsed().as_secs_f64();
            let elapsed_ms = elapsed_s * 1000.0;
            let ops_per_sec = if elapsed_s > 0.0 {
                (n as f64) / elapsed_s
            } else {
                0.0
            };
            let us_per_order = if n > 0 {
                (elapsed_s * 1_000_000.0) / (n as f64)
            } else {
                0.0
            };

            println!(
                "{{\"mode\":\"bench\",\"events\":{},\"fills\":{},\"elapsed_ms\":{:.4},\"ops_per_sec\":{:.2},\"us_per_order\":{:.5},\"active_orders\":{},\"final_mid\":{:.4}}}",
                n, fills, elapsed_ms, ops_per_sec, us_per_order, active_orders, final_mid
            );
        }
        "--trace" => {
            if args.len() < 8 {
                print_usage();
                std::process::exit(1);
            }
            let seed: u32 = args[2].parse().expect("invalid seed");
            let steps: usize = args[3].parse().expect("invalid steps");
            let sigma: f64 = args[4].parse().expect("invalid sigma");
            let gamma: f64 = args[5].parse().expect("invalid gamma");
            let kappa: f64 = args[6].parse().expect("invalid kappa");
            let toxicity: f64 = args[7].parse().expect("invalid toxicity");
            let q_max: i32 = args
                .get(8)
                .and_then(|s| s.parse().ok())
                .unwrap_or(20);

            let mut sim = LobSimulator::new(SimConfig {
                seed,
                sigma,
                gamma,
                kappa,
                toxicity,
                q_max,
            });
            sim.run_steps(steps);

            let mid = sim.book.mid_price();
            let equity = sim.mm.total_equity(mid);
            let attr = sim.mm.attributed_equity();
            let reconcile_err = (equity - attr).abs();

            let n_mid = sim.naive_book.mid_price();
            let naive_equity = sim.naive_mm.total_equity(n_mid);

            let start_idx = if sim.recent_mm_fills.len() > 10 {
                sim.recent_mm_fills.len() - 10
            } else {
                0
            };
            let mut fills_json = String::from("[");
            for (i, f) in sim.recent_mm_fills[start_idx..].iter().enumerate() {
                if i > 0 {
                    fills_json.push(',');
                }
                fills_json.push_str(&format!(
                    "{{\"step\":{},\"price_tick\":{},\"price\":{:.4},\"qty\":{},\"dq\":{},\"taker_side\":{},\"taker_owner\":{}}}",
                    f.step,
                    f.price_tick,
                    (f.price_tick as f64) * TICK_SIZE,
                    f.qty,
                    f.dq,
                    f.taker_side,
                    f.taker_owner
                ));
            }
            fills_json.push(']');

            println!(
                "{{\"mode\":\"trace\",\"seed\":{},\"steps\":{},\"inventory\":{},\"cash\":{:.12},\"equity\":{:.12},\"mid\":{:.12},\"fair_value\":{:.12},\"fills\":{},\"toxic_fills\":{},\"spread_capture\":{:.12},\"adverse_selection\":{:.12},\"inventory_mtm\":{:.12},\"reconcile_err\":{:.15},\"naive_inventory\":{},\"naive_equity\":{:.12},\"best_bid_tick\":{},\"best_ask_tick\":{},\"micro_price\":{:.12},\"obi\":{:.12},\"last_10_fills\":{}}}",
                seed,
                steps,
                sim.mm.q,
                sim.mm.cash,
                equity,
                mid,
                sim.fair_value,
                sim.mm.fill_count,
                sim.mm.toxic_fill_count,
                sim.mm.realized_spread,
                sim.mm.adverse_selection,
                sim.mm.inventory_mtm,
                reconcile_err,
                sim.naive_mm.q,
                naive_equity,
                sim.book.best_bid_tick().unwrap_or(-1),
                sim.book.best_ask_tick().unwrap_or(-1),
                sim.book.micro_price(),
                sim.book.obi(),
                fills_json
            );
        }
        _ => {
            print_usage();
            std::process::exit(1);
        }
    }
}
