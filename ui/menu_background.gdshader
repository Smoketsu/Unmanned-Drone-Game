shader_type canvas_item;
// Menu backdrop: a neon grid running to a horizon under a dark sky.

// Colour of the grid lines.
uniform vec3 grid_colour : source_color = vec3(0.1, 0.85, 1.0);
// Colour of the glow at the horizon.
uniform vec3 glow_colour : source_color = vec3(1.0, 0.1, 0.55);

void fragment() {
	// below: distance under the horizon line; negative in the sky.
	float below = UV.y - 0.62;
	// colour: the finished pixel, starting from near-black blue plus the glow.
	vec3 colour = vec3(0.012, 0.01, 0.035) + glow_colour * 0.3 * exp(-abs(below) * 14.0);
	if (below > 0.0) {
		// depth: how far away this part of the floor is.
		float depth = 0.12 / (below + 0.004);
		// floor_pos: position on the floor in grid squares, sliding toward the viewer.
		vec2 floor_pos = vec2((UV.x - 0.5) * depth * 14.0, depth * 3.0 + TIME * 0.4);
		// near_line: distance to the closest grid line on each axis, 0 to 0.5.
		vec2 near_line = 0.5 - abs(fract(floor_pos) - 0.5);
		// width: line thickness in squares, wider far away so lines don't shimmer.
		vec2 width = fwidth(floor_pos) * 1.5;
		// lines: 1 on a grid line, fading to 0 beside it.
		vec2 lines = 1.0 - smoothstep(vec2(0.0), width, near_line);
		colour += grid_colour * max(lines.x, lines.y) * 0.5 * smoothstep(0.0, 0.2, below);
	}
	COLOR = vec4(colour, 1.0);
}
