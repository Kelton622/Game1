"""
Creates a WASD-controllable Pawn Blueprint at the maze center (X=1000, Y=1000).
Uses Pawn (not Character) to avoid Character BP threading issues with MCP.
Movement: InputAxis events (MoveForward/MoveRight) + AddMovementInput via FloatingPawnMovement.
Collision: SphereComponent blocks maze walls.
Axis mappings are in DefaultInput.ini (MoveForward W/S, MoveRight D/A).
"""
import socket, json, time, os

HOST, PORT = "127.0.0.1", 55557

def send(command, params, timeout=60):
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(timeout)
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

def ok(r, label):
    if not r:
        print(f"  ERR {label}: no response"); return False
    status = r.get("status")
    result = r.get("result", {})
    error  = r.get("error", "")
    nid    = result.get("node_id") if isinstance(result, dict) else None
    if (status == "success" or
            (isinstance(result, dict) and (result.get("success") or nid)) or
            "already exists" in error):
        print(f"  OK  {label}")
        return True
    print(f"  ERR {label}: {r}"); return False

BP = "MazePlayerBP"
BP_ASSET = r"C:\Users\lepak\Downloads\claude-unreal-mcp\unreal-mcp\MCPGameProject\Content\Blueprints\MazePlayerBP.uasset"

# Delete stale asset so each run starts clean (no duplicate nodes/connections).
if os.path.exists(BP_ASSET):
    os.remove(BP_ASSET)
    time.sleep(0.3)

# ── 1. Ping ───────────────────────────────────────────────────────────────────
print("Pinging editor...")
r = send("get_actors_in_level", {})
actors = r.get("result", r).get("actors", [])
print(f"OK — {len(actors)} actors in level")
time.sleep(0.1)

# ── 2. Remove old MazePlayer actor ───────────────────────────────────────────
for a in actors:
    name = a.get("name","") if isinstance(a, dict) else str(a)
    if name == "MazePlayer":
        send("delete_actor", {"name": name}); time.sleep(0.05)
        print("  Deleted old MazePlayer actor.")

# ── 3. Create Pawn Blueprint ──────────────────────────────────────────────────
print("Creating Pawn Blueprint...")
r = send("create_blueprint", {"name": BP, "parent_class": "Pawn"})
if not ok(r, "create_blueprint"): raise SystemExit(1)
was_fresh = r.get("status") == "success"
if was_fresh:
    print("  Fresh BP created — waiting for UE post-creation processing...")
    time.sleep(20.0)
else:
    time.sleep(0.3)

# ── 4. Add SphereComponent (collision) ───────────────────────────────────────
print("Adding components...")
r = send("add_component_to_blueprint", {
    "blueprint_name": BP, "component_type": "SphereComponent",
    "component_name": "CollisionSphere",
    "location": [0.0, 0.0, 0.0], "rotation": [0.0, 0.0, 0.0],
    "scale": [0.5, 0.5, 0.5]}, timeout=120)
ok(r, "SphereComponent")
time.sleep(0.3)

# FloatingPawnMovement handles WASD physics
r = send("add_component_to_blueprint", {
    "blueprint_name": BP, "component_type": "FloatingPawnMovement",
    "component_name": "MovementComp",
    "location": [0.0, 0.0, 0.0], "rotation": [0.0, 0.0, 0.0],
    "scale": [1.0, 1.0, 1.0]}, timeout=120)
ok(r, "FloatingPawnMovement")
time.sleep(0.1)

# ── 5. Add InputAxis event nodes ──────────────────────────────────────────────
# K2Node_InputAxisEvent auto-registers BindAxis at possession time via
# UInputAxisDelegateBinding, so GetAxisValue returns the correct value each frame.
print("Adding InputAxis event nodes...")

r = send("add_blueprint_input_axis_node", {
    "blueprint_name": BP, "axis_name": "MoveForward",
    "node_position": [-400, -200]}, timeout=120)
if not ok(r, "InputAxis MoveForward"): raise SystemExit(1)
fwd_axis_id = r["result"]["node_id"]; time.sleep(0.1)

r = send("add_blueprint_input_axis_node", {
    "blueprint_name": BP, "axis_name": "MoveRight",
    "node_position": [-400, 200]}, timeout=120)
if not ok(r, "InputAxis MoveRight"): raise SystemExit(1)
right_axis_id = r["result"]["node_id"]; time.sleep(0.1)

# ── 6. Add direction and movement nodes ──────────────────────────────────────
print("Adding function nodes...")

r = send("add_blueprint_function_node", {
    "blueprint_name": BP, "target": "Actor",
    "function_name": "GetActorForwardVector",
    "params": {}, "node_position": [-200, -300]})
if not ok(r, "GetActorForwardVector"): raise SystemExit(1)
fwd_vec_id = r["result"]["node_id"]; time.sleep(0.1)

r = send("add_blueprint_function_node", {
    "blueprint_name": BP, "target": "Pawn",
    "function_name": "AddMovementInput",
    "params": {"bForce": False}, "node_position": [100, -200]})
if not ok(r, "AddMovementInput (fwd)"): raise SystemExit(1)
fwd_move_id = r["result"]["node_id"]; time.sleep(0.1)

r = send("add_blueprint_function_node", {
    "blueprint_name": BP, "target": "Actor",
    "function_name": "GetActorRightVector",
    "params": {}, "node_position": [-200, 100]})
if not ok(r, "GetActorRightVector"): raise SystemExit(1)
right_vec_id = r["result"]["node_id"]; time.sleep(0.1)

r = send("add_blueprint_function_node", {
    "blueprint_name": BP, "target": "Pawn",
    "function_name": "AddMovementInput",
    "params": {"bForce": False}, "node_position": [100, 200]})
if not ok(r, "AddMovementInput (right)"): raise SystemExit(1)
right_move_id = r["result"]["node_id"]; time.sleep(0.1)

# ── 7. Connect nodes ──────────────────────────────────────────────────────────
print("Connecting nodes...")
# InputAxis event "Then" (exec out) → AddMovementInput "execute" (exec in)
# InputAxis event "AxisValue" (float out) → AddMovementInput "ScaleValue" (float in)
# GetActorForward/RightVector "ReturnValue" → AddMovementInput "WorldDirection"
connections = [
    (fwd_axis_id,   "Then",        fwd_move_id,   "execute",       "FwdAxis->FwdMove exec"),
    (fwd_axis_id,   "AxisValue",   fwd_move_id,   "ScaleValue",    "FwdAxis->FwdMove scale"),
    (fwd_vec_id,    "ReturnValue", fwd_move_id,   "WorldDirection","FwdVec->WorldDir"),
    (right_axis_id, "Then",        right_move_id, "execute",       "RightAxis->RightMove exec"),
    (right_axis_id, "AxisValue",   right_move_id, "ScaleValue",    "RightAxis->RightMove scale"),
    (right_vec_id,  "ReturnValue", right_move_id, "WorldDirection","RightVec->WorldDir"),
]
for src_id, src_pin, tgt_id, tgt_pin, label in connections:
    r = send("connect_blueprint_nodes", {
        "blueprint_name": BP,
        "source_node_id": src_id, "source_pin": src_pin,
        "target_node_id": tgt_id, "target_pin": tgt_pin,
    })
    ok(r, f"connect {label}"); time.sleep(0.1)

# ── 8. Set auto-possess and compile ──────────────────────────────────────────
print("Setting pawn properties...")
r = send("set_pawn_properties", {"blueprint_name": BP, "auto_possess_player": "Player0"})
ok(r, "auto_possess Player0"); time.sleep(0.1)

print("Compiling blueprint...")
r = send("compile_blueprint", {"blueprint_name": BP}, timeout=120)
if not ok(r, "compile_blueprint"): raise SystemExit(1)
time.sleep(0.3)

# ── 9. Spawn at maze center ───────────────────────────────────────────────────
# Maze: 10x10 cells, 200 units each → center = (1000, 1000). Walls are 200 tall.
# Spawn at Z=110 so the sphere sits on the floor (sphere radius ≈ 100*0.5=50 units scaled).
print("Spawning player at maze center...")
r = send("spawn_blueprint_actor", {
    "blueprint_name": BP, "actor_name": "MazePlayer",
    "location": [1000.0, 1000.0, 110.0],
    "rotation": [0.0, 0.0, 0.0], "scale": [1.0, 1.0, 1.0],
}, timeout=120)
if not ok(r, "spawn MazePlayer"): raise SystemExit(1)

print("\nDone! Press Play in the editor to walk the maze with WASD.")
