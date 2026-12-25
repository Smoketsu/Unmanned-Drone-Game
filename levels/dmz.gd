extends Battlefield
## Korean DMZ, 2095: a winding frozen valley, 900 m long, cut by three fortified
## walls. A crashed satellite lies in the middle. The valley floor is flat at y = 0.

## Half the width of the flat valley floor in metres.
const FLOOR_HALF: float = 34.0
## z of the three walls that cross the valley; each has a gate to fly through.
const WALLS: Array[float] = [260.0, 70.0, -230.0]
## Width of the opening in each wall.
const GATE_WIDTH: float = 24.0
## z of the crashed satellite.
const CRASH_Z: float = -90.0
## Snow and rock colours.
const SNOW: Color = Color(0.55, 0.62, 0.75)
const ROCK: Color = Color(0.16, 0.17, 0.22)

## Bumps on the valley sides.
var noise: FastNoiseLite = FastNoiseLite.new()


func _build() -> void:
	noise.seed = 38
	noise.frequency = 0.02
	sky(Color(0.02, 0.04, 0.1), Color(0.16, 0.3, 0.42), 0.003, Color(0.6, 0.8, 1.0), 0.9, Vector3(-50, -30, 0))
	terrain(Vector2(400, 1000), 5.0, height, ground_color)
	# z: position of the wall being built.
	for z in WALLS:
		_wall(z)
	_crash()
	_roadside()


## z: position along the valley. Returns the x of the valley's middle.
static func middle(z: float) -> float:
	return 45.0 * sin(z / 110.0)


## x, z: ground position. Returns a flat floor with steep, bumpy sides.
func height(x: float, z: float) -> float:
	# side: metres past the edge of the valley floor; closed off at both ends.
	var side: float = maxf(absf(x - middle(z)) - FLOOR_HALF, absf(z) - 445.0)
	if side <= 0.0:
		return 0.0
	return minf(side * 1.3, 75.0) * (1.0 + 0.45 * noise.get_noise_2d(x, z)) + minf(side * 0.3, 8.0) * noise.get_noise_2d(x * 4.0, z * 4.0)


## x, z: ground position. y: height there. Returns snow low down and in patches, rock above.
func ground_color(x: float, z: float, y: float) -> Color:
	return ROCK.lerp(SNOW, clampf(0.75 - y * 0.02 + noise.get_noise_2d(x * 3.0, z * 3.0), 0.0, 1.0))


## A concrete wall across the valley with a neon gate, and cover on its north side.
## z: position along the valley.
func _wall(z: float) -> void:
	# c: middle of the gate at ground level.
	var c: Vector3 = Vector3(middle(z), 0, z)
	# side: left or right of the gate, -1 or 1.
	for side in [-1, 1]:
		box(c + Vector3(side * (GATE_WIDTH * 0.5 + 25), 10, 0), Vector3(50, 24, 5), Color(0.17, 0.18, 0.21), 0.04)
		box(c + Vector3(side * GATE_WIDTH * 0.5, 11, 2.6), Vector3(0.6, 22, 0.4), CYAN, 0.0, 2.5, Vector3.ZERO, false)
		box(c + Vector3(side * (GATE_WIDTH * 0.5 + 25), 21.5, 2.6), Vector3(50, 0.5, 0.3), RED, 0.0, 1.6, Vector3.ZERO, false)
		cover(c + Vector3(side * 8, 0, -14), 180.0, 5.0)
	box(c + Vector3(0, 23.5, 0), Vector3(GATE_WIDTH + 4, 3, 5), Color(0.17, 0.18, 0.21))
	box(c + Vector3(0, 21.8, 2.6), Vector3(GATE_WIDTH, 0.6, 0.4), CYAN, 0.0, 2.5, Vector3.ZERO, false)


## The satellite: a broken body and two torn solar wings, still powered.
func _crash() -> void:
	# c: where it hit the ground.
	var c: Vector3 = Vector3(middle(CRASH_Z), 0, CRASH_Z)
	box(c + Vector3(0, 2.5, 0), Vector3(6, 6, 11), Color(0.3, 0.27, 0.2), 0.0, 0.0, Vector3(18, 30, 10))
	box(c + Vector3(0, 6.2, 0), Vector3(3, 0.6, 3), CYAN, 0.0, 4.0, Vector3(18, 30, 10), false)
	box(c + Vector3(-12, 3.5, 5), Vector3(16, 0.4, 5), Color(0.06, 0.1, 0.3), 0.0, 0.3, Vector3(0, 30, -20))
	box(c + Vector3(13, 1.8, -6), Vector3(14, 0.4, 5), Color(0.06, 0.1, 0.3), 0.0, 0.3, Vector3(8, 30, 14))
	# yaw: direction each piece of cover faces; soldiers there look outward.
	for yaw in [45, 135, 225, 315]:
		cover(c - Basis(Vector3.UP, deg_to_rad(yaw)) * Vector3.BACK * 22.0, yaw, 5.0)


## Bunkers, wrecks and light poles along the valley edges.
func _roadside() -> void:
	# z: position of a pair of light poles; the red one marks the minefield side.
	for z in range(-420, 421, 40):
		box(Vector3(middle(z) - 31, 3, z), Vector3(0.4, 6, 0.4), RED, 0.0, 2.0)
		box(Vector3(middle(z) + 31, 3, z), Vector3(0.4, 6, 0.4), CYAN, 0.0, 2.0)
	# z: position of a flat-topped bunker, 6 m high, on alternating sides. Turrets stand on them.
	for z in [170, 0, -160, -320]:
		box(Vector3(bunker_x(z), 2, z), Vector3(12, 8, 12), Color(0.2, 0.21, 0.24), 0.1)
	for z in [330, 120, -290]:
		model("wreck", Vector3(middle(z) + 24, 0, z), z, Vector3(4, 2.5, 7))


## z: position of a bunker. Returns its x: right side for the ones at z 170 and -160, left for the others.
static func bunker_x(z: float) -> float:
	return middle(z) + (25.0 if z == 170.0 or z == -160.0 else -25.0)
