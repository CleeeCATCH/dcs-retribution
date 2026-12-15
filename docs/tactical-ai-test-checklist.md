# Tactical AI: in-mission test checklist

None of the Tactical AI behaviour has been flown in DCS. The unit tests only check the decisions the script makes against a fake DCS API. This list is for finding out what the real game does with them.

## Setup

1. Enable **Tactical AI** in Plugins (it is off by default).
2. Tick **Debug messages**. Every decision is then also shown on screen for 10 seconds.
3. After each mission, read `Saved Games\DCS\Logs\dcs.log` and search for `DCSRetribution|TacticalAI`.
4. Test with a mission that has both sides' CAP, a SEAD or DEAD package, and at least one medium or long-range SAM site on each side.
5. Use fast-forward only to reach the action. Fast-forward skips combat, so it hides what you are testing.

A log line that says the script *decided* something only proves the script ran. Watch the aircraft to confirm DCS *did* it.

## 1. Plugin loads

| Check | Look for |
|---|---|
| Script starts | `managing N AI flights` about 10 seconds into the mission |
| Player flights untouched | Your flight never appears in any log line |
| No Lua errors | No `DCSRetribution|TacticalAI:` lines at error level, no `attempt to index` or `attempt to call` |

If there are Lua errors, stop here and send me the log lines.

## 2. Missile defence

Fly or watch an AI flight that gets a radar missile fired at it.

| Check | Look for |
|---|---|
| Semi-active launch | `defending (SARH launch, ...)` when the shooter fires, not later |
| Active missile | `defending (ARH active, ...)` only once the missile is within 15 nm, not at launch |
| IR missile | No defence line (intended) |
| Maneuver follows skill | Average and Good turn tail to the missile. High and Excellent beam it. Excellent also dives and flips side inside 6 nm |
| Chaff and flares | The aircraft dispenses while defending |
| Mission resumes | `defence over (missile gone)` about 15 seconds after the missile is gone, and the flight rejoins its route |

**Most likely to fail:** the AI ignoring the one-waypoint route and fighting its own evade logic. If the aircraft just cranks slightly as before, raise **Defence skill override** to 4 and check again. If it still does, tell me which aircraft and I will switch to a stronger option.

**Check the log for:** whether missiles fired at AI flights produce a defend line at all. No line at all for a radar shot means DCS did not give the shot event a target.

## 3. Awareness and merge

| Check | Look for |
|---|---|
| Fast polling | While enemies are within 60 nm, decisions come within seconds, not every 15 s |
| Merge | `merging with <group>` when an enemy comes within 15 nm. CAPs, escorts and sweeps should turn in |
| Pass-through | Two opposing flights should no longer fly through each other within 5,000 ft without reacting |
| Escorts | An escort that merges does not abandon the package forever. It returns after the fight (`back on station`) |

**Most likely to fail:** an escort chasing too far. If so, lower **Merge range** or turn **Fighters engage anything within merge range** off for a run to compare.

## 4. SEAD and DEAD

Check each flight's log line first: `<group> SEAD high approach, <bearing> deg, <speed> m/s`.

| Check | Look for |
|---|---|
| Mixed profiles | A package of two or more SEAD/DEAD flights shows both `high` and `low` most of the time |
| Different bearings | The logged bearings differ by 60 degrees or more |
| High profile | About 9,000 m, 40 nm from the site, shooting from standoff |
| Low profile | About 150 m above ground on ingress, a climb to about 2,500 m at 14 nm, then back down and out the way it came |
| Arrive together | Flights reach the site within a few seconds of each other |
| Keeps the tasks | The aircraft still fires its HARMs or drops its weapons on the target |
| Avoids other air defence | A low flight never crosses a SHORAD, AAA or MANPADS site that is not the target's own. If it cannot find a safe low approach, you see `no approach clear of other air defence` or it goes high |

**Most likely to fail:**
- Low flights not holding their height above ground. If they fly into terrain or climb early, tell me the map and the profile.
- The AI not firing at the pop-up point. If it flies through without shooting, the pop-up needs a different shape.
- Late-spawning flights in the same package not synchronising. This is a known limit.

Turn **SEAD/DEAD flights pick their own approach** off to compare against the planned straight-line route.

## 5. CAP drag and ambush

Needs a friendly medium or long-range SAM within 60 nm of a CAP, and an enemy group at least as large as the CAP that is farther from the SAM than the CAP is.

| Check | Look for |
|---|---|
| Drag starts | `<group> dragging <enemy> into lr SAMs`. The CAP turns toward the SAM and orbits at about half its range |
| Enemy follows | The enemy flight chases the CAP toward the SAM |
| Ambush | When a friendly SAM fires, `SAM fired, flanking <group>`, then `ambushing` about 45 seconds later or on arrival |
| Caught early | If the enemy gets within 8 nm first, `caught by <group>` and the CAP fights |
| Gives up | With no SAM shot, `drag over (no SAM shot)` after 120 seconds, and the CAP will not drag again for 5 minutes |

**Most likely to fail:** no SAM shot event carrying the missile's target. That makes every drag end with `no SAM shot`. If it does, tell me, and I will detect the shot another way.

## 6. Retreat, abort and jettison (older behaviour)

These came before this work, but check nothing regressed:

- Outnumbered fighters low on missiles go home. With missiles left, they now fight.
- Strikes whose escort is gone turn back when enemy fighters appear.
- Strikers jettison bombs when enemy fighters are within 15 nm.

## What to send me

For each failure:

1. The matching `DCSRetribution|TacticalAI` log lines.
2. The aircraft types, and the AI skill of the flight.
3. Which settings you changed.
4. What the aircraft actually did.

## If something misbehaves

Every behaviour has its own setting, so you can isolate it:

| Problem | Setting |
|---|---|
| Missile defence looks wrong | Defend against radar missiles, Defence skill override |
| Fighters chase too far | Fighters engage anything within merge range, Merge range |
| SEAD routes look wrong | SEAD/DEAD flights pick their own approach, Stay out of other air defence |
| CAP drags too eagerly | CAP drags even or stronger enemies, Drag when enemy fighters per own aircraft |
| Everything | Turn the plugin off |
