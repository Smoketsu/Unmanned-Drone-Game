shader_type canvas_item;
// The gunship's thermal camera: turns the 3D view into greys where heat is white.
// Living targets are drawn pure green by player/gunship.gd, and fire is orange;
// both are recognised by colour here. Everything else is cold.

// The 3D view already drawn behind this node.
uniform sampler2D screen : hint_screen_texture, repeat_disable, filter_linear;
// Static while the camera link switches over: 1 is all noise, 0 is a clear picture.
uniform float noise : hint_range(0.0, 1.0) = 1.0;
// Overexposure after a big explosion: 1 is the brightest, 0 is normal.
uniform float flash : hint_range(0.0, 1.0) = 0.0;

// Cheap random number from 0 to 1. p: any position; the same p gives the same number.
float hash(vec2 p) {
	return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453);
}

// Heat of a picture point, 0 to 1. c: its colour.
float heat(vec3 c) {
	// body: how much greener it is than anything else.
	float body = smoothstep(0.15, 0.6, c.g - max(c.r, c.b));
	// fire: how orange and bright it is.
	float fire = smoothstep(0.3, 0.8, c.r - c.b);
	return max(body, fire);
}

void fragment() {
	// colour: this point of the 3D view.
	vec3 colour = texture(screen, SCREEN_UV).rgb;
	// reach: how far the glow of hot things spreads, in screen pixels.
	vec2 reach = SCREEN_PIXEL_SIZE * 2.5;
	// around: heat of the four neighbours, for that glow.
	float around = heat(texture(screen, SCREEN_UV + vec2(reach.x, 0.0)).rgb)
		+ heat(texture(screen, SCREEN_UV - vec2(reach.x, 0.0)).rgb)
		+ heat(texture(screen, SCREEN_UV + vec2(0.0, reach.y)).rgb)
		+ heat(texture(screen, SCREEN_UV - vec2(0.0, reach.y)).rgb);
	// cold: the scenery, kept dark enough that heat stands out.
	float cold = dot(colour, vec3(0.3, 0.45, 0.25)) * 0.62 + 0.03;
	// grey: the finished brightness.
	float grey = max(cold, max(heat(colour), around * 0.2));
	grey += flash * 0.45;
	// grain: sensor noise, new 24 times a second.
	float grain = hash(floor(FRAGCOORD.xy / 2.0) + floor(mod(TIME, 60.0) * 24.0));
	grey += (grain - 0.5) * 0.07;
	grey = mix(grey, grain, noise);
	COLOR = vec4(vec3(0.96, 1.0, 0.97) * grey, 1.0);
}
