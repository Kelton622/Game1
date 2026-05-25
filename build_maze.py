"""
10x10 maze builder for Unreal Engine via MCP TCP socket.
Protocol: {"type": command, "params": {...}}  — reconnect per command.
"""
import socket
import json
import time
import random

HOST = "127.0.0.1"
PORT = 55557
CELL = 200
WALL_H = 200
WALL_T = 20

def send(command: str, params: dict):
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(30)
    sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    sock.connect((HOST, PORT))
    try:
        msg = json.dumps({"type": command, "params": params})
        sock.sendall(msg.encode("utf-8"))
        chunks = []
        while True:
            chunk = sock.recv(4096)
            if not chunk:
                break
            chunks.append(chunk)
            try:
                json.loads(b"".join(chunks).decode("utf-8"))
                break
            except json.JSONDecodeError:
                continue
        return json.loads(b"".join(chunks).decode("utf-8"))
    finally:
        sock.close()

def spawn_wall(name: str, x: float, y: float, sx: float, sy: float) -> bool:
    r = send("spawn_actor", {
        "name": name,
        "type": "CUBE",
        "location": [x, y, WALL_H / 2],
        "rotation": [0.0, 0.0, 0.0],
    })
    time.sleep(0.05)
    ok = r.get("status") == "success" or "name" in r
    if not ok:
        print(f"  WARN spawn {name}: {r}")
        return False
    r2 = send("set_actor_transform", {
        "name": name,
        "scale": [sx, sy, WALL_H / 100],
    })
    time.sleep(0.05)
    return True

# ── Maze generation (DFS, seed 42) ───────────────────────────────────────────
N = 10
random.seed(42)

h_walls = [[True] * N for _ in range(N + 1)]
v_walls = [[True] * (N + 1) for _ in range(N)]
visited = [[False] * N for _ in range(N)]

def carve(r, c):
    visited[r][c] = True
    dirs = [(0,1),(0,-1),(1,0),(-1,0)]
    random.shuffle(dirs)
    for dr, dc in dirs:
        nr, nc = r+dr, c+dc
        if 0<=nr<N and 0<=nc<N and not visited[nr][nc]:
            if   dr== 1: h_walls[r+1][c] = False
            elif dr==-1: h_walls[r][c]   = False
            elif dc== 1: v_walls[r][c+1] = False
            else:        v_walls[r][c]   = False
            carve(nr, nc)

carve(0, 0)
h_walls[0][5] = False   # entrance
h_walls[N][4] = False   # exit

HS = CELL / 100
HT = WALL_T / 100

walls = []
for r in range(N+1):
    for c in range(N):
        if h_walls[r][c]:
            tag = "B" if r==0 or r==N else "I"
            walls.append((f"MZ_HW_{tag}_{r:02d}_{c:02d}", c*CELL+CELL/2, r*CELL, HS, HT))

for r in range(N):
    for c in range(N+1):
        if v_walls[r][c]:
            tag = "B" if c==0 or c==N else "I"
            walls.append((f"MZ_VW_{tag}_{r:02d}_{c:02d}", c*CELL, r*CELL+CELL/2, HT, HS))

print(f"Total walls: {len(walls)}")

# ── Ping ──────────────────────────────────────────────────────────────────────
print("Pinging editor...")
try:
    resp = send("get_actors_in_level", {})
    actors = resp.get("result", resp).get("actors", [])
    print(f"OK — {len(actors)} actors in level")
except Exception as e:
    print(f"ERROR: {e}")
    raise SystemExit(1)

# ── Delete old walls ──────────────────────────────────────────────────────────
print("Deleting old wall actors...")
deleted = 0
for a in actors:
    name = a.get("name", "") if isinstance(a, dict) else str(a)
    if name.startswith("HW_") or name.startswith("VW_"):
        try:
            send("delete_actor", {"name": name})
            deleted += 1
            time.sleep(0.03)
        except Exception as e:
            print(f"  WARN delete {name}: {e}")
print(f"Deleted {deleted} old walls.")

# ── Spawn new walls ───────────────────────────────────────────────────────────
print("Spawning cube walls...")
ok = fail = 0
for i, (name, x, y, sx, sy) in enumerate(walls):
    try:
        if spawn_wall(name, x, y, sx, sy):
            ok += 1
        else:
            fail += 1
    except Exception as e:
        print(f"  ERROR {name}: {e}")
        fail += 1
        time.sleep(0.5)
    if (i+1) % 20 == 0:
        print(f"  {i+1}/{len(walls)} ({fail} failures)")

print(f"\nDone!  {ok} walls,  {fail} failures.")
print(f"Entrance: top edge X=1100 (col 5)   Exit: bottom edge X=900 (col 4)")
