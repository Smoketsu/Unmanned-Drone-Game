class_name TiltAim
## Gyro aiming in the browser. Turning the phone turns the view by the same
## motion times a gain, like most phone shooters, so there is no centre position
## to calibrate: hold the phone however is comfortable.
##
## Godot's Input.get_gyroscope() does not work in web builds, so the sensor is
## read with JavaScript through the browser's devicemotion event.

## Gain names and values the button steps through. The value is how many degrees
## the view turns per degree the phone turns; 0 ignores the sensor.
const LEVELS: Array[Dictionary] = [
	{"name": "NORMAL", "gain": 2.5},
	{"name": "HIGH", "gain": 4.0},
	{"name": "LOW", "gain": 1.5},
	{"name": "OFF", "gain": 0.0},
]

## Runs once in the page and creates window.droneTilt, whose fields are:
##   state: "off", "asking" (permission prompt open), "waiting" (listening, no
##     data yet), "on", "blocked" (refused) or "missing" (no gyro in the device).
##   armed: true when the next finger lift should ask for permission. iPhones only
##     show the prompt from inside a real touch event, and Godot handles touches
##     later than that, so the page has to ask by itself.
##   right, up: degrees the phone has turned since Godot last read and zeroed them.
##   last: time of the previous sensor event in milliseconds.
## rotationRate is in degrees per second around the phone's own axes in portrait:
## alpha is x (to the right), beta is y (to the top), gamma is z (out of the screen).
const SCRIPT: String = """
if (!window.droneTilt) {
	const tilt = window.droneTilt = {state: 'off', armed: false, right: 0, up: 0, last: 0};
	// event: one reading of the motion sensors.
	const read = (event) => {
		const rate = event.rotationRate;
		if (!rate || rate.alpha === null || rate.beta === null || rate.gamma === null) return;
		tilt.state = 'on';
		// seconds: time since the last reading; capped so a pause never becomes a jump.
		const seconds = Math.min((event.timeStamp - tilt.last) / 1000, 0.1);
		tilt.last = event.timeStamp;
		// Below this many degrees per second it is only sensor noise.
		if (Math.hypot(rate.alpha, rate.beta, rate.gamma) < 0.6) return;
		// turned: how far the page is rotated from portrait, in radians. window.orientation
		// comes first because it means the same thing on iPhone and Android.
		const degrees = window.orientation ?? (screen.orientation ? screen.orientation.angle : 0);
		const turned = degrees * Math.PI / 180;
		// screenX, screenY: the same rotation around the axes of the page as the player sees it.
		const screenX = rate.alpha * Math.cos(turned) - rate.beta * Math.sin(turned);
		const screenY = rate.alpha * Math.sin(turned) + rate.beta * Math.cos(turned);
		tilt.up += screenX * seconds;
		// Turning the phone and rolling it like a steering wheel both steer.
		tilt.right -= (screenY + rate.gamma) * seconds;
	};
	const listen = () => {
		tilt.state = 'waiting';
		window.addEventListener('devicemotion', read);
		setTimeout(() => { if (tilt.state === 'waiting') tilt.state = 'missing'; }, 2000);
	};
	window.addEventListener('touchend', () => {
		if (!tilt.armed) return;
		tilt.armed = false;
		// motion: the event class, absent when the page is not served over HTTPS.
		const motion = window.DeviceMotionEvent;
		if (!motion) { tilt.state = 'missing'; return; }
		if (!motion.requestPermission) { listen(); return; }
		tilt.state = 'asking';
		motion.requestPermission().then(
			(answer) => { if (answer === 'granted') listen(); else tilt.state = 'blocked'; },
			() => { tilt.state = 'blocked'; });
	}, true);
}
"""

## Index into LEVELS of the gain in use.
static var level: int = 0
## window.droneTilt, or null outside the browser.
static var page: JavaScriptObject = null


## Creates the page side. Call once at startup; does nothing outside the browser.
static func setup() -> void:
	if OS.has_feature("web") and page == null:
		JavaScriptBridge.eval(SCRIPT, true)
		page = JavaScriptBridge.get_interface("droneTilt")


## Handles the tilt button. Call when the finger goes down, not when it lifts, so
## that the page is armed before the lift. Asks for the sensor, or changes the gain
## when it already runs.
static func press() -> void:
	if page == null:
		return
	if page.state == "on":
		level = (level + 1) % LEVELS.size()
	elif page.state != "asking" and page.state != "waiting":
		page.armed = true


## Returns the text for the tilt button.
static func label() -> String:
	# state: what the page last reported.
	var state: String = page.state if page else "missing"
	match state:
		"on":
			return "TILT AIM: %s" % LEVELS[level]["name"]
		"asking", "waiting":
			return "TILT AIM: WAITING"
		"blocked":
			return "TILT AIM: BLOCKED BY BROWSER"
		"missing":
			return "TILT AIM: NO GYRO FOUND"
	return "TILT AIM: TAP TO TURN ON"


## Returns the radians to turn the view since the last call, x right and y up.
static func take() -> Vector2:
	if page == null or page.state != "on":
		return Vector2.ZERO
	# turned: degrees the phone has turned.
	var turned: Vector2 = Vector2(page.right, page.up)
	page.right = 0.0
	page.up = 0.0
	return turned * deg_to_rad(LEVELS[level]["gain"])
