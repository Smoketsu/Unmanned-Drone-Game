class_name MissionList
## Every mission the menu can offer, in play order.

## Each entry holds:
##   id: short unique name.
##   title: display name.
##   briefing: one or two sentences for the menu.
##   scene: res:// path of the mission scene.
const MISSIONS: Array[Dictionary] = [
	{
		"id": "test_range",
		"title": "Test Range",
		"briefing": "Empty range for trying out flight and guns.",
		"scene": "res://core/test_range.tscn",
	},
]
