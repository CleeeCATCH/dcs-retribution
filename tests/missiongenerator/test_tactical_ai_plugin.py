"""Behaviour tests for the Tactical AI Lua plugin.

The plugin script is run in Lua 5.1 (the version DCS uses) against a small fake
of the DCS scripting API, so these tests pin what the script decides: who
commits on what, when a commit ends, who retreats, which strikes abort and when
strikers may jettison.
"""

from __future__ import annotations

import importlib
import math
from pathlib import Path
from typing import Any

import pytest

from game.plugins import LuaPluginManager

# DCS runs Lua 5.1. Imported dynamically so the type check passes whether or not
# the installed lupa ships type information.
lupa: Any = importlib.import_module("lupa.lua51")

SCRIPT = Path("resources/plugins/tacticalai/tacticalai.lua")
NM = 1852

# A minimal fake of the DCS mission scripting environment. Tests build the world
# with makeUnit/makeGroup and read back what the script did from each group's
# controller log.
FAKE_DCS = r"""
env = { info = function() end, error = function(message) error(message) end }
trigger = { action = { outText = function() end } }
timer = {
    getTime = function() return 0 end,
    scheduleFunction = function() end,
}
Weapon = { Category = { MISSILE = 1 }, MissileCategory = { AAM = 1 } }
world = { event = { S_EVENT_SHOT = 1 }, addEventHandler = function() end }
Object = { Category = { UNIT = 1 } }
Group = { Category = { GROUND = 2 } }
Controller = { Detection = { VISUAL = 1, OPTIC = 2, RADAR = 4, IRST = 8, DLINK = 32 } }
AI = { Option = { Air = {
    id = { ROE = 0, REACTION_ON_THREAT = 1, PROHIBIT_JETTISON = 15 },
    val = {
        ROE = { RETURN_FIRE = 3 },
        REACTION_ON_THREAT = { BYPASS_AND_ESCAPE = 3, EVADE_FIRE = 2 },
    },
} } }

units, groups, routes = {}, {}, {}
samGroups = { [1] = {}, [2] = {} }
coalition = { getGroups = function(side) return samGroups[side] or {} end }
mist = {
    DBs = { unitsByName = {} },
    utils = { deepCopy = function(t)
        local copy = {}
        for k, v in pairs(t) do copy[k] = v end
        return copy
    end },
    getGroupRoute = function(name) return routes[name] end,
}

Unit = {
    Category = { AIRPLANE = 0, HELICOPTER = 1, GROUND_UNIT = 2 },
    getByName = function(name) return units[name] end,
}
Group.getByName = function(name) return groups[name] end

function makeUnit(name, side, x, z, attributes, missiles)
    local unit = { name = name, side = side, x = x, z = z, alive = true,
                   attributes = attributes or {}, missiles = missiles or 0 }
    function unit:isExist() return self.alive end
    function unit:getLife() return self.alive and 10 or 0 end
    function unit:getPoint() return { x = self.x, y = 5000, z = self.z } end
    function unit:inAir() return true end
    function unit:getName() return self.name end
    function unit:getCoalition() return self.side end
    function unit:getCategory() return Object.Category.UNIT end
    function unit:getDesc() return { category = Unit.Category.AIRPLANE } end
    function unit:getGroup() return self.group end
    function unit:hasAttribute(attribute) return self.attributes[attribute] == true end
    function unit:getAmmo()
        return { { count = self.missiles,
                   desc = { category = 1, missileCategory = 1 } } }
    end
    units[name] = unit
    return unit
end

function makeGroup(name, id, unitList)
    local controller = { pushed = {}, popped = 0, tasks = {}, options = {}, detected = {} }
    function controller:pushTask(task) table.insert(self.pushed, task) end
    function controller:popTask() self.popped = self.popped + 1 end
    function controller:setTask(task) table.insert(self.tasks, task) end
    function controller:setOption(id, value) self.options[id] = value end
    function controller:getDetectedTargets() return self.detected end
    local group = { name = name, id = id, units = unitList, controller = controller }
    function group:isExist()
        for _, unit in ipairs(self.units) do if unit.alive then return true end end
        return false
    end
    function group:getUnits() return self.units end
    function group:getName() return self.name end
    function group:getID() return self.id end
    function group:getController() return self.controller end
    for _, unit in ipairs(unitList) do
        unit.group = group
        mist.DBs.unitsByName[unit.name] = { groupName = name }
    end
    groups[name] = group
    return group
end

-- Every group sees every unit of the other side.
function detectEverything()
    for _, group in pairs(groups) do
        local detected = {}
        for _, unit in pairs(units) do
            if unit.side ~= group.units[1].side then
                table.insert(detected, { object = unit })
            end
        end
        group.controller.detected = detected
    end
end

function makeWeapon(guidance, targetName, x, z)
    local weapon = { x = x, z = z, alive = true, guidance = guidance, target = targetName }
    function weapon:isExist() return self.alive end
    function weapon:getPoint() return { x = self.x, y = 5000, z = self.z } end
    function weapon:getDesc()
        return { category = Weapon.Category.MISSILE, guidance = self.guidance }
    end
    function weapon:getTarget() return units[self.target] end
    return weapon
end

-- A ground air defence unit. `attribute` is its DCS class ("SAM LR", ...) and
-- `range` how far its missiles reach, in metres.
function makeSam(name, side, x, z, attribute, range)
    local unit = makeUnit(name, side, x, z,
        { ["Air Defence"] = true, [attribute] = true }, 0)
    unit.range = range
    function unit:getDesc() return { category = Unit.Category.GROUND_UNIT } end
    function unit:getAmmo()
        return { { count = 4, desc = { category = 1, rangeMaxAltMax = self.range } } }
    end
    local group = makeGroup(name .. "-G", 900 + #samGroups[side], { unit })
    table.insert(samGroups[side], group)
    return unit
end

function kill(groupName)
    for _, unit in ipairs(groups[groupName].units) do unit.alive = false end
end
"""

FIGHTER = "{ Fighters = true }"


class World:
    def __init__(self) -> None:
        self.lua = lupa.LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(FAKE_DCS)
        self.lua.execute(SCRIPT.read_text())
        self.flights: list[str] = []

    def group(
        self,
        name: str,
        side: int,
        gid: int,
        count: int,
        x_nm: float,
        z_nm: float = 0,
        missiles: int = 4,
        attributes: str = FIGHTER,
    ) -> None:
        unit_defs = ", ".join(
            f'makeUnit("{name}-{i}", {side}, {x_nm * NM}, {z_nm * NM}, '
            f"{attributes}, {missiles})"
            for i in range(count)
        )
        self.lua.execute(f'makeGroup("{name}", {gid}, {{ {unit_defs} }})')
        self.lua.execute(
            f'routes["{name}"] = {{ {{ name = "WP1", type = "Turning Point" }}, '
            f'{{ name = "LAND", type = "Land", airdromeId = 7 }} }}'
        )

    def flight(self, name: str, side: int, role: str, count: int, **extra: Any) -> None:
        units = ", ".join(f'"{name}-{i}"' for i in range(count))
        fields = [f"units = {{ {units} }}", f'side = "{side}"', f'role = "{role}"']
        for key, value in extra.items():
            fields.append(f'{key} = "{value}"')
        self.flights.append("{ " + ", ".join(fields) + " }")

    def start(self, **options: Any) -> None:
        opts = ", ".join(f"{k} = {str(v).lower()}" for k, v in options.items())
        self.lua.execute(
            "dcsRetribution = { TacticalAI = { flights = { "
            + ", ".join(self.flights)
            + f" }} }}, plugins = {{ tacticalai = {{ {opts} }} }} }}"
        )

    def update(self, now: float) -> None:
        self.lua.execute("detectEverything()")
        self.lua.eval("TacticalAI.update")(now)

    def controller(self, name: str) -> Any:
        return self.lua.eval(f'groups["{name}"].controller')

    def mode(self, name: str) -> str:
        return self.lua.eval(f"""(function()
                for i, f in ipairs(TacticalAI.flights) do
                    if f.groupName == "{name}" then return TacticalAI.state[i].mode end
                end
            end)()""")

    def pushed_targets(self, name: str) -> list[int]:
        pushed = self.controller(name).pushed
        return [pushed[i].params.groupId for i in range(1, len(pushed) + 1)]

    def landed_route(self, name: str) -> Any:
        tasks = self.controller(name).tasks
        if len(tasks) == 0:
            return None
        return tasks[len(tasks)].params.route.points[1]


def test_plugin_is_registered_and_loads_its_script() -> None:
    plugin = next(
        p for p in LuaPluginManager.plugins() if p.definition.identifier == "tacticalai"
    )
    assert [w.filename for w in plugin.definition.work_orders] == ["tacticalai.lua"]
    assert not plugin.definition.enabled_by_default


def test_cap_commits_on_contact_inside_commit_range() -> None:
    world = World()
    world.group("CAP", 2, 1, 2, x_nm=0)
    world.group("BANDIT", 1, 50, 2, x_nm=40)
    world.flight("CAP", 2, "cap", 2, anchorX=0, anchorY=0)
    world.start()

    world.update(100)

    assert world.pushed_targets("CAP") == [50]
    assert world.mode("CAP") == "committed"


def test_cap_ignores_contact_outside_commit_range() -> None:
    world = World()
    world.group("CAP", 2, 1, 2, x_nm=0)
    world.group("BANDIT", 1, 50, 2, x_nm=70)
    world.flight("CAP", 2, "cap", 2, anchorX=0, anchorY=0)
    world.start(commitRangeNm=60)

    world.update(100)

    assert world.pushed_targets("CAP") == []


def test_cap_does_not_chase_past_its_leash() -> None:
    world = World()
    # The CAP has drifted towards the contact, which is far from the station.
    world.group("CAP", 2, 1, 2, x_nm=50)
    world.group("BANDIT", 1, 50, 2, x_nm=95)
    world.flight("CAP", 2, "cap", 2, anchorX=0, anchorY=0)
    world.start(leashRangeNm=80)

    world.update(100)

    assert world.pushed_targets("CAP") == []


def test_contacts_are_shared_out_between_caps() -> None:
    world = World()
    world.group("CAP1", 2, 1, 2, x_nm=0)
    world.group("CAP2", 2, 2, 2, x_nm=0, z_nm=5)
    world.group("PAIR", 1, 50, 2, x_nm=30)
    world.group("FOUR", 1, 51, 4, x_nm=40)
    world.flight("CAP1", 2, "cap", 2, anchorX=0, anchorY=0)
    world.flight("CAP2", 2, "cap", 2, anchorX=0, anchorY=0)
    world.start()

    world.update(100)

    # The pair gets one CAP; the second CAP goes after the four-ship rather
    # than piling onto the pair.
    targets = sorted(world.pushed_targets("CAP1") + world.pushed_targets("CAP2"))
    assert targets == [50, 51]


def test_commit_ends_when_target_is_destroyed() -> None:
    world = World()
    world.group("CAP", 2, 1, 2, x_nm=0)
    world.group("BANDIT", 1, 50, 2, x_nm=40)
    world.flight("CAP", 2, "cap", 2, anchorX=0, anchorY=0)
    world.start()
    world.update(100)

    world.lua.execute('kill("BANDIT")')
    world.update(115)

    # DCS drops a finished AttackGroup task by itself; popping again would
    # remove the CAP's patrol mission.
    assert world.controller("CAP").popped == 0
    assert world.mode("CAP") == "normal"


def test_commit_is_called_off_when_target_leaves_the_leash() -> None:
    world = World()
    world.group("CAP", 2, 1, 2, x_nm=0)
    world.group("BANDIT", 1, 50, 2, x_nm=40)
    world.flight("CAP", 2, "cap", 2, anchorX=0, anchorY=0)
    world.start(leashRangeNm=80)
    world.update(100)

    world.lua.execute('groups["BANDIT"].units[1].x = 120 * 1852')
    world.update(115)

    assert world.controller("CAP").popped == 1
    assert world.mode("CAP") == "normal"


def test_commit_times_out() -> None:
    world = World()
    world.group("CAP", 2, 1, 2, x_nm=0)
    world.group("BANDIT", 1, 50, 2, x_nm=40)
    world.flight("CAP", 2, "cap", 2, anchorX=0, anchorY=0)
    world.start(maxCommitMinutes=5)
    world.update(100)

    world.update(100 + 4 * 60)
    assert world.controller("CAP").popped == 0
    world.update(100 + 6 * 60)
    assert world.controller("CAP").popped == 1


def test_cap_without_missiles_does_not_commit() -> None:
    world = World()
    world.group("CAP", 2, 1, 2, x_nm=0, missiles=0)
    world.group("BANDIT", 1, 50, 2, x_nm=40)
    world.flight("CAP", 2, "cap", 2, anchorX=0, anchorY=0)
    world.start(enableRetreat=False)

    world.update(100)

    assert world.pushed_targets("CAP") == []


def test_outnumbered_fighters_low_on_missiles_go_home() -> None:
    world = World()
    world.group("ESCORT", 2, 1, 2, x_nm=0, missiles=1)
    world.group("BANDITS", 1, 50, 4, x_nm=15)
    world.flight("ESCORT", 2, "fighter", 2, escort="true")
    world.start()

    world.update(100)

    assert world.mode("ESCORT") == "retreating"
    landing = world.landed_route("ESCORT")
    assert landing.type == "Land"
    assert landing.airdromeId == 7
    options = world.controller("ESCORT").options
    assert options[1] == 3  # bypass and escape
    assert options[0] == 3  # return fire only


def test_outnumbered_fighters_with_missiles_keep_fighting() -> None:
    world = World()
    world.group("ESCORT", 2, 1, 2, x_nm=0, missiles=4)
    world.group("BANDITS", 1, 50, 4, x_nm=15)
    world.flight("ESCORT", 2, "fighter", 2, escort="true")
    world.start()

    world.update(100)

    # It has missiles, so it doesn't run: it engages the bandits that merged.
    assert world.mode("ESCORT") == "committed"
    assert world.landed_route("ESCORT") is None


def _strike_package(world: World, striker_x_nm: float) -> None:
    world.group("STRIKE", 2, 1, 2, x_nm=striker_x_nm, attributes="{}")
    world.group("ESCORT", 2, 2, 2, x_nm=striker_x_nm, missiles=4)
    world.group("BANDITS", 1, 50, 2, x_nm=striker_x_nm + 20)
    world.flight("STRIKE", 2, "striker", 2, package="p1", targetX=0, targetY=0)
    world.flight("ESCORT", 2, "fighter", 2, package="p1", escort="true")


def test_strike_aborts_when_its_escort_is_lost() -> None:
    world = World()
    _strike_package(world, striker_x_nm=-60)
    world.start()
    world.update(100)
    assert world.mode("STRIKE") == "normal"

    world.lua.execute('kill("ESCORT")')
    world.update(115)

    assert world.mode("STRIKE") == "aborted"
    assert world.landed_route("STRIKE").type == "Land"
    # Aborting strikers may drop their bombs.
    assert world.controller("STRIKE").options[15] is False


def test_strike_in_the_target_area_presses_on() -> None:
    world = World()
    _strike_package(world, striker_x_nm=-10)
    world.start()
    world.update(100)

    world.lua.execute('kill("ESCORT")')
    world.update(115)

    assert world.mode("STRIKE") == "normal"


def test_unescorted_strike_presses_on_by_default() -> None:
    world = World()
    world.group("STRIKE", 2, 1, 2, x_nm=-60, attributes="{}")
    world.group("BANDITS", 1, 50, 2, x_nm=-40)
    world.flight("STRIKE", 2, "striker", 2, package="p1", targetX=0, targetY=0)
    world.start()

    world.update(100)

    assert world.mode("STRIKE") == "normal"


@pytest.mark.parametrize("bandit_distance_nm,cleared", [(10, True), (25, False)])
def test_strikers_cleared_to_jettison_when_fighters_close(
    bandit_distance_nm: float, cleared: bool
) -> None:
    world = World()
    world.group("STRIKE", 2, 1, 2, x_nm=-60, attributes="{}")
    world.group("BANDITS", 1, 50, 1, x_nm=-60 + bandit_distance_nm)
    world.flight("STRIKE", 2, "striker", 2, package="p1", targetX=0, targetY=0)
    world.start(jettisonRangeNm=15)

    world.update(100)

    assert (world.controller("STRIKE").options[15] is False) == cleared


def test_escort_leash_leaves_managed_groups_alone() -> None:
    world = World()
    world.group("ESCORT", 2, 1, 2, x_nm=0, missiles=1)
    world.group("BANDITS", 1, 50, 4, x_nm=15)
    world.flight("ESCORT", 2, "fighter", 2, escort="true")
    world.start()
    world.update(100)

    assert world.lua.eval('TacticalAI.isManaged("ESCORT")') is True
    assert world.lua.eval('TacticalAI.isManaged("BANDITS")') is False


SARH, ARH, IR = 4, 3, 2


class Defence:
    """A single defending flight at the origin with a missile fired at it."""

    def __init__(self, skill: str = "Excellent", **options: Any) -> None:
        self.world = World()
        self.world.group("F", 2, 1, 2, x_nm=0)
        self.world.flight("F", 2, "cap", 2, anchorX=0, anchorY=0, skill=skill)
        self.world.start(**options)
        self.world.update(100)

    def fire(self, guidance: int, x_nm: float, z_nm: float = 0) -> None:
        self.world.lua.execute(
            f"missile = makeWeapon({guidance}, 'F-0', {x_nm * NM}, {z_nm * NM})"
            "; TacticalAI.onShot({ weapon = missile }, 100)"
        )

    def tick(self, now: float) -> None:
        self.world.lua.eval("TacticalAI.defenseUpdate")(now)

    def waypoint(self) -> Any:
        pushed = self.world.controller("F").pushed
        return pushed[len(pushed)].params.route.points[1]


def test_semi_active_launch_is_a_warning_at_any_range() -> None:
    defence = Defence()
    defence.fire(SARH, 40)

    defence.tick(101)

    assert defence.world.mode("F") == "defending"


def test_active_missile_is_only_a_warning_once_it_goes_active() -> None:
    defence = Defence(defenseActiveRangeNm=15)
    defence.fire(ARH, 40)

    defence.tick(101)
    assert defence.world.mode("F") == "normal"

    defence.world.lua.execute(f"missile.x = {10 * NM}")
    defence.tick(103)
    assert defence.world.mode("F") == "defending"


def test_infrared_missiles_are_not_an_rwr_warning() -> None:
    defence = Defence()
    defence.fire(IR, 5)

    defence.tick(101)

    assert defence.world.mode("F") == "normal"


def test_missile_aimed_at_someone_else_is_ignored() -> None:
    defence = Defence()
    defence.world.group("OTHER", 2, 2, 1, x_nm=30)
    defence.world.lua.execute(
        f"TacticalAI.onShot({{ weapon = makeWeapon({SARH}, 'OTHER-0', 0, 0) }}, 100)"
    )

    defence.tick(101)

    assert defence.world.mode("F") == "normal"


def test_excellent_pilot_beams_the_missile() -> None:
    defence = Defence(skill="Excellent")
    defence.fire(SARH, 40)  # missile comes from the north

    defence.tick(101)

    waypoint = defence.waypoint()
    # Notch: the flight turns east or west, not away from or towards it.
    assert abs(waypoint.y) > 20 * NM
    assert abs(waypoint.x) < 1 * NM


def test_average_pilot_turns_tail_to_the_missile() -> None:
    defence = Defence(skill="Average")
    defence.fire(SARH, 40)

    defence.tick(101)
    assert defence.world.mode("F") == "normal"  # slow to react

    defence.tick(105)
    assert defence.world.mode("F") == "defending"
    assert defence.waypoint().x < -20 * NM


def test_better_pilots_trade_more_altitude() -> None:
    altitudes = []
    for skill in ("Average", "Good", "High", "Excellent"):
        defence = Defence(skill=skill)
        defence.fire(SARH, 40)
        defence.tick(101)
        defence.tick(105)
        altitudes.append(defence.waypoint().alt)

    assert altitudes == sorted(altitudes, reverse=True)
    assert altitudes[0] > altitudes[-1]


def test_skill_override_beats_the_flights_own_skill() -> None:
    defence = Defence(skill="Average", defenseSkillOverride=4)
    defence.fire(SARH, 40)

    defence.tick(101)

    assert defence.world.mode("F") == "defending"
    assert abs(defence.waypoint().y) > 20 * NM


def test_flight_resumes_its_mission_after_the_missile_is_gone() -> None:
    defence = Defence(defenseHoldSecs=10)
    defence.fire(SARH, 40)
    defence.tick(101)
    defence.world.lua.execute("missile.alive = false")

    defence.tick(105)
    assert defence.world.mode("F") == "defending"  # still in the hold

    defence.tick(115)
    assert defence.world.mode("F") == "normal"
    assert defence.world.controller("F").popped == 1


def test_defence_can_be_disabled() -> None:
    defence = Defence(enableDefense=False)
    defence.fire(SARH, 40)

    defence.tick(101)

    assert defence.world.mode("F") == "normal"


def test_flight_already_going_home_is_left_alone() -> None:
    defence = Defence()
    defence.world.lua.execute("TacticalAI.state[1].mode = 'retreating'")
    defence.fire(SARH, 40)

    defence.tick(101)

    assert defence.world.mode("F") == "retreating"
    assert len(defence.world.controller("F").pushed) == 0


def _contact_count(world: World, now: float) -> int:
    return world.lua.eval(f"""(function()
            local n = 0
            for _ in pairs(TacticalAI.buildPicture(2, {now})) do n = n + 1 end
            return n
        end)()""")


def test_fighters_merge_with_anything_inside_merge_range() -> None:
    world = World()
    world.group("CAP", 2, 1, 2, x_nm=0)
    world.group("BANDIT", 1, 50, 2, x_nm=12)
    world.flight("CAP", 2, "cap", 2, anchorX=0, anchorY=0)
    # Out of commit range, so only the merge reaction can fire.
    world.start(commitRangeNm=10, mergeRangeNm=15)

    world.update(100)

    assert world.pushed_targets("CAP") == [50]


def test_escorts_merge_too() -> None:
    world = World()
    world.group("ESC", 2, 1, 2, x_nm=0)
    world.group("BANDIT", 1, 50, 2, x_nm=10)
    world.flight("ESC", 2, "fighter", 2, escort=True)
    world.start(enableCommit=False)

    world.update(100)

    assert world.pushed_targets("ESC") == [50]


def test_no_merge_outside_merge_range() -> None:
    world = World()
    world.group("CAP", 2, 1, 2, x_nm=0)
    world.group("BANDIT", 1, 50, 2, x_nm=20)
    world.flight("CAP", 2, "cap", 2, anchorX=0, anchorY=0)
    world.start(commitRangeNm=10, mergeRangeNm=15)

    world.update(100)

    assert world.pushed_targets("CAP") == []


def test_merge_can_be_disabled() -> None:
    world = World()
    world.group("CAP", 2, 1, 2, x_nm=0)
    world.group("BANDIT", 1, 50, 2, x_nm=12)
    world.flight("CAP", 2, "cap", 2, anchorX=0, anchorY=0)
    world.start(commitRangeNm=10, enableMerge=False)

    world.update(100)

    assert world.pushed_targets("CAP") == []


def test_a_contact_is_as_close_as_its_nearest_aircraft() -> None:
    world = World()
    world.group("CAP", 2, 1, 2, x_nm=0)
    # The bandit leader is 40 nm out, but its wingman is 10 nm away.
    world.lua.execute(
        f"makeGroup('BANDIT', 50, {{ makeUnit('B-0', 1, {40 * NM}, 0, {FIGHTER}, 4),"
        f" makeUnit('B-1', 1, {10 * NM}, 0, {FIGHTER}, 4) }})"
    )
    world.flight("CAP", 2, "cap", 2, anchorX=0, anchorY=0)
    world.start(commitRangeNm=15, mergeRangeNm=3)

    world.update(100)

    assert world.pushed_targets("CAP") == [50]


def test_a_lost_contact_is_remembered_briefly() -> None:
    world = World()
    world.group("CAP", 2, 1, 2, x_nm=0)
    world.group("BANDIT", 1, 50, 2, x_nm=40)
    world.flight("CAP", 2, "cap", 2, anchorX=0, anchorY=0)
    world.start(memorySecs=20, enableCommit=False, enableMerge=False)
    world.update(99)
    assert _contact_count(world, 100) == 1

    world.lua.execute('groups["CAP"].controller.detected = {}')
    assert _contact_count(world, 110) == 1
    assert _contact_count(world, 130) == 0


def test_a_dead_contact_is_forgotten_at_once() -> None:
    world = World()
    world.group("CAP", 2, 1, 2, x_nm=0)
    world.group("BANDIT", 1, 50, 2, x_nm=40)
    world.flight("CAP", 2, "cap", 2, anchorX=0, anchorY=0)
    world.start(memorySecs=20, enableCommit=False, enableMerge=False)
    world.update(99)
    assert _contact_count(world, 100) == 1

    world.lua.execute('groups["CAP"].controller.detected = {}')
    world.lua.execute("kill('BANDIT')")

    assert _contact_count(world, 105) == 0


def test_script_looks_more_often_when_enemies_are_near() -> None:
    world = World()
    world.group("CAP", 2, 1, 2, x_nm=0)
    world.group("BANDIT", 1, 50, 2, x_nm=40)
    world.flight("CAP", 2, "cap", 2, anchorX=0, anchorY=0)
    world.start(hotRangeNm=60, fastIntervalSecs=3, updateIntervalSecs=15)

    world.update(100)
    assert world.lua.eval("TacticalAI.tick")(None, 100) == 103

    world.lua.execute("kill('BANDIT')")
    world.lua.execute("detectEverything()")
    world.update(200)
    assert world.lua.eval("TacticalAI.tick")(None, 200) == 215


class SeadWorld:
    """SEAD flights approaching a site at the origin along the +x axis."""

    def __init__(self) -> None:
        self.world = World()
        # Deterministic dice: every draw comes up 1, so "low" at 50 percent,
        # no profile flip (0.5 < 0.75 flips it, which the tests rely on) and a
        # one degree axis jitter.
        self.world.lua.execute(
            "math.random = function(a) if a == nil then return 0.5 end return 1 end"
        )

    def flight(self, name: str, x_nm: float, flight_type: str = "SEAD") -> None:
        self.world.group(name, 2, len(self.world.flights) + 1, 2, x_nm, attributes="{}")
        self.world.lua.execute(f"""routes["{name}"] = {{
                {{ type = "Turning Point", x = {x_nm * NM}, y = 0 }},
                {{ type = "Turning Point", name = "TARGET", x = 0, y = 0,
                   alt = 6000, task = "attack-the-site" }},
                {{ type = "Land", x = {x_nm * NM}, y = 0, airdromeId = 7 }},
            }}""")
        self.world.flight(
            name,
            2,
            "striker",
            2,
            flightType=flight_type,
            package="PKG",
            targetX=0,
            targetY=0,
        )

    def start(self, **options: Any) -> None:
        self.world.start(**options)
        self.world.update(100)

    def route(self, name: str) -> list[Any]:
        tasks = self.world.controller(name).tasks
        if len(tasks) == 0:
            return []
        points = tasks[len(tasks)].params.route.points
        return [points[i] for i in range(1, len(points) + 1)]

    def planned_tasks(self, name: str) -> int:
        return len(self.world.controller(name).tasks)


def _range_nm(point: Any) -> float:
    return float((point.x**2 + point.y**2) ** 0.5 / NM)


def test_low_sead_flight_ingresses_low_pops_up_and_leaves_low() -> None:
    sead = SeadWorld()
    sead.flight("S1", 70)
    sead.start(seadLowPercent=100)

    route = sead.route("S1")

    ip, pop, attack, egress, land = route
    assert (ip.alt, ip.alt_type) == (150, "RADIO")
    assert round(_range_nm(ip)) == 30
    assert (pop.alt, pop.alt_type) == (2500, "RADIO")
    assert round(_range_nm(pop)) == 14
    # The original attack waypoint and its tasks are still there.
    assert attack.task == "attack-the-site"
    assert (egress.alt, egress.alt_type) == (150, "RADIO")
    assert land.type == "Land"


def test_high_sead_flight_stays_high_and_shoots_from_standoff() -> None:
    sead = SeadWorld()
    sead.flight("S1", 70)
    sead.start(seadLowPercent=0)

    ip, attack, land = sead.route("S1")

    assert (ip.alt, ip.alt_type) == (9000, "BARO")
    assert round(_range_nm(ip)) == 40
    assert attack.task == "attack-the-site"
    assert attack.alt == 6000


def test_flights_in_a_package_mix_profiles_and_come_from_different_bearings() -> None:
    sead = SeadWorld()
    sead.flight("S1", 70)
    sead.flight("S2", 70, flight_type="DEAD")
    sead.start(seadLowPercent=50)

    first, second = sead.route("S1"), sead.route("S2")

    assert first[0].alt_type != second[0].alt_type  # one high, one low
    bearings = []
    for route in (first, second):
        bearings.append(math.degrees(math.atan2(route[0].y, route[0].x)))
    assert abs(bearings[0] - bearings[1]) >= 60


def test_package_arrives_together_by_adjusting_speed() -> None:
    sead = SeadWorld()
    sead.flight("NEAR", 50)
    sead.flight("FAR", 85)
    sead.start(seadLowPercent=100)

    near_speed = sead.route("NEAR")[0].speed
    far_speed = sead.route("FAR")[0].speed

    assert far_speed > near_speed


def test_sync_can_be_turned_off() -> None:
    sead = SeadWorld()
    sead.flight("NEAR", 50)
    sead.flight("FAR", 85)
    sead.start(seadLowPercent=100, seadSyncArrival=False)

    assert sead.route("NEAR")[0].speed == sead.route("FAR")[0].speed == 240


def test_sead_flight_is_left_alone_until_in_range() -> None:
    sead = SeadWorld()
    sead.flight("S1", 120)
    sead.start(seadStartRangeNm=90)

    assert sead.planned_tasks("S1") == 0


def test_sead_flight_that_is_already_on_top_of_the_site_is_left_alone() -> None:
    sead = SeadWorld()
    sead.flight("S1", 12)
    sead.start()

    assert sead.planned_tasks("S1") == 0


def test_a_flight_is_planned_once() -> None:
    sead = SeadWorld()
    sead.flight("S1", 70)
    sead.start()
    sead.world.update(115)
    sead.world.update(130)

    assert sead.planned_tasks("S1") == 1


def test_other_strikers_keep_their_route() -> None:
    sead = SeadWorld()
    sead.flight("S1", 70, flight_type="STRIKE")
    sead.start()

    assert sead.planned_tasks("S1") == 0


def test_sead_profiles_can_be_disabled() -> None:
    sead = SeadWorld()
    sead.flight("S1", 70)
    sead.start(enableSead=False)

    assert sead.planned_tasks("S1") == 0


def test_flight_that_is_defending_is_not_re_routed() -> None:
    sead = SeadWorld()
    sead.flight("S1", 70)
    sead.world.start()
    sead.world.lua.execute(
        "TacticalAI.state[1] = { mode = 'defending', cooldownUntil = 0 }"
    )

    sead.world.update(100)

    assert sead.planned_tasks("S1") == 0


def _sam(
    world: World, name: str, side: int, x_nm: float, z_nm: float, kind: str, km: int
) -> None:
    world.lua.execute(
        f"makeSam('{name}', {side}, {x_nm * NM}, {z_nm * NM}, '{kind}', {km * 1000})"
    )


def _min_distance_nm(
    route: list[Any], start_nm: float, x_nm: float, z_nm: float
) -> float:
    """Closest approach of the route (start included) to a point, in nm."""
    points = [(start_nm * NM, 0.0)] + [(float(p.x), float(p.y)) for p in route]
    best = float("inf")
    for (ax, ay), (bx, by) in zip(points, points[1:]):
        dx, dy = bx - ax, by - ay
        length2 = dx * dx + dy * dy
        t = 0.0
        if length2:
            t = max(
                0.0,
                min(1.0, ((x_nm * NM - ax) * dx + (z_nm * NM - ay) * dy) / length2),
            )
        cx, cy = ax + t * dx, ay + t * dy
        best = min(best, ((cx - x_nm * NM) ** 2 + (cy - z_nm * NM) ** 2) ** 0.5 / NM)
    return best


def test_route_around_bends_a_path_around_a_circle() -> None:
    world = World()
    result = world.lua.eval("""(function()
            local path = TacticalAI.routeAround(
                { { x = 0, z = 0 }, { x = 100000, z = 0 } },
                { { x = 50000, z = 0, r = 10000 } }, 2000)
            return #path, path[2].z
        end)()""")
    count, offset = result
    assert count == 3
    assert abs(offset) >= 12000


def test_route_around_refuses_a_path_that_ends_inside_a_circle() -> None:
    world = World()
    assert world.lua.eval("""TacticalAI.routeAround(
                { { x = 0, z = 0 }, { x = 50000, z = 0 } },
                { { x = 50000, z = 0, r = 10000 } }, 2000)""") is None


def test_low_sead_flight_does_not_fly_low_over_short_range_sam() -> None:
    sead = SeadWorld()
    sead.flight("S1", 70)
    # A SHORAD sits right on the low initial point.
    _sam(sead.world, "TOR", 1, 30, 0, "SAM TR", 8)
    sead.start(seadLowPercent=100)

    route = sead.route("S1")

    assert route[0].alt == 150  # still a low approach, just from elsewhere
    assert _min_distance_nm(route[:-1], 70, 30, 0) > 4.3 + 3 - 0.2


def test_low_sead_flight_bends_its_way_in_around_a_site_on_the_path() -> None:
    sead = SeadWorld()
    sead.flight("S1", 70)
    _sam(sead.world, "ZSU", 1, 50, 0, "AA_flak", 3)
    sead.start(seadLowPercent=100)

    route = sead.route("S1")

    # A waypoint was added between the flight and the initial point.
    assert len(route) == 6
    assert _min_distance_nm(route[:-1], 70, 50, 0) > 1.6 + 3 - 0.2


def test_low_sead_flight_goes_high_when_every_low_approach_is_covered() -> None:
    sead = SeadWorld()
    sead.flight("S1", 70)
    for i, degrees in enumerate(range(-120, 121, 15)):
        angle = math.radians(degrees)
        _sam(
            sead.world,
            f"SR{i}",
            1,
            30 * math.cos(angle),
            30 * math.sin(angle),
            "SAM TR",
            8,
        )
    sead.start(seadLowPercent=100)

    route = sead.route("S1")

    # SHORAD cannot reach 9,000 m, so the high profile is still safe.
    assert (route[0].alt, route[0].alt_type) == (9000, "BARO")


def test_high_sead_flight_ignores_short_range_defences() -> None:
    sead = SeadWorld()
    sead.flight("S1", 70)
    _sam(sead.world, "TOR", 1, 50, 0, "SAM TR", 8)
    sead.start(seadLowPercent=0)

    assert len(sead.route("S1")) == 3


def test_the_targets_own_defences_do_not_block_the_attack() -> None:
    sead = SeadWorld()
    sead.flight("S1", 70)
    _sam(sead.world, "ESCORT-TOR", 1, 3, 0, "SAM TR", 8)
    sead.start(seadLowPercent=100)

    route = sead.route("S1")

    assert len(route) == 5
    assert round(_range_nm(route[1])) == 14  # pop-up point as normal


def test_sam_avoidance_can_be_turned_off() -> None:
    sead = SeadWorld()
    sead.flight("S1", 70)
    _sam(sead.world, "TOR", 1, 30, 0, "SAM TR", 8)
    sead.start(seadLowPercent=100, seadAvoidSams=False)

    assert round(_range_nm(sead.route("S1")[0])) == 30


def test_search_radars_are_not_a_threat() -> None:
    world = World()
    world.lua.execute(
        "local u = makeSam('SR', 1, 0, 0, 'SAM SR', 80000);"
        "u.getAmmo = function() return {} end"
    )
    assert world.lua.eval("#TacticalAI.samThreats(1, 0)") == 0


class DragWorld:
    """A CAP at the origin, a friendly SAM behind it and bandits ahead."""

    def __init__(self, bandits: int = 2, bandit_x_nm: float = 40) -> None:
        self.world = World()
        self.world.group("CAP", 2, 1, 2, x_nm=0)
        self.world.group("BANDIT", 1, 50, bandits, x_nm=bandit_x_nm)
        self.world.flight("CAP", 2, "cap", 2, anchorX=0, anchorY=0)

    def sam(self, x_nm: float = -20) -> None:
        _sam(self.world, "SA10", 2, x_nm, 0, "SAM LR", 60)

    def start(self, **options: Any) -> None:
        self.world.start(**options)

    def pushed_ids(self) -> list[str]:
        pushed = self.world.controller("CAP").pushed
        return [pushed[i].id for i in range(1, len(pushed) + 1)]

    def sam_fires(self, now: float) -> None:
        self.world.lua.execute(
            f"TacticalAI.noteSamFire({{ initiator = units['SA10'],"
            f" weapon = makeWeapon({SARH}, 'BANDIT-0', 0, 0) }}, {now})"
        )


def test_cap_drags_an_even_fight_under_friendly_sams() -> None:
    drag = DragWorld()
    drag.sam()
    drag.start()

    drag.world.update(100)

    assert drag.world.mode("CAP") == "dragging"
    assert drag.pushed_ids() == ["Mission"]
    point = drag.world.controller("CAP").pushed[1].params.route.points[1]
    # Pulled back towards the SAM, not out at the bandits.
    assert point.x < 5 * NM


def test_cap_without_a_friendly_sam_just_commits() -> None:
    drag = DragWorld()
    drag.start()

    drag.world.update(100)

    assert drag.world.mode("CAP") == "committed"
    assert drag.pushed_ids() == ["AttackGroup"]


def test_cap_does_not_drag_a_weaker_enemy() -> None:
    drag = DragWorld(bandits=1)
    drag.sam()
    drag.start()

    drag.world.update(100)

    assert drag.world.mode("CAP") == "committed"


def test_cap_does_not_drag_an_enemy_already_inside_the_umbrella() -> None:
    drag = DragWorld(bandit_x_nm=-35)
    drag.sam()
    drag.start()

    drag.world.update(100)

    assert drag.world.mode("CAP") == "committed"


def test_drag_can_be_disabled() -> None:
    drag = DragWorld()
    drag.sam()
    drag.start(enableDrag=False)

    drag.world.update(100)

    assert drag.world.mode("CAP") == "committed"


def test_cap_flanks_then_commits_when_a_friendly_sam_fires() -> None:
    drag = DragWorld()
    drag.sam()
    drag.start()
    drag.world.update(100)

    drag.sam_fires(105)
    drag.world.update(110)
    assert drag.world.mode("CAP") == "flanking"

    drag.world.update(160)  # the flank leg has run its time
    assert drag.world.mode("CAP") == "committed"
    assert drag.pushed_ids() == ["Mission", "Mission", "AttackGroup"]
    # Each route pushed for the drag and the flank was popped again.
    assert drag.world.controller("CAP").popped == 2


def test_a_friendly_sam_shot_from_before_the_drag_does_not_spring_it() -> None:
    drag = DragWorld()
    drag.sam()
    drag.start()
    drag.sam_fires(50)
    drag.world.update(100)

    drag.world.update(110)

    assert drag.world.mode("CAP") == "dragging"


def test_cap_fights_when_the_enemy_catches_up_before_the_sam_fires() -> None:
    drag = DragWorld()
    drag.sam()
    drag.start()
    drag.world.update(100)

    drag.world.lua.execute(
        f"units['BANDIT-0'].x = {6 * NM}; units['BANDIT-1'].x = {6 * NM}"
    )
    drag.world.update(110)

    assert drag.world.mode("CAP") == "committed"


def test_drag_gives_up_when_no_sam_fires_and_does_not_repeat() -> None:
    drag = DragWorld()
    drag.sam()
    drag.start(dragMaxSecs=120)
    drag.world.update(100)

    drag.world.update(230)
    assert drag.world.mode("CAP") == "normal"
    assert drag.world.controller("CAP").popped == 1

    drag.world.update(330)  # off cooldown, but it won't be dragged again
    assert drag.world.mode("CAP") == "committed"
