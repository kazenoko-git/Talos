"""Verify DC and transient IR drop on the actual Tiny Tapeout CMOS5L carrier grid."""

import argparse
import heapq
import math
import re
from pathlib import Path

# Verified 8x4 CMOS5L tile, SRAM macro, and tt-multiplexer carrier constants (um).
TILE_W = 1724.16
TILE_H = 710.64
ROWS_Y = (26.46, 124.74, 223.02, 321.30)
MACRO_H = {"config": 64.36, "membrane": 74.87}

# Exported Metal4 stripe x-centers from physical/talos3-sram-floorplan/check.py.
CFG_VPWR_X = (
    902.305, 951.600, 1000.895, 1050.190, 1099.485, 1148.780, 1198.075, 1247.370,
    1296.665, 1345.960, 1395.255, 1444.550, 1493.845, 1543.140, 1592.435, 1641.735,
)
CFG_VGND_X = (
    907.925, 957.220, 1006.515, 1055.810, 1105.105, 1154.400, 1203.695, 1252.990,
    1302.285, 1351.580, 1400.875, 1450.170, 1499.465, 1548.760, 1598.055, 1636.115,
)
MEM_VPWR_X = (352.035, 431.595, 511.155, 590.715, 670.275, 749.835, 829.395, 861.355)
MEM_VGND_X = (360.875, 440.435, 519.995, 599.555, 679.115, 758.675, 838.235, 852.515)

# Per-access charge (pC) from IHP-Open-PDK CMOS5L SRAM Liberty files and logic mW at 60 MHz.
CHARGES_PC = {
    "typ": {"cfg": 32.5425, "mem_r": 12.1025, "mem_w": 15.7925},
    "fast": {"cfg": 35.8379, "mem_r": 13.3750, "mem_w": 18.0053},
}
LOGIC_MW_60MHZ = {0.25: 3.28, 0.5: 4.31, 1.0: 6.35}


def topvia1_cuts(w_m4_um, w_tm1_um):
    """Exact CMOS5L TopVia1 array cut count inside crossing rectangle."""
    cols = int((w_m4_um - 2 * 0.10 + 0.42 + 1e-9) // 0.84)
    rows = int((w_tm1_um - 2 * 0.42 + 0.42 + 1e-9) // 0.84)
    return cols * rows


CUTS_TILE_VPWR = topvia1_cuts(2.10, 27.0)  # 62 cuts
CUTS_TILE_VGND = topvia1_cuts(2.10, 12.0)  # 26 cuts
CUTS_PG_GPWR = topvia1_cuts(3.75, 27.0)    # 124 cuts
CUTS_PG_VDPWR = topvia1_cuts(3.75, 12.0)   # 52 cuts


def stripes_from_lef(lef_path):
    """Optional override: parse Metal4 VPWR/VGND stripe centers from a generated tile LEF."""
    text = Path(lef_path).read_text()
    out = {}
    for net in ("VPWR", "VGND"):
        body = re.search(rf"^PIN {net}\s*$(.*?)^END {net}$", text, re.M | re.S)[1]
        xs = sorted(0.5 * (float(a) + float(c)) for a, _, c, _ in
                    (r.split() for r in re.findall(r"RECT\s+([^;]+);", body)))
        out[net] = {
            "membrane": [x for x in xs if x < 890.0],
            "config": [x for x in xs if x >= 890.0],
        }
    return out


class SparseLDL:
    """Exact sparse LDL^T solver using minimum-degree ordering for SPD conductance matrices."""

    def __init__(self, n_nodes, edges, fixed):
        self.fixed = dict(fixed)
        free_map = {}
        self.free_nodes = []
        for i in range(n_nodes):
            if i not in fixed:
                free_map[i] = len(self.free_nodes)
                self.free_nodes.append(i)
        m = len(self.free_nodes)
        self.m = m

        # Build sparse upper/full adjacency and diagonal.
        diag = [0.0] * m
        adj = [{} for _ in range(m)]
        b_fixed = [0.0] * m
        for u, v, g in edges:
            if u in fixed and v in fixed:
                continue
            elif u in fixed:
                vj = free_map[v]
                diag[vj] += g
                b_fixed[vj] += g * fixed[u]
            elif v in fixed:
                ui = free_map[u]
                diag[ui] += g
                b_fixed[ui] += g * fixed[v]
            elif u != v:
                ui, vj = free_map[u], free_map[v]
                diag[ui] += g
                diag[vj] += g
                adj[ui][vj] = adj[ui].get(vj, 0.0) - g
                adj[vj][ui] = adj[vj].get(ui, 0.0) - g
        self.b_fixed = b_fixed

        # Minimum-degree elimination produces low fill-in on 2D grid + cap edges.
        nbrs = [set(adj[i].keys()) for i in range(m)]
        heap = [(len(nbrs[i]), i) for i in range(m)]
        heapq.heapify(heap)
        elim = [False] * m
        order = []
        while len(order) < m:
            deg, u = heapq.heappop(heap)
            if elim[u] or deg != len(nbrs[u]):
                continue
            elim[u] = True
            order.append(u)
            un = list(nbrs[u])
            for x in un:
                nbrs[x].remove(u)
            for i_idx in range(len(un)):
                a = un[i_idx]
                na = nbrs[a]
                for j_idx in range(i_idx + 1, len(un)):
                    b = un[j_idx]
                    if b not in na:
                        na.add(b)
                        nbrs[b].add(a)
            for x in un:
                heapq.heappush(heap, (len(nbrs[x]), x))

        self.perm = order
        inv = [0] * m
        for k, orig in enumerate(order):
            inv[orig] = k

        # Sparse symbolic + numeric LDL^T factorization by rows in permuted order.
        rows = [{} for _ in range(m)]
        for oi in range(m):
            pi = inv[oi]
            rows[pi][pi] = diag[oi]
            for oj, val in adj[oi].items():
                pj = inv[oj]
                if pj > pi:
                    rows[pi][pj] = val

        self.D_inv = [0.0] * m
        self.U_idx = [None] * m
        self.U_val = [None] * m
        for i in range(m):
            ri = rows[i]
            d = ri.pop(i)
            self.D_inv[i] = 1.0 / d
            cols = sorted(ri.keys())
            u_vals = [ri[j] / d for j in cols]
            self.U_idx[i] = cols
            self.U_val[i] = u_vals
            for idx_a in range(len(cols)):
                ca = cols[idx_a]
                ra = rows[ca]
                ua = u_vals[idx_a]
                ra[ca] -= ri[ca] * ua
                for idx_b in range(idx_a + 1, len(cols)):
                    cb = cols[idx_b]
                    ra[cb] = ra.get(cb, 0.0) - ri[cb] * ua

    def solve(self, rhs):
        m = self.m
        free_nodes = self.free_nodes
        b_fixed = self.b_fixed
        perm = self.perm
        y = [b_fixed[perm[i]] + rhs.get(free_nodes[perm[i]], 0.0) for i in range(m)]
        U_idx = self.U_idx
        U_val = self.U_val
        for i in range(m):
            yi = y[i]
            if yi != 0.0:
                for col, u in zip(U_idx[i], U_val[i]):
                    y[col] -= u * yi
        D_inv = self.D_inv
        x = [y[i] * D_inv[i] for i in range(m)]
        for i in range(m - 1, -1, -1):
            s = x[i]
            for col, u in zip(U_idx[i], U_val[i]):
                s -= u * x[col]
            x[i] = s
        sol = dict(self.fixed)
        for i in range(m):
            sol[free_nodes[perm[i]]] = x[i]
        return sol


def build_carrier_network(r_m4, r_tm1, r_via, r_pg, pg_side="left", orient="N",
                          vdd=1.20, custom_stripes=None):
    """Build exact tt-multiplexer CMOS5L 8x4 carrier + SRAM Metal4 conductance graph."""
    if pg_side == "left":
        x_ring_L, x_ring_R = -38.88, 3589.0
        x_pg_vpwr, x_pg_gpwr = -10.605, -4.755
    else:
        x_ring_L, x_ring_R = -1865.0, TILE_W + 38.88
        x_pg_gpwr, x_pg_vpwr = TILE_W + 4.755, TILE_W + 10.605

    if orient == "FS":
        macro_mids = {g: [TILE_H - (y + MACRO_H[g] / 2) for y in ROWS_Y] for g in MACRO_H}
    else:
        macro_mids = {g: [y + MACRO_H[g] / 2 for y in ROWS_Y] for g in MACRO_H}

    vpwr_tm1_ys = [355.32 + s * 39.69 for s in (-7, -5, -3, -1, 1, 3, 5, 7)]
    vdpwr_tm1_ys = [28.80 + 79.38 * k for k in range(9)]
    vgnd_tm1_ys = [43.80 + 79.38 * k for k in range(9)]

    if custom_stripes is None:
        m4_x = {
            "VPWR": {"config": list(CFG_VPWR_X), "membrane": list(MEM_VPWR_X)},
            "VGND": {"config": list(CFG_VGND_X), "membrane": list(MEM_VGND_X)},
        }
    else:
        m4_x = custom_stripes
    all_vpwr_x = sorted(m4_x["VPWR"]["config"] + m4_x["VPWR"]["membrane"])
    all_vgnd_x = sorted(m4_x["VGND"]["config"] + m4_x["VGND"]["membrane"])

    nodes = {}

    def nid(key):
        idx = nodes.get(key)
        if idx is None:
            idx = len(nodes)
            nodes[key] = idx
        return idx

    edges = []

    def add_r(k1, k2, r_ohm):
        edges.append((nid(k1), nid(k2), 1.0 / max(r_ohm, 1e-12)))

    fixed = {}
    # 1. Global unswitched vdpwr bars (9 x 12 um) -> PG VPWR Metal4 bar.
    for k, y in enumerate(vdpwr_tm1_ys):
        nL, nR, nPG = ("vdpwr_L", k), ("vdpwr_R", k), ("vdpwr_PG", k)
        fixed[nid(nL)] = vdd
        fixed[nid(nR)] = vdd
        add_r(nL, nPG, r_tm1 * abs(x_pg_vpwr - x_ring_L) / 12.0)
        add_r(nR, nPG, r_tm1 * abs(x_ring_R - x_pg_vpwr) / 12.0)
        add_r(nPG, ("pg_in", k), r_via / CUTS_PG_VDPWR)
        if k > 0:
            add_r(("pg_in", k - 1), ("pg_in", k), r_m4 * (vdpwr_tm1_ys[k] - vdpwr_tm1_ys[k - 1]) / 3.75)

    # 2. Power gate (tt_pg_1v5_hp_4) switch array -> PG GPWR -> 8x 27 um VPWR straps.
    for s_idx in range(len(vpwr_tm1_ys)):
        add_r(("pg_in", s_idx), ("pg_out", s_idx), r_pg * 8.0)
        if s_idx > 0:
            dy = vpwr_tm1_ys[s_idx] - vpwr_tm1_ys[s_idx - 1]
            add_r(("pg_out", s_idx - 1), ("pg_out", s_idx), r_m4 * dy / 3.75)
        add_r(("pg_out", s_idx), ("tm1_vpwr", s_idx, x_pg_gpwr), r_via / CUTS_PG_GPWR)

    # 3. Switched 27 um VPWR straps and 24 vertical Metal4 VPWR stripes.
    for s_idx, ys in enumerate(vpwr_tm1_ys):
        xs_strap = sorted([x_pg_gpwr] + all_vpwr_x)
        for a, b in zip(xs_strap, xs_strap[1:]):
            add_r(("tm1_vpwr", s_idx, a), ("tm1_vpwr", s_idx, b), r_tm1 * (b - a) / 27.0)
        for x in all_vpwr_x:
            add_r(("tm1_vpwr", s_idx, x), ("m4_vpwr", x, ys), r_via / CUTS_TILE_VPWR)

    for group in ("config", "membrane"):
        all_ys = sorted(set(vpwr_tm1_ys + macro_mids[group]))
        for x in m4_x["VPWR"][group]:
            for y1, y2 in zip(all_ys, all_ys[1:]):
                add_r(("m4_vpwr", x, y1), ("m4_vpwr", x, y2), r_m4 * (y2 - y1) / 2.10)

    # 4. Double-ended 12 um VGND straps and 24 vertical Metal4 VGND stripes.
    for k, yg in enumerate(vgnd_tm1_ys):
        xs_gnd = sorted([x_ring_L] + all_vgnd_x + [x_ring_R])
        fixed[nid(("tm1_vgnd", k, x_ring_L))] = 0.0
        fixed[nid(("tm1_vgnd", k, x_ring_R))] = 0.0
        for a, b in zip(xs_gnd, xs_gnd[1:]):
            add_r(("tm1_vgnd", k, a), ("tm1_vgnd", k, b), r_tm1 * (b - a) / 12.0)
        for x in all_vgnd_x:
            add_r(("tm1_vgnd", k, x), ("m4_vgnd", x, yg), r_via / CUTS_TILE_VGND)

    for group in ("config", "membrane"):
        all_ys = sorted(set(vgnd_tm1_ys + macro_mids[group]))
        for x in m4_x["VGND"][group]:
            for y1, y2 in zip(all_ys, all_ys[1:]):
                add_r(("m4_vgnd", x, y1), ("m4_vgnd", x, y2), r_m4 * (y2 - y1) / 2.10)

    return {
        "nodes": nodes,
        "edges": edges,
        "fixed": fixed,
        "macro_mids": macro_mids,
        "m4_x": m4_x,
        "all_vpwr_x": all_vpwr_x,
        "all_vgnd_x": all_vgnd_x,
        "vpwr_tm1_ys": vpwr_tm1_ys,
        "vgnd_tm1_ys": vgnd_tm1_ys,
        "vdd": vdd,
    }


def make_rhs(net, bank_currents):
    rhs = {}
    nid = net["nodes"]
    mids = net["macro_mids"]
    m4_x = net["m4_x"]
    for b in range(4):
        for group in ("config", "membrane"):
            ym = mids[group][b]
            i_amps = bank_currents[b][group] / 1000.0
            vp_xs = m4_x["VPWR"][group]
            vg_xs = m4_x["VGND"][group]
            for x in vp_xs:
                u = nid[("m4_vpwr", x, ym)]
                rhs[u] = rhs.get(u, 0.0) - i_amps / len(vp_xs)
            for x in vg_xs:
                u = nid[("m4_vgnd", x, ym)]
                rhs[u] = rhs.get(u, 0.0) + i_amps / len(vg_xs)
    return rhs


def worst_bank_drop(net, sol):
    nid = net["nodes"]
    mids = net["macro_mids"]
    m4_x = net["m4_x"]
    vdd = net["vdd"]
    worst_mv = 0.0
    worst_info = None
    for b in range(4):
        for group in ("config", "membrane"):
            ym = mids[group][b]
            min_vp = min(sol[nid[("m4_vpwr", x, ym)]] for x in m4_x["VPWR"][group])
            max_vg = max(sol[nid[("m4_vgnd", x, ym)]] for x in m4_x["VGND"][group])
            loss_mv = (vdd - (min_vp - max_vg)) * 1000.0
            if loss_mv > worst_mv:
                worst_mv = loss_mv
                worst_info = (b, group, (vdd - min_vp) * 1000.0, max_vg * 1000.0)
    return worst_mv, worst_info


def solve_dc(net, cfg_mA, mem_mA):
    solver = SparseLDL(len(net["nodes"]), net["edges"], net["fixed"])
    rhs = make_rhs(net, [{"config": cfg_mA, "membrane": mem_mA} for _ in range(4)])
    return worst_bank_drop(net, solver.solve(rhs))


def solve_transient(net, dt_ns, t_end_ns, pulse_fn, cap_stdcell_nF=0.0, cap_macro_nF=0.0):
    dt = dt_ns * 1e-9
    nid = net["nodes"]
    cap_pairs = []
    if cap_stdcell_nF > 0:
        c_each = (cap_stdcell_nF * 1e-9) / (len(net["all_vpwr_x"]) * len(net["vpwr_tm1_ys"]))
        for ys in net["vpwr_tm1_ys"]:
            yg = min(net["vgnd_tm1_ys"], key=lambda y: abs(y - ys))
            for vx, gx in zip(net["all_vpwr_x"], net["all_vgnd_x"]):
                cap_pairs.append((nid[("m4_vpwr", vx, ys)], nid[("m4_vgnd", gx, yg)], c_each))
    if cap_macro_nF > 0:
        for b in range(4):
            for group in ("config", "membrane"):
                ym = net["macro_mids"][group][b]
                vp_xs = net["m4_x"]["VPWR"][group]
                vg_xs = net["m4_x"]["VGND"][group]
                c_each = (cap_macro_nF * 1e-9 / 8.0) / len(vp_xs)
                for vx, gx in zip(vp_xs, vg_xs):
                    cap_pairs.append((nid[("m4_vpwr", vx, ym)], nid[("m4_vgnd", gx, ym)], c_each))

    dc_solver = SparseLDL(len(net["nodes"]), net["edges"], net["fixed"])
    sol = dc_solver.solve(make_rhs(net, pulse_fn(-1.0)))

    tr_edges = list(net["edges"]) + [(u, v, c / dt) for u, v, c in cap_pairs]
    tr_solver = SparseLDL(len(net["nodes"]), tr_edges, net["fixed"])

    worst_mv, worst_t, worst_info = 0.0, 0.0, None
    for step in range(1, int(round(t_end_ns / dt_ns)) + 1):
        t_ns = step * dt_ns
        rhs = make_rhs(net, pulse_fn(t_ns))
        for u, v, c_val in cap_pairs:
            i_mem = (c_val / dt) * (sol[u] - sol[v])
            rhs[u] = rhs.get(u, 0.0) + i_mem
            rhs[v] = rhs.get(v, 0.0) - i_mem
        sol = tr_solver.solve(rhs)
        mv, info = worst_bank_drop(net, sol)
        if mv > worst_mv:
            worst_mv, worst_t, worst_info = mv, t_ns, info
    return worst_mv, worst_t, worst_info


def make_pulse_fn(freq_mhz, pw_ns, stagger=False):
    period_ns = 1000.0 / freq_mhz
    i_log_half = (LOGIC_MW_60MHZ[1.0] * (freq_mhz / 60.0) * 1.25 / 1.2) / 2.0
    q_cfg = 1.20 * CHARGES_PC["fast"]["cfg"]
    q_mr = 1.20 * CHARGES_PC["fast"]["mem_r"]
    q_mw = 1.20 * CHARGES_PC["fast"]["mem_w"]

    def fn(t_ns):
        res = []
        for b in range(4):
            if t_ns < 0:
                res.append({"config": i_log_half, "membrane": i_log_half})
                continue
            t_shift = 0.0 if (not stagger or b < 2) else (period_ns / 2.0)
            tm = (t_ns - t_shift) % period_ns
            c_mA = i_log_half + (q_cfg / pw_ns if tm <= pw_ns else 0.0)
            m_mA = i_log_half + (q_mr / pw_ns if tm <= pw_ns else 0.0)
            tm_w = (t_ns - t_shift - period_ns / 2.0) % period_ns
            if tm_w <= pw_ns and t_ns >= (t_shift + period_ns / 2.0):
                m_mA += q_mw / pw_ns
            res.append({"config": c_mA, "membrane": m_mA})
        return res

    return fn


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lef", type=Path, help="Optional generated tile LEF to override stripe positions")
    args = parser.parse_args()
    custom = stripes_from_lef(args.lef) if args.lef else None

    nom = (0.088, 0.018, 2.2, 0.20)
    hot = (1.35 * 0.103, 1.35 * 0.021, 1.35 * 4.0, 0.26)

    print(f"TopVia1 cuts/crossing: M4_tile-VPWR={CUTS_TILE_VPWR}, M4_tile-VGND={CUTS_TILE_VGND}, "
          f"PG_GPWR={CUTS_PG_GPWR}, PG_vdpwr={CUTS_PG_VDPWR}")
    print("\n=== DC STEADY-STATE VERIFICATION (TT CMOS5L CARRIER) ===")
    net_nom = build_carrier_network(*nom, pg_side="left", orient="N", custom_stripes=custom)
    for act in (0.25, 0.5):
        cfg = 0.06 * CHARGES_PC["typ"]["cfg"] + (LOGIC_MW_60MHZ[act] / 1.2) / 2.0
        mem = 0.06 * (CHARGES_PC["typ"]["mem_r"] + CHARGES_PC["typ"]["mem_w"]) + (LOGIC_MW_60MHZ[act] / 1.2) / 2.0
        loss, info = solve_dc(net_nom, cfg, mem)
        print(f"Typ 60MHz act={act:<4g} ({4*(cfg+mem):.2f} mA) -> {loss:.2f} mV (Vdd={1.2-loss/1000:.4f} V) "
              f"at bank {info[0]} {info[1]} (VPWR-{info[2]:.2f}, VGND+{info[3]:.2f})")

    for freq in (60.0, 40.0):
        scale = freq / 60.0
        cfg_st = (freq / 1000.0) * 1.20 * CHARGES_PC["fast"]["cfg"] + (LOGIC_MW_60MHZ[1.0] * scale * 1.25 / 1.2) / 2.0
        mem_st = (freq / 1000.0) * 1.20 * (CHARGES_PC["fast"]["mem_r"] + CHARGES_PC["fast"]["mem_w"]) + (LOGIC_MW_60MHZ[1.0] * scale * 1.25 / 1.2) / 2.0
        for side in ("left", "right"):
            for ori in ("N", "FS"):
                if freq == 40.0 and (side != "left" or ori != "N"):
                    continue
                net = build_carrier_network(*hot, pg_side=side, orient=ori, custom_stripes=custom)
                loss, info = solve_dc(net, cfg_st, mem_st)
                print(f"Stress {freq:.0f}MHz ({4*(cfg_st+mem_st):.2f} mA) PG={side:5s} ori={ori:2s} -> "
                      f"{loss:.2f} mV (Vdd={1.2-loss/1000:.4f} V) at bank {info[0]} {info[1]} "
                      f"(VPWR-{info[2]:.2f}, VGND+{info[3]:.2f})")

    print("\n=== TRANSIENT RC DROOP (HOT CORNER, WORST-CASE PG=left N vs PG=right N) ===")
    for side in ("left", "right"):
        net = build_carrier_network(*hot, pg_side=side, orient="N", custom_stripes=custom)
        for freq in (60.0, 40.0):
            if side == "right" and freq == 40.0:
                continue
            t_end = 28.0 if freq == 40.0 else 20.0
            for pw in (4.0, 2.0):
                for stagger in (False, True):
                    mode = "2+2 stagger" if stagger else "4-bank sync"
                    caps = (0.0, 0.75, 1.50) if (side == "left" or freq == 40.0) else (0.0, 0.38, 0.75, 1.13, 1.50)
                    for cap_nF in caps:
                        loss, tmax, info = solve_transient(
                            net, 0.1, t_end, make_pulse_fn(freq, pw, stagger), cap_stdcell_nF=cap_nF
                        )
                        print(f"{freq:.0f}MHz PG={side:5s} pw={pw:.0f}ns {mode:11s} C_decap={cap_nF:.2f} nF -> "
                              f"{loss:6.2f} mV (Vmin={1.2-loss/1000:.4f} V) at t={tmax:4.1f}ns bank {info[0]} {info[1]}")


if __name__ == "__main__":
    main()
