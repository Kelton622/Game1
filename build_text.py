"""
Builds "BYRON SIMULATOR" in floating pixel-art cube letters above the maze.
Each pixel = one 20x20x20 cube.  Letters are 5 wide x 7 tall.
"""
import socket, json, time

HOST, PORT = "127.0.0.1", 55557
P = 25          # pixel size in UE units
SCALE = P / 100 # cube scale (default cube = 100 units)

def send(command, params):
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(30)
    sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    sock.connect((HOST, PORT))
    try:
        sock.sendall(json.dumps({"type": command, "params": params}).encode())
        chunks = []
        while True:
            c = sock.recv(4096)
            if not c: break
            chunks.append(c)
            try: json.loads(b"".join(chunks)); break
            except: continue
        return json.loads(b"".join(chunks))
    finally:
        sock.close()

def spawn_pixel(name, x, y, z):
    r = send("spawn_actor", {
        "name": name, "type": "CUBE",
        "location": [x, y, z], "rotation": [0,0,0],
    })
    time.sleep(0.04)
    send("set_actor_transform", {"name": name, "scale": [SCALE, SCALE, SCALE]})
    time.sleep(0.04)

# 5×7 pixel font (row 0 = top)
FONT = {
    'B': ["11110","10001","10001","11110","10001","10001","11110"],
    'Y': ["10001","10001","01010","00100","00100","00100","00100"],
    'R': ["11110","10001","10001","11110","11000","10100","10011"],
    'O': ["01110","10001","10001","10001","10001","10001","01110"],
    'N': ["10001","11001","10101","10011","10001","10001","10001"],
    'S': ["01111","10000","10000","01110","00001","00001","11110"],
    'I': ["11111","00100","00100","00100","00100","00100","11111"],
    'M': ["10001","11011","10101","10001","10001","10001","10001"],
    'U': ["10001","10001","10001","10001","10001","10001","01110"],
    'L': ["10000","10000","10000","10000","10000","10000","11111"],
    'A': ["01110","10001","10001","11111","10001","10001","10001"],
    'T': ["11111","00100","00100","00100","00100","00100","00100"],
    ' ': ["00000","00000","00000","00000","00000","00000","00000"],
}

TEXT = "BYRON SIMULATOR"

# Layout: centered over maze (maze is 0-2000 in X, 0-2000 in Y)
LETTER_W  = 5             # pixels wide
LETTER_H  = 7             # pixels tall
COL_GAP   = 1             # pixel gap between letters
SLOT_W    = (LETTER_W + COL_GAP) * P   # units per character slot

total_w   = len(TEXT) * SLOT_W - COL_GAP * P
start_x   = 1000 - total_w // 2        # centered over maze
text_y    = -400                        # in front of maze entrance (Y=0 edge)
text_z    = 550                         # base Z of letters (above 200-unit walls)

# Build pixel list
pixels = []
for ci, ch in enumerate(TEXT):
    rows = FONT.get(ch, FONT[' '])
    lx = start_x + ci * SLOT_W
    for row_idx, row in enumerate(rows):
        z = text_z + (LETTER_H - 1 - row_idx) * P   # row 0 = top = highest Z
        for col_idx, bit in enumerate(row):
            if bit == '1':
                x = lx + col_idx * P
                name = f"TXT_{ci:02d}_{row_idx}_{col_idx}"
                pixels.append((name, float(x), float(text_y), float(z)))

print(f"Pixels to spawn: {len(pixels)}")

# Ping
print("Pinging editor...")
try:
    resp = send("get_actors_in_level", {})
    actors = resp.get("result", resp).get("actors", [])
    print(f"OK — {len(actors)} actors in level")
except Exception as e:
    print(f"ERROR: {e}"); raise SystemExit(1)

# Delete old text actors
old_txt = [a.get("name","") if isinstance(a,dict) else str(a) for a in actors
           if (a.get("name","") if isinstance(a,dict) else str(a)).startswith("TXT_")]
for name in old_txt:
    send("delete_actor", {"name": name}); time.sleep(0.03)
if old_txt: print(f"Deleted {len(old_txt)} old text pixels.")

# Spawn
ok = fail = 0
for i, (name, x, y, z) in enumerate(pixels):
    try:
        spawn_pixel(name, x, y, z)
        ok += 1
    except Exception as e:
        print(f"  ERROR {name}: {e}"); fail += 1; time.sleep(0.5)
    if (i+1) % 30 == 0:
        print(f"  {i+1}/{len(pixels)} ({fail} failures)")

print(f"\nDone! {ok} pixels, {fail} failures.")
print(f"Text floats at Y={text_y}, Z={text_z}–{text_z + (LETTER_H-1)*P}")
