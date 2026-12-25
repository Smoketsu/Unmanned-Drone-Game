class_name MissionList
## Every mission the menu can offer, in play order.

## Each entry holds:
##   id: short unique name.
##   title: display name.
##   briefing: one or two sentences for the menu.
##   scene: res:// path of the mission scene.
const MISSIONS: Array[Dictionary] = [
	{
		"id": "dead_air",
		"title": "Dead Air",
		"briefing": "Donbas Dead Zone, 2091. Three jammer towers have blinded the front. Bring them down, wipe out the command squad and get out.",
		"scene": "res://missions/dead_air.tscn",
	},
	{
		"id": "chokepoint",
		"title": "Chokepoint",
		"briefing": "Strait of Hormuz, 2088. A relief convoy sails in five minutes. Destroy every missile turret on the rigs before it does.",
		"scene": "res://missions/chokepoint.tscn",
	},
	{
		"id": "kill_box",
		"title": "Kill Box",
		"briefing": "Korean DMZ, 2095. Run the valley to a crashed satellite, hold there while its data uploads, then race for the exit.",
		"scene": "res://missions/kill_box.tscn",
	},
]
