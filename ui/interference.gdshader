shader_type canvas_item;
// Jammed radio link: torn rows, split colours and static over the 3D view.
// It copies the screen, so the HUD hides this node whenever the link is clean.

// Jamming at the drone: 0 is a clean link, 1 is signal lost.
uniform float strength : hint_range(0.0, 1.0) = 0.0;
// The 3D view already drawn behind this node.
uniform sampler2D screen : hint_screen_texture, repeat_disable, filter_linear;

// Cheap random number from 0 to 1. p: any position; the same p gives the same number.
float hash(vec2 p) {
	return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453);
}

void fragment() {
	// tick: changes 10 times a second, so the picture crackles without strobing.
	float tick = floor(mod(TIME, 60.0) * 10.0);
	// row: the horizontal band this pixel is in, out of 48.
	float row = floor(SCREEN_UV.y * 48.0);
	// torn: 1 when this band is displaced on this tick.
	float torn = step(1.0 - strength * 0.45, hash(vec2(row, tick)));
	// uv: where to read the picture, shifted sideways in torn bands.
	vec2 uv = SCREEN_UV;
	uv.x += torn * (hash(vec2(tick, row)) - 0.5) * 0.2 * strength;
	// split: how far the red and blue pictures drift apart.
	float split = 0.008 * strength;
	// feed: the damaged picture.
	vec3 feed = vec3(
		texture(screen, uv + vec2(split, 0.0)).r,
		texture(screen, uv).g,
		texture(screen, uv - vec2(split, 0.0)).b);
	// snow: grey static in blocks of three pixels.
	float snow = hash(floor(FRAGCOORD.xy / 3.0) + tick);
	COLOR = vec4(mix(feed, vec3(snow * 0.6), strength * strength * 0.7), 1.0);
}
