"""Ask OpenAI's Astra for a 3D model and save it where the Godot project can use it.

    python tools/astra/astra.py jammer_tower "Cyberpunk jamming mast, 9 m tall" --tris 6000
    python tools/astra/astra.py jammer_tower --change "Make the dishes larger"
    python tools/astra/astra.py soldier_sniper "Sniper in a hooded cloak" --kind soldier --tris 2900 --size 512

Astra cannot output a mesh. It writes a Blender script, build.py runs that script and takes
pictures, and Astra then looks at the pictures and corrects its own work. See README.md.

Requests use the ChatGPT plan signed in to Codex. Add --via api to use a billed OpenAI API key.
"""
import argparse
import base64
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

import soldier

HERE = Path(__file__).resolve().parent            # tools/astra
REPO = HERE.parent.parent                         # repository root
ART = REPO / "assets/models"                      # finished models that Godot imports
SAVED = HERE / "models"                           # per model: Astra's script, a picture and the request record
API = "https://api.openai.com/v1/responses"       # OpenAI Responses endpoint
MODEL = "gpt-6.3-astra"                           # Astra version, override with --model
BUILD_LIMIT = 1800                                # seconds one Blender build may take
REPLY_LIMIT = 1800                                # seconds to wait for one Astra reply

# The rules Astra must follow so every model arrives at the right size, facing and format.
# {tris} is the triangle budget for the whole model.
RULES = """You make game models for a cyberpunk FPV combat drone game set on a ruined corporate
battlefield in 2091 (Godot 4, WebGL, seen while flying past at speed and from about 5 m).
Art direction: near-future military hardware, hard-surface, believable engineering. Scorched and chipped
armour, exposed cables and hydraulics, grime and rust streaks, dark gunmetal with one restrained accent
colour and a few small neon lights. Strong readable silhouette, never toy-like.
Never model lettering, numbers, logos, labels, signs, stickers or gauge faces, not raised, cut in or as separate
pieces. Leave a clean, flat place for them, because the game lays flat decals there. Painted stripes and bands
belong in the material, never in the shape.
Write one complete Blender 5.3 Python script that builds the requested object.

Hard rules:
- Reply with exactly one ```python code block holding the whole script, never a fragment.
- The scene starts empty. Only create objects, meshes, curves, modifiers and materials.
- Import only bpy, bmesh, mathutils, math and random. No files, network, rendering, export,
  lights or cameras. Seed random.
- Metres at true real-world size, Z up. The front faces -Y. The base rests on z=0, centred on x=0, y=0.
- At most {tris} triangles in total after modifiers. Spend them on silhouette.
- Every surface must have correct outward normals. Give thin sheets real thickness.
- Every mesh needs a material whose surface is a single Principled BSDF. Only Base Color,
  Metallic, Roughness, Normal and Emission Color are kept: they are baked to textures. Procedural nodes are
  welcome for wear, grain, rust and soot. No transparency, displacement or mix shaders.
- A part that glows gets its own material with Emission Color set and Emission Strength 1. All other
  materials keep Emission Strength 0.
- Do not unwrap UVs. All objects but moving parts are joined into one mesh with one texture set after your script runs.
- Only when the request asks for a moving part: name that one object Move_<Part>, for example
  Move_Lid, with its object origin on the hinge. It stays a separate child on the same texture.
  Overlap it with the body so no gap opens when it turns. To let one moving part carry another,
  set the carried object's parent to the carrying object, and keep both unrotated.
- Prefer bmesh and bpy.data over bpy.ops where practical. The script runs without a window.
"""

# Extra rules for --kind soldier. {joints} is the table from soldier.py.
SOLDIER = """
This model is a human soldier who will be animated on a fixed skeleton, up to 40 at once on screen, seen from 5 to 60 m.
He is a real adult human of normal proportions in cyberpunk battle gear: 1.80 m tall, head 0.23 m high without helmet.
Model him in exactly this pose: standing, facing -Y, left foot forward, weapon at the right shoulder, aiming along -Y.
His right side is -X. The joints are at these points in metres:
{joints}
- These rules replace the naming rule above. Every object belongs to one bone and is named Bone_<bone> or
  Bone_<bone>_<anything>, for example Bone_Chest and Bone_Chest_Pouch. Use every bone in the table at least once.
- The bones: Hips is the pelvis up to Spine. Spine is the belly up to Chest. Chest is the ribcage, shoulders and
  backpack. Head is neck, head and helmet. UpperArm runs from its own joint to ForeArm, ForeArm to Hand, and Hand is the
  gripping fist beyond the wrist joint. Thigh runs from its own joint to Shin, Shin to Foot, Foot is the boot below the ankle joint.
- Build each limb piece as a tapered tube between its two joint points, and let it run 0.03 m past each joint into its
  neighbour with a rounded end, so no gap opens at an elbow, knee, shoulder or hip that bends by 100 degrees.
  Boot soles rest flat on z=0 and point to -Y.
- The whole weapon is Bone_Weapon. Its barrel is parallel to Y on the line x=-0.13, z=1.43. The stock touches the front
  of the right shoulder at y=-0.08. The right fist closes round a grip at (-0.13, -0.31, 1.34), and the left
  fist holds it from below at (-0.10, -0.48, 1.36). The sights sit at z=1.58 in front of the right eye.
- Nothing on the back reaches past y=0.20, and nothing but the weapon is wider than 0.33 m from x=0.
- Bright, readable accent: a visor or lamp that glows, so that a pilot spots him from 60 m away.
- Few, large shapes. Spend nothing on fingers, buckles or bolts.
"""

REVIEW = """The build worked. Measurements: {stats}
The picture shows the finished game model: {views}.
Compare it with the request like a strict art lead: proportions, missing or floating parts,
holes, wrong scale, flat or noisy materials. If it is ready to ship, reply with only the word DONE.
Otherwise reply with the whole corrected script."""


def rules(args):
    """Return Astra's standing rules for this model. args: command line options."""
    return RULES.format(tris=args.tris) + (SOLDIER.format(joints=soldier.describe()) if args.kind == "soldier" else "")


def call(url, body=None):
    """Send one OpenAI request and return its JSON. body: dict to POST, or None to GET."""
    # The cloud environment swaps in the real key, so a placeholder is enough there.
    key = os.environ.get("OPENAI_API_KEY", "sk-placeholder")
    request = urllib.request.Request(url, data=json.dumps(body).encode() if body else None, headers={
        "Authorization": "Bearer " + key, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=120) as reply:
            return json.load(reply)
    except urllib.error.HTTPError as error:
        sys.exit(f"OpenAI refused the request ({error.code}): {error.read().decode(errors='replace')[:600]}")


def codex_env():
    """Return the environment for Codex without API keys, so it can only use the saved sign-in."""
    return {k: v for k, v in os.environ.items() if k.upper() not in ("OPENAI_API_KEY", "CODEX_API_KEY")}


def find_codex():
    """Return the path of the Codex program, which is needed to isolate Blender on either route."""
    codex = shutil.which("codex")                 # finds codex.cmd on Windows too
    if not codex:
        sys.exit("Codex is not installed. Run: npm install -g @openai/codex")
    return codex


def require_plan(codex):
    """Stop unless Codex is signed in with ChatGPT. codex: path of the Codex program."""
    status = subprocess.run([codex, "login", "status"], env=codex_env(), capture_output=True,
                            text=True, encoding="utf-8", errors="replace")
    if "ChatGPT" not in status.stdout + status.stderr:
        # An API key saved in Codex would be billed, so do not use it silently.
        sys.exit("Codex is not signed in with ChatGPT. Run: codex login")


def ask_plan(content, previous, args, usage):
    """Same job as ask_api, through Codex and the ChatGPT plan. previous: Codex session id or None."""
    with tempfile.TemporaryDirectory() as desk:   # empty working folder, so Codex sees no project files
        answer = Path(desk) / "answer.txt"        # Codex writes its last message here
        command = [args.codex, "exec"] + (["resume", previous] if previous else []) + [
            "--json", "--skip-git-repo-check", "--ignore-user-config", "--disable", "shell_tool",
            "-m", args.model, "-c", f'model_reasoning_effort="{args.effort}"', "-c", 'sandbox_mode="read-only"']
        words = [] if previous else [rules(args),
                                     "Answer in your reply only. Do not run commands or write files."]
        for number, part in enumerate(content):   # number keeps the picture file names apart
            if part["type"] == "input_text":
                words.append(part["text"])
            else:
                kind, data = part["image_url"].split(",", 1)  # "data:image/png;base64" and the picture itself
                picture = Path(desk) / f"picture{number}.{kind[11:].split(';')[0]}"
                picture.write_bytes(base64.b64decode(data))
                command += ["-i", str(picture)]
        command += ["-o", str(answer), "-"]       # "-" reads the message from standard input
        try:
            run = subprocess.run(command, input="\n\n".join(words), cwd=desk, env=codex_env(), capture_output=True,
                                 text=True, encoding="utf-8", errors="replace", timeout=REPLY_LIMIT)
        except subprocess.TimeoutExpired:
            sys.exit(f"Astra did not answer within {REPLY_LIMIT} s.")
        events = [json.loads(line) for line in run.stdout.splitlines() if line.startswith("{")]
        done = next((e for e in events if e["type"] == "turn.completed"), None)  # present only on success
        if run.returncode or not done or not answer.exists():
            problems = [str(e.get("message") or e.get("error")) for e in events if e["type"] in ("error", "turn.failed")]
            sys.exit("Codex stopped: " + ("\n".join(problems[-2:]) or run.stderr[-600:]))
        usage["input"] += done["usage"]["input_tokens"]
        usage["output"] += done["usage"]["output_tokens"]
        session = next((e["thread_id"] for e in events if e["type"] == "thread.started"), previous)
        return session, answer.read_text(encoding="utf-8")


def ask_api(content, previous, args, usage):
    """Send Astra one message through the billed API and wait for the answer.

    content: list of Responses API input parts (text and images)
    previous: id of the earlier reply this continues, or None for a new conversation
    args: command line options
    usage: running {"input": n, "output": n} token totals, updated here
    Returns (reply id, reply text).
    """
    reply = call(API, {
        "model": args.model, "instructions": rules(args),
        "input": [{"role": "user", "content": content}], "previous_response_id": previous,
        "reasoning": {"effort": args.effort}, "max_output_tokens": 60000,
        "background": True})  # background: long answers would outlive a single connection
    deadline = time.time() + REPLY_LIMIT          # clock time at which we give up
    while reply["status"] in ("queued", "in_progress"):
        if time.time() > deadline:
            sys.exit(f"Astra did not answer within {REPLY_LIMIT} s (response {reply['id']}).")
        time.sleep(5)
        try:
            reply = call(f"{API}/{reply['id']}")
        except (urllib.error.URLError, TimeoutError) as error:
            print("  connection dropped, checking again:", error)
    spent = reply.get("usage") or {}              # tokens billed for this reply
    usage["input"] += spent.get("input_tokens", 0)
    usage["output"] += spent.get("output_tokens", 0)
    if reply["status"] != "completed":
        sys.exit(f"Astra stopped early: {reply.get('error') or reply.get('incomplete_details')}")
    return reply["id"], "".join(part.get("text", "") for item in reply["output"]
                                if item["type"] == "message" for part in item["content"])


def script_in(answer):
    """Return the Python script inside Astra's answer, or None when there is none."""
    blocks = re.findall(r"```(?:python)?\s*\n(.*?)```", answer, re.S)
    return max(blocks, key=len) if blocks else None


def isolated(codex, folder, command):
    """Wrap command so Codex's sandbox runs it without network or access to personal files.

    codex: path of the Codex program; folder: the only folder the command may write; command: argument list
    """
    program = Path(codex)
    # npm keeps Codex's own files beside codex.cmd on Windows and behind the codex link elsewhere.
    package = (program.parent / "node_modules/@openai" if os.name == "nt" else program.resolve().parents[2])
    # Readable: build.py, soldier.py, this Python with bpy, and the sandbox program. Everything else is refused.
    access = {":minimal": "read", str(folder): "write"}
    for path in (HERE / "build.py", HERE / "soldier.py", sys.prefix, sys.base_prefix, package):
        access.setdefault(str(Path(path).resolve()), "read")
    table = ", ".join(f"{json.dumps(path)} = {json.dumps(right)}" for path, right in access.items())
    return [codex, "sandbox", "-c", f"permissions.astra.filesystem={{ {table} }}",
            "-c", "permissions.astra.network={ enabled = false }", "-P", "astra", "-C", str(folder), "--", *command]


def build(script, name, folder, args):
    """Run one Astra script through Blender, cut off from personal files and the network.

    script: Astra's Python source; name: model name; folder: empty folder for the output
    Returns (stats dict, None) on success or (None, error text) on failure.
    """
    source = folder / f"{name}.py"                # script file handed to build.py
    source.write_text(script, encoding="utf-8")
    # Model-written code gets no API key: only the variables a program needs to start.
    safe = {k: v for k, v in os.environ.items() if k.upper() in (
        "PATH", "PATHEXT", "SYSTEMROOT", "SYSTEMDRIVE", "COMSPEC", "TEMP", "TMP", "HOME", "LANG",
        "USERPROFILE", "APPDATA", "LOCALAPPDATA", "PROGRAMDATA", "CODEX_HOME")}
    # A private file in the home folder. build.py refuses to run the script if it can open this.
    handle, canary = tempfile.mkstemp(prefix=".astra-canary-", dir=Path.home())
    os.close(handle)
    try:
        run = subprocess.run(isolated(args.codex, folder, [
                                 sys.executable, str(HERE / "build.py"), str(source), str(folder), name,
                                 str(args.tris), str(args.size), canary, args.kind]),
                             cwd=folder, env=safe, capture_output=True, text=True, encoding="utf-8",
                             errors="replace", timeout=BUILD_LIMIT)
    except subprocess.TimeoutExpired:
        return None, f"The build took longer than {BUILD_LIMIT} s. Simplify it."
    finally:
        os.unlink(canary)
    if "ISOLATED" not in run.stdout:              # printed by build.py once its own checks pass
        sys.exit("Blender could not be isolated, so Astra's script was not run.\n" + (run.stderr or run.stdout)[-1500:])
    if any(path.is_symlink() for path in folder.iterdir()):
        sys.exit("Astra's script made a link to another file. Nothing was saved.")
    stats = folder / "stats.json"                 # written last by build.py, so it marks success
    if run.returncode or not stats.exists():
        return None, (run.stderr or run.stdout)[-3000:]
    return json.loads(stats.read_text()), None


def text(words):
    """Wrap words as a Responses API text part."""
    return {"type": "input_text", "text": words}


def image(path):
    """Wrap a picture file as a Responses API image part. path: a .png, .jpg or .jpeg file."""
    kind = {".png": "png", ".jpg": "jpeg", ".jpeg": "jpeg"}.get(path.suffix.lower())
    if not kind:
        sys.exit(f"{path} is not a .png or .jpg picture.")
    return {"type": "input_image", "image_url": f"data:image/{kind};base64," + base64.b64encode(path.read_bytes()).decode()}


def main():
    cli = argparse.ArgumentParser(description="Ask Astra for a 3D model.")
    cli.add_argument("name", help="model and file name, small letters, digits and _, e.g. jammer_tower")
    cli.add_argument("request", nargs="?", help="what to make, with real dimensions")
    cli.add_argument("--change", help="change an existing model instead of starting again")
    cli.add_argument("--picture", type=Path, action="append", default=[], metavar="FILE",
                     help="reference picture to show Astra, .png or .jpg, may be repeated")
    cli.add_argument("--tris", type=int, help="triangle budget (default 8000, or the saved one)")
    cli.add_argument("--size", type=int, help="texture width in pixels (default 1024, or the saved one)")
    cli.add_argument("--kind", choices=["prop", "flyer", "soldier"],
                     help="prop: origin at the base (default). flyer: origin in the middle, for drones and guns. "
                          "soldier: a person with the skeleton and animations of soldier.py")
    cli.add_argument("--rounds", type=int, default=2, help="how many times Astra may review its pictures")
    cli.add_argument("--effort", default="medium", choices=["low", "medium", "high", "xhigh", "max"])
    cli.add_argument("--model", default=MODEL)
    cli.add_argument("--via", default="plan", choices=["plan", "api"],
                     help="plan: your ChatGPT plan through Codex. api: a billed OpenAI API key")
    args = cli.parse_args()
    if not re.fullmatch(r"[a-z][a-z0-9_]*", args.name):
        cli.error("name must be small letters, digits and _ only")
    if bool(args.request) == bool(args.change):
        cli.error("give either a request or --change")

    record_file = SAVED / f"{args.name}.json"     # request record from the last successful run
    old = json.loads(record_file.read_text(encoding="utf-8")) if record_file.exists() else None
    if args.request and old:
        cli.error(f"{args.name} already exists. Use --change or another name.")
    if args.change and not old:
        cli.error(f"{args.name} does not exist yet.")
    # Settings that a later --change keeps unless it names new ones.
    args.tris = args.tris or (old or {}).get("tris", 8000)
    args.size = args.size or (old or {}).get("size", 1024)
    args.kind = args.kind or (old or {}).get("kind", "prop")
    views = "front-left, back-right, side and top views"      # what the review picture shows
    if args.kind == "soldier":
        views += ", then the same model in the middle of its run, and after its death animation"

    args.codex = find_codex()                     # path of the Codex program
    ask = ask_api                                 # function that talks to Astra
    if args.via == "plan":
        require_plan(args.codex)
        ask = ask_plan
    history = old["requests"] if old else []      # every request made for this model, oldest first
    history = history + [args.change or args.request]
    usage = {"input": 0, "output": 0}
    message = [text(f"Make this object, named {args.name}: {args.request}")]
    if args.change:
        saved_script = (SAVED / f"{args.name}.py").read_text(encoding="utf-8")
        message = [text(f"This script builds {args.name}. Requests so far: {history[:-1]}\n"
                        f"```python\n{saved_script}\n```\nChange it as follows and keep the rest: {args.change}")]

    if args.picture:
        message += [text("These pictures are references for style, materials and wear. Follow the request for what to build.")]
        message += [image(path) for path in args.picture]

    previous = None                               # last Astra reply id, keeps the conversation going
    best = None                                   # (script, stats, folder) of the newest build that worked
    reviews = fixes = 0                           # picture reviews and failed builds so far
    with tempfile.TemporaryDirectory() as temp:
        while True:
            print("Asking Astra...", flush=True)
            try:
                previous, answer = ask(message, previous, args, usage)
            except (SystemExit, OSError) as error:    # refused, timed out, over the limit or offline
                if not best:
                    raise
                print("Astra could not be reached again, keeping the last version that worked:", error)
                break
            script = script_in(answer)
            if not script and best:
                print("Astra is satisfied." if answer.strip().strip(".") == "DONE" else "Astra sent no script: " + answer[:300])
                break
            folder = Path(temp).resolve() / str(reviews + fixes)
            folder.mkdir()
            print("Building in Blender...", flush=True)
            stats, error = build(script, args.name, folder, args) if script else (None, "No python code block.")
            if error:
                fixes += 1
                print("Build failed:", error.strip().splitlines()[-1], flush=True)
                if fixes > 3:
                    if best:
                        break                     # keep the last version that worked
                    sys.exit("Astra could not produce a working script after 4 tries.")
                message = [text("The build failed. Reply with the whole corrected script.\n" + error)]
                continue
            best = (script, stats, folder)
            print("Built:", stats, flush=True)
            if reviews >= args.rounds:
                break
            reviews += 1
            message = [text(REVIEW.format(stats=stats, views=views)), image(folder / "preview.png")]

        script, stats, folder = best
        target = ART                             # folder inside the Godot project
        target.mkdir(parents=True, exist_ok=True)
        SAVED.mkdir(exist_ok=True)
        (target / f"{args.name}.glb").write_bytes((folder / f"{args.name}.glb").read_bytes())
        (SAVED / f"{args.name}.png").write_bytes((folder / "preview.png").read_bytes())
        (SAVED / f"{args.name}.py").write_text(script, encoding="utf-8")
        record_file.write_text(json.dumps({"requests": history, "tris": args.tris, "size": args.size,
                                           "kind": args.kind, "stats": stats},
                                          indent=2) + "\n", encoding="utf-8")
    print(f"Saved {target.relative_to(REPO)}/{args.name}.glb. Tokens: {usage['input']} in, {usage['output']} out.")


if __name__ == "__main__":
    main()
