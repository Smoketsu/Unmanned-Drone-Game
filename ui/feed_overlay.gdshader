shader_type canvas_item;
// Always-on camera-feed look: scanlines, dark corners and a red damage edge.
// It never reads the screen back, so it stays cheap in the browser.

// How strongly the edges glow red after a hit: 0 is none, 1 is a fresh hit.
uniform float damage : hint_range(0.0, 1.0) = 0.0;

void fragment() {
	// edge: 0 in the middle of the screen, about 1 in the corners.
	float edge = smoothstep(0.35, 0.8, distance(UV, vec2(0.5)));
	// line: faint dark stripes, one every four screen pixels.
	float line = step(2.0, mod(FRAGCOORD.y, 4.0)) * 0.07;
	// red: the share of the pixel taken by the damage glow.
	float red = edge * damage;
	COLOR = vec4(vec3(1.0, 0.05, 0.15) * red, clamp(line + edge * 0.45 + red * 0.4, 0.0, 0.85));
}
