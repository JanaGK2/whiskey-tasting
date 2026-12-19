#!/usr/bin/env python3
"""Pedro's Whisky Tasting game server.

Run:  python3 server.py          (then open the host link it prints)
Uses only the Python standard library. Game state is saved to state.json,
so if you restart the server nobody loses their score.
"""
import json
import os
import random
import secrets
import socket
import sys
import threading
import webbrowser
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

PORT = int(os.environ.get("PORT", "8000"))
HERE = os.path.dirname(os.path.abspath(__file__))
STATIC = os.path.join(HERE, "static")
STATE_FILE = os.path.join(HERE, "state.json")
FLOOR_AT_ZERO = True  # a single dram never scores below 0

with open(os.path.join(HERE, "drams.json"), encoding="utf-8") as f:
    DRAMS = json.load(f)["drams"]

# Fixed chip order per dram (same for every guest).
for i, d in enumerate(DRAMS):
    chips = list(d["correct"]) + list(d["decoys"])
    random.Random(1000 + i).shuffle(chips)
    d["chips"] = chips

LOCK = threading.Lock()
HOST_KEY = None


def fresh_state():
    return {"players": {}, "phase": "lobby", "current": None,
            "answers": {}, "revealed": [], "host_key": secrets.token_hex(3)}


def load_state():
    try:
        with open(STATE_FILE, encoding="utf-8") as f:
            s = json.load(f)
        s.setdefault("host_key", secrets.token_hex(3))
        return s
    except Exception:
        return fresh_state()


STATE = load_state()


def save_state():
    tmp = STATE_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(STATE, f, ensure_ascii=False, indent=1)
    os.replace(tmp, STATE_FILE)


def dram_score(idx, picks):
    d = DRAMS[idx]
    good = [p for p in picks if p in d["correct"]]
    bad = [p for p in picks if p not in d["correct"]]
    pts = len(good) - len(bad)
    if FLOOR_AT_ZERO:
        pts = max(0, pts)
    return pts, len(good), len(bad)


def leaderboard():
    rows = []
    for pid, p in STATE["players"].items():
        total, goods, per = 0, 0, {}
        for idx in STATE["revealed"]:
            picks = STATE["answers"].get(str(idx), {}).get(pid, [])
            pts, g, _ = dram_score(idx, picks)
            total += pts
            goods += g
            per[str(idx)] = pts
        rows.append({"pid": pid, "name": p["name"], "total": total,
                     "correct": goods, "per": per})
    rows.sort(key=lambda r: (-r["total"], -r["correct"], r["name"].lower()))
    rank = 0
    prev = None
    for i, r in enumerate(rows):
        key = (r["total"], r["correct"])
        if key != prev:
            rank = i + 1
            prev = key
        r["rank"] = rank
    return rows


def dram_public(idx, reveal, pairing=False):
    d = DRAMS[idx]
    out = {"idx": idx, "name": d["name"], "origin": d["origin"],
           "flag": d.get("flag", ""), "fact": d.get("fact", ""),
           "chips": d["chips"], "max": len(d["correct"])}
    if reveal:
        out["correct"] = d["correct"]
        out["notes"] = d.get("notes", "")
    if pairing and d.get("pairing"):
        out["pairing"] = d["pairing"]
    return out


def catchup_pending(pid):
    """Drams this player still has to taste on their own catch-up flight, in tasting order."""
    p = STATE["players"].get(pid) or {}
    done = set(p.get("cu_done", []))
    return sorted(i for i in set(p.get("catchup", [])) if i not in done)


def public_state(pid):
    cur = STATE["current"]
    revealed = cur is not None and cur in STATE["revealed"]
    lb = leaderboard()
    me = next((r for r in lb if r["pid"] == pid), None)
    res = {
        "phase": STATE["phase"],
        "total_drams": len(DRAMS),
        "done_count": len(STATE["revealed"]),
        "known": pid in STATE["players"],
        "players": len(STATE["players"]),
        "current": dram_public(cur, revealed, STATE["phase"] == "pairing") if cur is not None else None,
        "me": me,
        "leaderboard": [{"name": r["name"], "total": r["total"], "rank": r["rank"]} for r in lb],
    }
    if cur is not None:
        answers = STATE["answers"].get(str(cur), {})
        res["submitted"] = len(answers)
        if pid in answers:
            res["my_picks"] = answers[pid]
            if revealed:
                pts, g, b = dram_score(cur, answers[pid])
                res["my_result"] = {"points": pts, "good": g, "bad": b}
    pend = catchup_pending(pid)
    if pend:
        idx = pend[0]
        p = STATE["players"][pid]
        locked = idx in p.get("cu_locked", [])
        cu = {"left": len(pend), "total": len(p.get("catchup", [])),
              "step": "result" if locked else "answer",
              "dram": dram_public(idx, locked, locked)}
        picks = STATE["answers"].get(str(idx), {}).get(pid)
        if picks is not None:
            cu["picks"] = picks
        if locked:
            pts, g, b = dram_score(idx, picks or [])
            cu["result"] = {"points": pts, "good": g, "bad": b}
        res["catchup"] = cu
    return res


def host_state():
    lb = leaderboard()
    cur = STATE["current"]
    answers = STATE["answers"].get(str(cur), {}) if cur is not None else {}
    return {
        "phase": STATE["phase"],
        "current": cur,
        "revealed": STATE["revealed"],
        "drams": [{"idx": i, "name": d["name"], "flag": d.get("flag", ""),
                   "origin": d["origin"]} for i, d in enumerate(DRAMS)],
        "current_dram": dram_public(cur, cur in STATE["revealed"], STATE["phase"] == "pairing") if cur is not None else None,
        "players": [{"pid": pid, "name": p["name"], "submitted": pid in answers,
                     "catchup_left": len(catchup_pending(pid))}
                    for pid, p in STATE["players"].items()],
        "leaderboard": lb,
        "host_key": STATE["host_key"],
    }


def local_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"
    finally:
        s.close()


MIME = {".html": "text/html; charset=utf-8", ".js": "application/javascript; charset=utf-8",
        ".css": "text/css; charset=utf-8", ".jpg": "image/jpeg", ".png": "image/png",
        ".svg": "image/svg+xml", ".ico": "image/x-icon"}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass  # keep the terminal quiet

    def end_headers(self):
        # Helps newer Chrome versions that guard access to local-network addresses.
        self.send_header("Access-Control-Allow-Private-Network", "true")
        self.send_header("Access-Control-Allow-Origin", "*")
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def send_json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def is_host(self, qs, body=None):
        key = (qs.get("key") or [None])[0] or (body or {}).get("key")
        if key and key == STATE["host_key"]:
            return True
        return self.client_address[0] in ("127.0.0.1", "::1")

    def read_body(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n <= 0 or n > 100_000:
            return {}
        try:
            return json.loads(self.rfile.read(n).decode("utf-8"))
        except Exception:
            return {}

    def do_GET(self):
        u = urlparse(self.path)
        qs = parse_qs(u.query)
        if u.path == "/api/state":
            with LOCK:
                return self.send_json(public_state((qs.get("pid") or [""])[0]))
        if u.path == "/api/host/state":
            if not self.is_host(qs):
                return self.send_json({"error": "host only"}, 403)
            with LOCK:
                st = host_state()
            st["join_url"] = f"http://{local_ip()}:{PORT}/"
            return self.send_json(st)
        path = u.path
        if path in ("/", ""):
            path = "/index.html"
        if path == "/host":
            path = "/host.html"
        full = os.path.normpath(os.path.join(STATIC, path.lstrip("/")))
        if not full.startswith(STATIC) or not os.path.isfile(full):
            self.send_response(404)
            self.end_headers()
            return
        with open(full, "rb") as f:
            data = f.read()
        self.send_response(200)
        self.send_header("Content-Type", MIME.get(os.path.splitext(full)[1], "application/octet-stream"))
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        u = urlparse(self.path)
        qs = parse_qs(u.query)
        body = self.read_body()
        with LOCK:
            if u.path == "/api/join":
                name = str(body.get("name", "")).strip()[:24]
                if not name:
                    return self.send_json({"error": "Please type your name"}, 400)
                pid = str(body.get("pid") or "")
                if pid not in STATE["players"]:
                    taken = {p["name"].lower() for p in STATE["players"].values()}
                    if name.lower() in taken:
                        return self.send_json({"error": "That name is taken. Add an initial?"}, 400)
                    pid = secrets.token_hex(6)
                    STATE["players"][pid] = {"name": name, "catchup": list(STATE["revealed"]),
                                             "cu_done": [], "cu_locked": []}
                else:
                    STATE["players"][pid]["name"] = name
                save_state()
                return self.send_json({"pid": pid})
            if u.path == "/api/answer":
                pid = str(body.get("pid") or "")
                cur = STATE["current"]
                if pid not in STATE["players"]:
                    return self.send_json({"error": "unknown player"}, 400)
                target = cur
                if "idx" in body and body["idx"] is not None:
                    target = int(body["idx"])
                pend = catchup_pending(pid)
                pl = STATE["players"][pid]
                is_catchup = bool(pend) and target == pend[0] and target not in pl.get("cu_locked", [])
                if not is_catchup and (STATE["phase"] != "open" or cur is None or target != cur):
                    return self.send_json({"error": "The gate is closed for this dram"}, 409)
                chips = set(DRAMS[target]["chips"])
                picks = [p for p in body.get("picks", []) if p in chips]
                STATE["answers"].setdefault(str(target), {})[pid] = list(dict.fromkeys(picks))
                save_state()
                return self.send_json({"ok": True})

            if u.path in ("/api/catchup/lock", "/api/catchup/next"):
                pid = str(body.get("pid") or "")
                pend = catchup_pending(pid)
                if not pend or int(body.get("idx", -1)) != pend[0]:
                    return self.send_json({"ok": True})  # already moved on
                pl = STATE["players"][pid]
                if u.path.endswith("lock"):
                    STATE["answers"].setdefault(str(pend[0]), {}).setdefault(pid, [])
                    pl.setdefault("cu_locked", []).append(pend[0])
                else:
                    pl.setdefault("cu_done", []).append(pend[0])
                save_state()
                return self.send_json({"ok": True})
            if not u.path.startswith("/api/host/"):
                return self.send_json({"error": "not found"}, 404)
            if not self.is_host(qs, body):
                return self.send_json({"error": "host only"}, 403)
            action = u.path.rsplit("/", 1)[-1]
            if action == "open":
                idx = int(body.get("idx"))
                if not 0 <= idx < len(DRAMS):
                    return self.send_json({"error": "bad dram"}, 400)
                STATE["current"] = idx
                STATE["phase"] = "open"
                if idx in STATE["revealed"]:
                    STATE["revealed"].remove(idx)
            elif action == "reveal":
                if STATE["current"] is None:
                    return self.send_json({"error": "no dram open"}, 400)
                if STATE["current"] not in STATE["revealed"]:
                    STATE["revealed"].append(STATE["current"])
                cur = STATE["current"]
                answered = STATE["answers"].get(str(cur), {})
                for ppid, pl in STATE["players"].items():
                    if catchup_pending(ppid) and ppid not in answered and cur not in pl.get("catchup", []):
                        pl["catchup"].append(cur)
                STATE["phase"] = "revealed"
            elif action == "pairing":
                if STATE["current"] is None or STATE["current"] not in STATE["revealed"]:
                    return self.send_json({"error": "Reveal the answers first"}, 400)
                STATE["phase"] = "pairing"
            elif action == "final":
                STATE["phase"] = "final"
            elif action == "lobby":
                STATE["phase"] = "lobby"
                STATE["current"] = None
            elif action == "kick":
                pid = str(body.get("pid"))
                STATE["players"].pop(pid, None)
                for a in STATE["answers"].values():
                    a.pop(pid, None)
            elif action == "reset":
                key = STATE["host_key"]
                STATE.clear()
                STATE.update(fresh_state())
                STATE["host_key"] = key
            else:
                return self.send_json({"error": "unknown action"}, 400)
            save_state()
            return self.send_json({"ok": True})


def main():
    ip = local_ip()
    with LOCK:
        save_state()
    try:
        srv = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    except OSError as e:
        print(f"Could not start on port {PORT}: {e}\nIs the game already running in another window?")
        sys.exit(1)
    host_url = f"http://localhost:{PORT}/host"
    print("\n  🥃  Pedro's Whisky Tasting is running!\n")
    print(f"  Host screen (this computer):  {host_url}")
    print(f"  Guests join at:               http://{ip}:{PORT}/")
    print(f"  Host from another device:     http://{ip}:{PORT}/host?key={STATE['host_key']}")
    print("\n  Keep this window open during the party. Press Ctrl+C to stop.\n")
    if "--no-browser" not in sys.argv:
        threading.Timer(1.0, lambda: webbrowser.open(host_url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\n  Stopped. Scores are saved in state.json.\n")


if __name__ == "__main__":
    main()
