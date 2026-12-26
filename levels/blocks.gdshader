// Shared look for every box in a battlefield: flat colour, grime, lit windows
// and neon. One material and one MultiMesh draw the whole city in one call.
shader_type spatial;

// 1 while the gunship's thermal camera is on: lamps and colours give off no heat, so they turn grey and dim.
uniform float cold : hint_range(0.0, 1.0) = 0.0;

// Position on the box in metres, measured from its centre.
varying vec3 local_metres;
// Face direction before rotation, used to pick which two axes windows use.
varying flat vec3 local_normal;
// Different per box, so no two buildings light the same windows.
varying flat float seed;
// x: share of windows that are lit, 0 to 1. y: neon strength of the whole box.
varying flat vec2 look;

// p: any 3D point. Returns a repeatable random number from 0 to 1.
float hash(vec3 p) {
	p = fract(p * 0.1031);
	p += dot(p, p.yzx + 33.33);
	return fract((p.x + p.y) * p.z);
}

void vertex() {
	// scale: box size in metres, because the mesh itself is 1 x 1 x 1.
	vec3 scale = vec3(length(MODEL_MATRIX[0].xyz), length(MODEL_MATRIX[1].xyz), length(MODEL_MATRIX[2].xyz));
	local_metres = VERTEX * scale;
	local_normal = NORMAL;
	seed = floor(hash(floor(MODEL_MATRIX[3].xyz)) * 97.0);
	look = INSTANCE_CUSTOM.xy;
}

void fragment() {
	// base: the box colour with blocky grime on it.
	vec3 base = COLOR.rgb;
	base *= 0.8 + 0.3 * hash(floor(local_metres * 0.5) + seed);
	ALBEDO = base;
	ROUGHNESS = 0.85;
	EMISSION = COLOR.rgb * look.y;
	// Roofs and floors have no windows.
	if (look.x > 0.0 && abs(local_normal.y) < 0.5) {
		// wall: metres along the wall, and metres up.
		vec2 wall = vec2(abs(local_normal.x) > 0.5 ? local_metres.z : local_metres.x, local_metres.y);
		// grid: the same, counted in windows of 3 x 3.5 m.
		vec2 grid = wall / vec2(3.0, 3.5);
		// inside: position within one window cell, 0 to 1.
		vec2 inside = fract(grid);
		// pane: 1 on the glass, 0 on the wall around it.
		float pane = step(0.2, inside.x) * step(inside.x, 0.8) * step(0.3, inside.y) * step(inside.y, 0.75);
		// blur: fades single windows to their average when they get too small to draw.
		float blur = smoothstep(0.25, 0.8, max(fwidth(grid.x), fwidth(grid.y)));
		pane = mix(pane, 0.27, blur);
		// dice: random number of this window.
		float dice = hash(vec3(floor(grid), seed + local_normal.x + local_normal.z * 2.0));
		// tint: warm, cyan or magenta light.
		vec3 tint = dice < look.x * 0.5 ? vec3(1.0, 0.6, 0.25) : (dice < look.x * 0.8 ? vec3(0.1, 0.8, 1.0) : vec3(1.0, 0.15, 0.6));
		ALBEDO = mix(ALBEDO, vec3(0.01, 0.015, 0.03), pane * 0.8);
		EMISSION += tint * pane * step(dice, look.x) * 1.3;
	}
	// weights: how much each colour counts for the grey.
	vec3 weights = vec3(0.3, 0.5, 0.2);
	ALBEDO = mix(ALBEDO, vec3(dot(ALBEDO, weights)), cold);
	EMISSION = mix(EMISSION, vec3(dot(EMISSION, weights)) * 0.2, cold);
}
