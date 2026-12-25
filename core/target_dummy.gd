extends StaticBody3D
## Smallest possible damageable thing: the reference for take_damage and died.

## Sent once, when health reaches zero.
signal died

## Hit points left.
@export var health: float = 50.0


## amount: hit points to remove.
func take_damage(amount: float) -> void:
	if health <= 0.0:
		return
	health -= amount
	if health <= 0.0:
		died.emit()
		Events.enemy_killed.emit(self)
		queue_free()
