-------------------------------------------------------------------------------
-- Tactical AI for DCS Retribution
--
-- Gives the AI flights Retribution generates some judgement while the mission
-- is running. DCS does the flying and the fighting; this script only decides
-- *what* each flight should be doing:
--
--   * GCI commit: CAP flights are sent after enemy aircraft that their side's
--     AWACS, EWRs or other fighters can see, instead of waiting for targets to
--     wander into their own radar. Contacts are shared out so two CAPs don't
--     pile onto one pair while another pair goes unchallenged. A committed CAP
--     goes back to its station when the target dies, leaves the leash, the CAP
--     runs out of missiles, or the commit takes too long.
--   * Retreat: fighters that are badly outnumbered and short of missiles break
--     off and head home instead of dying.
--   * Strike abort: strike flights whose fighter escort has been destroyed or
--     has gone home turn back when enemy fighters show up, rather than pressing
--     on alone.
--   * Jettison: strike flights are allowed to drop their bombs to defend
--     themselves when enemy fighters get close.
--
-- Mission data comes from dcsRetribution.TacticalAI, written by the
-- Retribution mission generator. Options come from
-- dcsRetribution.plugins.tacticalai (the plugin's settings page).
-------------------------------------------------------------------------------

TacticalAI = TacticalAI or {}
local TAI = TacticalAI

local NM = 1852

TAI.defaults = {
    enableCommit = true,
    commitRangeNm = 60,
    leashRangeNm = 80,
    maxCommitMinutes = 10,
    enableRetreat = true,
    outnumberedRatio = 2,
    lowMissilesPerAircraft = 2,
    enableStrikeAbort = true,
    abortUnescorted = false,
    fighterThreatRangeNm = 30,
    enableJettison = true,
    jettisonRangeNm = 15,
    seadAvoidSams = true,
    seadAvoidMarginNm = 3,
    enableDrag = true,
    dragSamRangeNm = 60,
    dragMinEnemyRatio = 1,
    dragMaxSecs = 120,
    dragBreakRangeNm = 8,
    enableSead = true,
    seadLowPercent = 50,
    seadStartRangeNm = 90,
    seadSyncArrival = true,
    enableMerge = true,
    mergeRangeNm = 15,
    hotRangeNm = 60,
    fastIntervalSecs = 3,
    memorySecs = 20,
    enableDefense = true,
    defenseActiveRangeNm = 15,
    defenseHoldSecs = 15,
    defenseSkillOverride = 0,
    updateIntervalSecs = 15,
    debug = false,
}

-- Per-flight runtime state, keyed by the flight's index in the exported list.
TAI.state = {}
TAI.ewrCache = { [1] = {}, [2] = {} }
TAI.ewrCacheTime = -math.huge
TAI.threats = {}
TAI.memory = { [1] = {}, [2] = {} }
TAI.hot = false
TAI.seadPackages = {}
TAI.samCache = { [1] = { time = -math.huge, list = {} }, [2] = { time = -math.huge, list = {} } }
TAI.samFires = {}
TAI.defending = {}

-------------------------------------------------------------------------------
-- Helpers
-------------------------------------------------------------------------------

function TAI.option(name)
    local plugins = dcsRetribution and dcsRetribution.plugins
    local options = plugins and plugins.tacticalai
    if options and options[name] ~= nil then
        return options[name]
    end
    return TAI.defaults[name]
end

local function log(message)
    env.info("DCSRetribution|TacticalAI: " .. message)
    if TAI.option("debug") then
        trigger.action.outText("TacticalAI: " .. message, 10)
    end
end

local function dist2d(a, b)
    local dx = a.x - b.x
    local dz = a.z - b.z
    return math.sqrt(dx * dx + dz * dz)
end

local function aliveUnits(group)
    local alive = {}
    if not group or not group:isExist() then
        return alive
    end
    for _, unit in ipairs(group:getUnits() or {}) do
        if unit and unit:isExist() and unit:getLife() > 1 then
            table.insert(alive, unit)
        end
    end
    return alive
end

local function leadPosition(group)
    local unit = aliveUnits(group)[1]
    return unit and unit:getPoint() or nil
end

-- Distance between the two closest aircraft of two groups. A contact is as
-- close as its nearest aircraft, not as its leader.
local function groupDistance(a, b)
    local best
    for _, ua in ipairs(aliveUnits(a)) do
        local pa = ua:getPoint()
        for _, ub in ipairs(aliveUnits(b)) do
            local d = dist2d(pa, ub:getPoint())
            if not best or d < best then
                best = d
            end
        end
    end
    return best
end

local function bearing(from, to)
    return math.atan2(to.z - from.z, to.x - from.x)
end

local function unitHeading(unit)
    local ok, position = pcall(unit.getPosition, unit)
    if ok and position and position.x then
        return math.atan2(position.x.z, position.x.x)
    end
    return nil
end

local function pointAt(origin, angle, range)
    return { x = origin.x + math.cos(angle) * range, z = origin.z + math.sin(angle) * range }
end

local function isAirborne(group)
    local unit = aliveUnits(group)[1]
    return unit ~= nil and unit:inAir()
end

-- Air-to-air missiles left in the whole flight.
function TAI.aamCount(group)
    local total = 0
    for _, unit in ipairs(aliveUnits(group)) do
        for _, ammo in ipairs(unit:getAmmo() or {}) do
            local desc = ammo.desc
            if desc
                and desc.category == Weapon.Category.MISSILE
                and desc.missileCategory == Weapon.MissileCategory.AAM
            then
                total = total + (ammo.count or 0)
            end
        end
    end
    return total
end

local function isFighter(unit)
    return unit:hasAttribute("Fighters")
        or unit:hasAttribute("Multirole fighters")
        or unit:hasAttribute("Interceptors")
end

local function isHighValue(unit)
    return unit:hasAttribute("AWACS")
        or unit:hasAttribute("Tankers")
        or unit:hasAttribute("Bombers")
        or unit:hasAttribute("Strategic bombers")
end

-- The DCS group of an exported flight, or nil if it hasn't spawned or is dead.
function TAI.flightGroup(flight)
    for _, name in ipairs(flight.units or {}) do
        local unit = Unit.getByName(name)
        if unit and unit:isExist() then
            local group = unit:getGroup()
            if group and group:isExist() then
                flight.groupName = group:getName()
                return group
            end
        end
    end
    return nil
end

-- The mission-editor group name, known even before the group spawns.
local function flightGroupName(flight)
    if flight.groupName then
        return flight.groupName
    end
    local units = mist and mist.DBs and mist.DBs.unitsByName
    for _, name in ipairs(flight.units or {}) do
        local data = units and units[name]
        if data and data.groupName then
            flight.groupName = data.groupName
            return data.groupName
        end
    end
    return nil
end

local function stateFor(index)
    local state = TAI.state[index]
    if not state then
        state = { mode = "normal", cooldownUntil = 0, seenAlive = false }
        TAI.state[index] = state
    end
    return state
end

-- True while this script has taken a group off its planned mission. Other
-- scripts (the escort leash in dcs_retribution.lua) leave such groups alone.
function TAI.isManaged(groupName)
    for index, flight in ipairs(TAI.flights or {}) do
        if flight.groupName == groupName then
            local mode = stateFor(index).mode
            return mode == "retreating" or mode == "aborted"
        end
    end
    return false
end

-------------------------------------------------------------------------------
-- Air picture
-------------------------------------------------------------------------------

local function refreshEwrCache(now)
    if now - TAI.ewrCacheTime < 300 then
        return
    end
    TAI.ewrCacheTime = now
    for _, side in ipairs({ 1, 2 }) do
        local names = {}
        for _, group in ipairs(coalition.getGroups(side, Group.Category.GROUND) or {}) do
            for _, unit in ipairs(group:getUnits() or {}) do
                if unit:hasAttribute("EWR") then
                    table.insert(names, group:getName())
                    break
                end
            end
        end
        TAI.ewrCache[side] = names
    end
end

local function sensorGroups(side)
    local sensors = {}
    -- AWACS and every managed flight on this side.
    for _, flight in ipairs(TAI.flights or {}) do
        if flight.side == side then
            local group = TAI.flightGroup(flight)
            if group then
                table.insert(sensors, group)
            end
        end
    end
    for _, name in ipairs(TAI.ewrCache[side] or {}) do
        local group = Group.getByName(name)
        if group and group:isExist() then
            table.insert(sensors, group)
        end
    end
    return sensors
end

-- Enemy aircraft the given side can currently see, grouped by DCS group. Every
-- sensor on the side shares one picture (datalink), and a contact that drops
-- off every sensor is remembered for memorySecs, so a bandit that goes cold or
-- ducks into ground clutter for a moment isn't forgotten and re-found later.
-- Each contact: { group, groupName, units = {unit...}, position, fighters,
-- highValue, stale }.
function TAI.buildPicture(side, now)
    now = now or timer.getTime()
    local contacts = {}
    local seenUnits = {}
    local memory = TAI.memory[side]

    local function addUnit(object, stale)
        local unitName = object:getName()
        if seenUnits[unitName] then
            return
        end
        seenUnits[unitName] = true
        local group = object:getGroup()
        local groupName = group:getName()
        local entry = contacts[groupName]
        if not entry then
            entry = {
                group = group,
                groupName = groupName,
                units = {},
                fighters = 0,
                highValue = false,
                stale = stale,
            }
            contacts[groupName] = entry
        elseif not stale then
            entry.stale = false
        end
        table.insert(entry.units, object)
        if isFighter(object) then
            entry.fighters = entry.fighters + 1
        end
        if isHighValue(object) then
            entry.highValue = true
        end
        entry.position = entry.position or object:getPoint()
    end

    for _, sensor in ipairs(sensorGroups(side)) do
        local controller = sensor:getController()
        local ok, detected = pcall(
            controller.getDetectedTargets,
            controller,
            Controller.Detection.RADAR,
            Controller.Detection.DLINK,
            Controller.Detection.VISUAL,
            Controller.Detection.OPTIC,
            Controller.Detection.IRST
        )
        if ok and detected then
            for _, contact in ipairs(detected) do
                local object = contact.object
                local okUnit, isAircraft = pcall(function()
                    if not object or not object:isExist() then
                        return false
                    end
                    if object:getCategory() ~= Object.Category.UNIT then
                        return false
                    end
                    local category = object:getDesc().category
                    return (category == Unit.Category.AIRPLANE
                        or category == Unit.Category.HELICOPTER)
                        and object:getCoalition() ~= side
                end)
                if okUnit and isAircraft then
                    addUnit(object, false)
                    memory[object:getName()] = { object = object, time = now }
                end
            end
        end
    end

    local memorySecs = TAI.option("memorySecs")
    for name, record in pairs(memory) do
        if not seenUnits[name] then
            local alive = record.object:isExist() and record.object:getLife() > 1
            if alive and now - record.time <= memorySecs then
                addUnit(record.object, true)
            else
                memory[name] = nil
            end
        end
    end
    return contacts
end

-- Number of enemy fighter aircraft within range of a position.
function TAI.fightersNear(picture, position, range)
    local count = 0
    for _, contact in pairs(picture) do
        for _, unit in ipairs(contact.units) do
            if isFighter(unit) and unit:isExist() and dist2d(unit:getPoint(), position) <= range then
                count = count + 1
            end
        end
    end
    return count
end

-------------------------------------------------------------------------------
-- Air defence picture
--
-- Where each side's SAMs, AAA and MANPADS are and how far they reach. Used to
-- keep strike routes out of other sites' envelopes and to find a friendly SAM
-- umbrella for a CAP to fight under.
-------------------------------------------------------------------------------

-- Classes, by how far they reach: manpads and aaa (a few km, low), shorad
-- (under 15 km), mr (15-40 km), lr (40 km and up).
local function samRange(unit)
    local best
    local ok, ammo = pcall(unit.getAmmo, unit)
    local armed = ok and type(ammo) == "table" and #ammo > 0
    if armed then
        for _, item in ipairs(ammo) do
            local reach = item.desc and item.desc.rangeMaxAltMax
            if reach and (not best or reach > best) then
                best = reach
            end
        end
    end
    return best, armed
end

function TAI.classifyAirDefence(unit)
    if not unit:hasAttribute("Air Defence") or unit:hasAttribute("EWR") then
        return nil
    end
    local range, armed = samRange(unit)
    if not armed then
        return nil -- a search radar, not a shooter
    end
    if unit:hasAttribute("MANPADS") then
        return "manpads", math.min(range or 5000, 8000)
    end
    if unit:hasAttribute("AA_flak") or unit:hasAttribute("Mobile AAA")
        or unit:hasAttribute("Static AAA")
    then
        return "aaa", math.min(range or 4000, 6000)
    end
    range = range or (unit:hasAttribute("SAM LR") and 75000 or 20000)
    if range >= 40000 then
        return "lr", range
    elseif range >= 15000 then
        return "mr", range
    end
    return "shorad", range
end

-- Every air defence shooter on a side. Rebuilt every two minutes; callers
-- check isExist() on the unit for kills in between.
function TAI.samThreats(side, now)
    local cache = TAI.samCache[side]
    if now - cache.time < 120 then
        return cache.list
    end
    cache.time = now
    local list = {}
    for _, group in ipairs(coalition.getGroups(side, Group.Category.GROUND) or {}) do
        for _, unit in ipairs(group:getUnits() or {}) do
            local class, range = TAI.classifyAirDefence(unit)
            if class then
                local point = unit:getPoint()
                table.insert(list, { unit = unit, x = point.x, z = point.z, r = range, class = class })
            end
        end
    end
    cache.list = list
    return list
end

local function distToSegment(p, a, b)
    local dx, dz = b.x - a.x, b.z - a.z
    local length2 = dx * dx + dz * dz
    local t = 0
    if length2 > 0 then
        t = math.max(0, math.min(1, ((p.x - a.x) * dx + (p.z - a.z) * dz) / length2))
    end
    local closest = { x = a.x + t * dx, z = a.z + t * dz }
    return dist2d(p, closest), closest
end

-- Whether a straight leg stays clear of every circle ({x, z, r}) by `margin`.
function TAI.legIsClear(a, b, circles, margin)
    for _, circle in ipairs(circles) do
        if distToSegment(circle, a, b) < circle.r + margin then
            return false
        end
    end
    return true
end

-- Bends a path around circles by inserting waypoints. The first point may
-- already be inside a circle (nothing to do about that); any other point
-- inside one makes the path impossible and returns nil.
function TAI.routeAround(path, circles, margin)
    local result = {}
    for _, point in ipairs(path) do
        table.insert(result, point)
    end
    local guard, i = 0, 1
    while i < #result do
        guard = guard + 1
        if guard > 40 then
            return nil
        end
        local a, b = result[i], result[i + 1]
        local hit
        for _, circle in ipairs(circles) do
            local radius = circle.r + margin
            if dist2d(b, circle) < radius or (i > 1 and dist2d(a, circle) < radius) then
                return nil
            end
            if distToSegment(circle, a, b) < radius then
                hit = circle
                break
            end
        end
        if hit then
            local radius = hit.r + margin
            local _, closest = distToSegment(hit, a, b)
            local dx, dz = closest.x - hit.x, closest.z - hit.z
            local length = math.sqrt(dx * dx + dz * dz)
            if length < 1 then
                dx, dz = -(b.z - a.z), b.x - a.x
                length = math.sqrt(dx * dx + dz * dz)
            end
            table.insert(result, i + 1, {
                x = hit.x + dx / length * radius * 1.1,
                z = hit.z + dz / length * radius * 1.1,
            })
        else
            i = i + 1
        end
    end
    return result
end

-- A friendly SAM envelope big enough to fight under, near a position.
function TAI.friendlyUmbrella(side, position, now)
    local range = TAI.option("dragSamRangeNm") * NM
    local best, bestRange
    for _, site in ipairs(TAI.samThreats(side, now)) do
        if (site.class == "mr" or site.class == "lr") and site.unit:isExist() then
            local distance = dist2d(position, site)
            if distance <= range and (not bestRange or distance < bestRange) then
                best, bestRange = site, distance
            end
        end
    end
    return best
end

-- A friendly ground unit has fired at an enemy aircraft: remembered so CAPs
-- that are dragging an enemy into the SAMs know the trap has been sprung.
function TAI.noteSamFire(event, now)
    local shooter, weapon = event.initiator, event.weapon
    if not shooter or not weapon then
        return
    end
    local okGround, isGround = pcall(function()
        return shooter:getDesc().category == Unit.Category.GROUND_UNIT
    end)
    if not okGround or not isGround then
        return
    end
    local okTarget, target = pcall(weapon.getTarget, weapon)
    if not okTarget or not target then
        return
    end
    local okInfo, info = pcall(function()
        local category = target:getDesc().category
        if category ~= Unit.Category.AIRPLANE and category ~= Unit.Category.HELICOPTER then
            return nil
        end
        if target:getCoalition() == shooter:getCoalition() then
            return nil
        end
        return {
            side = shooter:getCoalition(),
            group = target:getGroup():getName(),
            point = target:getPoint(),
            time = now,
        }
    end)
    if okInfo and info then
        table.insert(TAI.samFires, info)
        while #TAI.samFires > 20 do
            table.remove(TAI.samFires, 1)
        end
    end
end

-------------------------------------------------------------------------------
-- Sending a flight home
-------------------------------------------------------------------------------

-- The landing leg of the flight's planned route, so it lands where it was
-- going to land anyway (airfield, FARP or carrier).
function TAI.homeRoute(flight)
    local groupName = flightGroupName(flight)
    if not groupName then
        return nil
    end
    local ok, route = pcall(mist.getGroupRoute, groupName, true)
    if not ok or type(route) ~= "table" or #route == 0 then
        return nil
    end
    local landing = #route
    for i = #route, 1, -1 do
        if route[i].type == "Land" then
            landing = i
            break
        end
    end
    local point = mist.utils.deepCopy(route[landing])
    point.ETA_locked = false
    point.speed_locked = true
    return { point }
end

function TAI.sendHome(index, flight, group, mode, reason)
    local state = stateFor(index)
    local route = TAI.homeRoute(flight)
    local controller = group:getController()
    controller:setOption(
        AI.Option.Air.id.REACTION_ON_THREAT,
        AI.Option.Air.val.REACTION_ON_THREAT.BYPASS_AND_ESCAPE
    )
    controller:setOption(AI.Option.Air.id.ROE, AI.Option.Air.val.ROE.RETURN_FIRE)
    if flight.role == "striker" then
        controller:setOption(AI.Option.Air.id.PROHIBIT_JETTISON, false)
    end
    if route then
        controller:setTask({ id = "Mission", params = { route = { points = route } } })
    end
    state.mode = mode
    state.target = nil
    log(string.format("%s %s (%s)", group:getName(), mode, reason))
end

-------------------------------------------------------------------------------
-- Behaviours
-------------------------------------------------------------------------------

-- Ends a commit. Only pop the attack task when it is still running (the
-- target is alive): DCS removes a finished AttackGroup task itself, and a
-- second pop would throw away the CAP's patrol mission underneath it. When the
-- flight is out of missiles DCS's own RTB-on-winchester takes over.
local function releaseCommit(state, group, now, reason, popAttack)
    if popAttack then
        local controller = group:getController()
        pcall(controller.popTask, controller)
    end
    log(string.format("%s back on station (%s)", group:getName(), reason))
    state.mode = "normal"
    state.target = nil
    state.cooldownUntil = now + 60
end

-- Ends commits that are finished; returns how many of our aircraft are
-- assigned to each enemy group.
local function updateCommitted(side, now)
    local assigned = {}
    local leash = TAI.option("leashRangeNm") * NM
    local maxTime = TAI.option("maxCommitMinutes") * 60
    for index, flight in ipairs(TAI.flights) do
        local state = stateFor(index)
        if flight.side == side and state.mode == "committed" then
            local group = TAI.flightGroup(flight)
            if not group then
                state.mode = "dead"
            else
                local target = Group.getByName(state.target)
                local targetPosition = target and leadPosition(target)
                if not targetPosition then
                    releaseCommit(state, group, now, "target destroyed", false)
                elseif flight.anchor and dist2d(targetPosition, flight.anchor) > leash then
                    releaseCommit(state, group, now, "target left the leash", true)
                elseif now - state.since > maxTime then
                    releaseCommit(state, group, now, "commit timed out", true)
                elseif TAI.aamCount(group) == 0 then
                    releaseCommit(state, group, now, "out of missiles", false)
                else
                    assigned[state.target] = (assigned[state.target] or 0) + #aliveUnits(group)
                end
            end
        end
    end
    return assigned
end

-- Sends a flight after an enemy group. Returns true if the task was pushed.
local function commitTo(state, group, contact, assigned, now, verb)
    local controller = group:getController()
    local ok = pcall(controller.pushTask, controller, {
        id = "AttackGroup",
        params = { groupId = contact.group:getID() },
    })
    if ok then
        state.mode = "committed"
        state.target = contact.groupName
        state.since = now
        assigned[contact.groupName] = (assigned[contact.groupName] or 0) + #aliveUnits(group)
        log(string.format("%s %s %s", group:getName(), verb, contact.groupName))
    end
    return ok
end

-------------------------------------------------------------------------------
-- Drag and ambush
--
-- A CAP that would otherwise charge an even or stronger enemy instead pulls
-- back under a friendly SAM umbrella, so the enemy follows it into the
-- envelope. When a friendly SAM fires, the CAP swings out to the enemy's flank
-- and then commits, hitting it while it is busy with the missile. DCS gives a
-- script no way to split a flight, so the whole flight flanks together.
-------------------------------------------------------------------------------

-- Replaces the route on top of the flight's task stack with one waypoint.
local function pushRoute(state, group, point)
    local controller = group:getController()
    if state.routePushed then
        pcall(controller.popTask, controller)
    end
    pcall(controller.pushTask, controller, {
        id = "Mission",
        params = { route = { points = { point } } },
    })
    state.routePushed = true
end

local function popRoute(state, group)
    if state.routePushed then
        local controller = group:getController()
        pcall(controller.popTask, controller)
    end
    state.routePushed = false
end

local function orbitPoint(point, altitude)
    return {
        type = "Turning Point",
        action = "Turning Point",
        x = point.x,
        y = point.z,
        alt = altitude,
        alt_type = "BARO",
        speed = 230,
        speed_locked = true,
        ETA_locked = false,
        task = {
            id = "ComboTask",
            params = { tasks = { {
                number = 1, auto = false, enabled = true, id = "Orbit",
                params = { pattern = "Circle", speed = 230, altitude = altitude },
            } } },
        },
    }
end

local function endDrag(state, group, now, reason, holdOff)
    popRoute(state, group)
    state.mode = "normal"
    state.target = nil
    state.cooldownUntil = now + 90
    if holdOff then
        state.noDragUntil = now + 300
    end
    log(string.format("%s drag over (%s)", group:getName(), reason))
end

-- Starts a drag if there is a friendly umbrella to pull the contact into.
-- Returns true when the flight is now dragging instead of committing.
local function tryDrag(side, flight, state, group, contact, now)
    if not TAI.option("enableDrag") or now < (state.noDragUntil or 0) then
        return false
    end
    local own = #aliveUnits(group)
    if contact.fighters == 0 or contact.fighters < own * TAI.option("dragMinEnemyRatio") then
        return false
    end
    local position = leadPosition(group)
    local contactPosition = leadPosition(contact.group)
    local site = position and contactPosition and TAI.friendlyUmbrella(side, position, now)
    if not site then
        return false
    end
    -- The trap only works if the enemy is farther from the SAMs than we are.
    local ours, theirs = dist2d(position, site), dist2d(contactPosition, site)
    if theirs <= ours then
        return false
    end
    local depth = math.min(ours, site.r * 0.5)
    local point = pointAt(site, bearing(site, position), depth)
    pushRoute(state, group, orbitPoint(point, position.y))
    state.mode = "dragging"
    state.target = contact.groupName
    state.since = now
    log(string.format("%s dragging %s into %s SAMs", group:getName(), contact.groupName,
        site.class))
    return true
end

-- A SAM of this flight's side has fired at an enemy aircraft close to it
-- since the drag began; returns the shot.
local function samFireNear(side, position, since)
    local range = TAI.option("dragSamRangeNm") * NM
    for _, fire in ipairs(TAI.samFires) do
        if fire.side == side and fire.time >= since and dist2d(fire.point, position) <= range then
            return fire
        end
    end
    return nil
end

local function flankPoint(position, contact)
    local unit = contact.units[1]
    local heading = unit and unitHeading(unit)
    local center = leadPosition(contact.group)
    if not center then
        return nil
    end
    if not heading then
        heading = bearing(position, center)
    end
    -- Off the enemy's beam, on whichever side we are already on.
    local left = pointAt(center, heading + math.pi / 2, 12 * NM)
    local right = pointAt(center, heading - math.pi / 2, 12 * NM)
    local point = dist2d(position, left) <= dist2d(position, right) and left or right
    point.y = position.y
    return point
end

local function updateDrag(side, picture, now)
    local breakRange = TAI.option("dragBreakRangeNm") * NM
    local maxTime = TAI.option("dragMaxSecs")
    for index, flight in ipairs(TAI.flights) do
        local state = stateFor(index)
        if flight.side == side and flight.role == "cap"
            and (state.mode == "dragging" or state.mode == "flanking")
        then
            local group = TAI.flightGroup(flight)
            local position = group and leadPosition(group)
            local contact = picture[state.target or ""]
            if not group or not position then
                state.mode = "dead"
            elseif not contact then
                endDrag(state, group, now, "target gone", false)
            elseif TAI.aamCount(group) == 0 then
                endDrag(state, group, now, "out of missiles", false)
            elseif state.mode == "dragging" then
                local fire = samFireNear(side, position, state.since)
                local closest = groupDistance(group, contact.group)
                if fire then
                    -- The trap is sprung: take the shot's target if we can see it.
                    local victim = picture[fire.group] or contact
                    local point = flankPoint(position, victim)
                    if point then
                        pushRoute(state, group, {
                            type = "Turning Point", action = "Turning Point",
                            x = point.x, y = point.z, alt = point.y,
                            alt_type = "BARO", speed = 300, speed_locked = true,
                            ETA_locked = false,
                        })
                        state.mode = "flanking"
                        state.target = victim.groupName
                        state.flank = point
                        state.since = now
                        log(string.format("%s SAM fired, flanking %s", group:getName(),
                            victim.groupName))
                    end
                elseif closest and closest <= breakRange then
                    -- The enemy caught up before the SAM fired: fight.
                    popRoute(state, group)
                    commitTo(state, group, contact, {}, now, "caught by")
                elseif now - state.since > maxTime then
                    endDrag(state, group, now, "no SAM shot", true)
                end
            else -- flanking
                local arrived = state.flank and dist2d(position, { x = state.flank.x, z = state.flank.z }) < 5 * NM
                if arrived or now - state.since > 45 then
                    popRoute(state, group)
                    commitTo(state, group, contact, {}, now, "ambushing")
                end
            end
        end
    end
end

local function commitNewTargets(side, picture, assigned, now)
    local commitRange = TAI.option("commitRangeNm") * NM
    local leash = TAI.option("leashRangeNm") * NM
    for index, flight in ipairs(TAI.flights) do
        local state = stateFor(index)
        if flight.side == side and flight.role == "cap"
            and state.mode == "normal" and now >= state.cooldownUntil
        then
            local group = TAI.flightGroup(flight)
            local position = group and leadPosition(group)
            if position and isAirborne(group) and TAI.aamCount(group) > 0
                and (not flight.anchor or dist2d(position, flight.anchor) <= leash)
            then
                local best, bestScore
                for name, contact in pairs(picture) do
                    local contactPosition = leadPosition(contact.group)
                    if contactPosition
                        and (assigned[name] or 0) < #contact.units
                        and (not flight.anchor or dist2d(contactPosition, flight.anchor) <= leash)
                    then
                        local range = groupDistance(group, contact.group)
                            or dist2d(position, contactPosition)
                        if range <= commitRange then
                            -- Closest first, but bombers and support aircraft
                            -- are worth a detour.
                            local score = range - (contact.highValue and 20 * NM or 0)
                            if not bestScore or score < bestScore then
                                best, bestScore = contact, score
                            end
                        end
                    end
                end
                if best and not tryDrag(side, flight, state, group, best, now) then
                    commitTo(state, group, best, assigned, now, "committing on")
                end
            end
        end
    end
end

-- Anything that gets inside merge range gets engaged, whether or not it is
-- within commit range or leash. Two flights should never pass each other
-- without noticing: every aircraft of the contact counts, not just its leader.
local function updateMerges(side, picture, assigned, now)
    local mergeRange = TAI.option("mergeRangeNm") * NM
    for index, flight in ipairs(TAI.flights) do
        local state = stateFor(index)
        if flight.side == side and (flight.role == "cap" or flight.role == "fighter")
            and state.mode == "normal" and now >= state.cooldownUntil
        then
            local group = TAI.flightGroup(flight)
            if group and isAirborne(group) and TAI.aamCount(group) > 0 then
                local best, bestRange
                for _, contact in pairs(picture) do
                    local range = groupDistance(group, contact.group)
                    if range and range <= mergeRange and (not bestRange or range < bestRange) then
                        best, bestRange = contact, range
                    end
                end
                if best then
                    commitTo(state, group, best, assigned, now, "merging with")
                end
            end
        end
    end
end

-- True if any managed flight is airborne and near an enemy aircraft, so the
-- script should be looking more often.
local function isHot(side, picture)
    local hotRange = TAI.option("hotRangeNm") * NM
    for _, flight in ipairs(TAI.flights) do
        if flight.side == side then
            local group = TAI.flightGroup(flight)
            local position = group and leadPosition(group)
            if position and isAirborne(group) then
                for _, contact in pairs(picture) do
                    local range = groupDistance(group, contact.group)
                    if range and range <= hotRange then
                        return true
                    end
                end
            end
        end
    end
    return false
end

local function updateRetreats(side, picture)
    local ratio = TAI.option("outnumberedRatio")
    local lowMissiles = TAI.option("lowMissilesPerAircraft")
    local range = TAI.option("fighterThreatRangeNm") * NM
    for index, flight in ipairs(TAI.flights) do
        local state = stateFor(index)
        if flight.side == side and (flight.role == "fighter" or flight.role == "cap") then
            if state.mode == "normal" or state.mode == "committed" then
                local group = TAI.flightGroup(flight)
                local position = group and leadPosition(group)
                if position and isAirborne(group) then
                    local own = #aliveUnits(group)
                    local enemies = TAI.fightersNear(picture, position, range)
                    if own > 0 and enemies >= own * ratio
                        and TAI.aamCount(group) < own * lowMissiles
                    then
                        TAI.sendHome(index, flight, group, "retreating",
                            string.format("%d enemy fighters vs %d, low on missiles", enemies, own))
                    end
                end
            end
        end
    end
end

-- Whether the package still has a fighter escort that is doing its job.
local function escortStatus(package)
    local planned, alive = false, false
    for index, flight in ipairs(TAI.flights) do
        if flight.package == package and flight.role == "fighter" and flight.escort then
            planned = true
            local state = stateFor(index)
            local group = TAI.flightGroup(flight)
            if group then
                state.seenAlive = true
                if state.mode ~= "retreating" then
                    alive = true
                end
            elseif not state.seenAlive then
                -- Hasn't spawned yet; give it the benefit of the doubt.
                alive = true
            end
        end
    end
    return planned, alive
end

local function updateStrikers(side, picture)
    local threatRange = TAI.option("fighterThreatRangeNm") * NM
    local jettisonRange = TAI.option("jettisonRangeNm") * NM
    for index, flight in ipairs(TAI.flights) do
        local state = stateFor(index)
        if flight.side == side and flight.role == "striker" and state.mode == "normal" then
            local group = TAI.flightGroup(flight)
            local position = group and leadPosition(group)
            if position and isAirborne(group) then
                if TAI.option("enableJettison") and not state.jettisonAllowed
                    and TAI.fightersNear(picture, position, jettisonRange) > 0
                then
                    group:getController():setOption(AI.Option.Air.id.PROHIBIT_JETTISON, false)
                    state.jettisonAllowed = true
                    log(group:getName() .. " cleared to jettison")
                end

                if flight.target then
                    local toTarget = dist2d(position, flight.target)
                    -- Once a flight is in the target area it's committed.
                    if toTarget < 15 * NM then
                        state.reachedTarget = true
                    end
                    if TAI.option("enableStrikeAbort") and not state.reachedTarget then
                        local planned, alive = escortStatus(flight.package)
                        local exposed = (planned and not alive)
                            or (not planned and TAI.option("abortUnescorted"))
                        local enemies = TAI.fightersNear(picture, position, threatRange)
                        if exposed and enemies > 0 and enemies >= #aliveUnits(group) then
                            TAI.sendHome(index, flight, group, "aborted",
                                string.format("no escort, %d enemy fighters", enemies))
                        end
                    end
                end
            end
        end
    end
end

-------------------------------------------------------------------------------
-- SEAD / DEAD profiles
--
-- A planned SEAD or DEAD route is one straight line to the site. Here each
-- flight in a package draws its own profile and approach, so the defence sees
-- several different threats at once instead of one:
--   * high: stays at altitude and shoots from standoff;
--   * low: terrain-hugging ingress, climbs to pop up for the shot just outside
--     the site's reach, then goes back down and leaves the way it came.
-- Flights in a package come in from different bearings around the target and
-- the script slows or speeds each so they arrive together. The original
-- target waypoint, with its tasks, is kept: only the way there changes.
-------------------------------------------------------------------------------

local SEAD_PROFILES = {
    -- High keeps out of the big envelopes; SHORAD, AAA and MANPADS can't
    -- reach it. Low has to stay out of every one of them.
    high = { name = "high", ipRange = 40 * NM, ipAlt = 9000, ipAltType = "BARO",
             speed = 250, avoid = { mr = true, lr = true } },
    low = { name = "low", ipRange = 30 * NM, ipAlt = 150, ipAltType = "RADIO",
            popRange = 14 * NM, popAlt = 2500, speed = 240, egressRange = 20 * NM,
            avoid = { manpads = true, aaa = true, shorad = true, mr = true, lr = true } },
}

-- Degrees around the approach bearing, in the order flights of a package take
-- them.
local AXIS_OFFSETS = { 0, 70, -70, 140, -140, 180 }

local function isSeadFlight(flight)
    local flightType = flight.flightType and string.upper(flight.flightType)
    return flight.role == "striker" and (flightType == "SEAD" or flightType == "DEAD")
end

local function packageRecord(package)
    local record = TAI.seadPackages[package]
    if not record then
        record = { count = 0, low = 0, high = 0 }
        TAI.seadPackages[package] = record
    end
    return record
end

-- Chooses high or low for the next flight of a package. Mostly follows the
-- configured mix, but a package whose flights have all drawn the same profile
-- so far tends to get the other one, so there is variety to defend against.
function TAI.pickSeadProfile(package)
    local record = packageRecord(package)
    local lowPercent = TAI.option("seadLowPercent")
    local low = math.random(100) <= lowPercent
    if lowPercent > 0 and lowPercent < 100 and record.count > 0 then
        local previous = low and record.low or record.high
        if previous == record.count and math.random() < 0.75 then
            low = not low
        end
    end
    local name = low and "low" or "high"
    record[name] = record[name] + 1
    return SEAD_PROFILES[name]
end

-- The bearing (from the target) this package member will come in on.
function TAI.pickSeadAxis(package, approach)
    local record = packageRecord(package)
    local offset = AXIS_OFFSETS[(record.count % #AXIS_OFFSETS) + 1]
    record.count = record.count + 1
    local jitter = math.random(-15, 15)
    return approach + math.rad(offset + jitter)
end

-- Air defence sites of the enemy that a profile has to stay out of, as
-- circles. The target's own site (and the SHORAD that guards it) is excluded:
-- the pop-up point is placed outside its reach.
local SEAD_CLUSTER_RADIUS = 8 * NM

local function seadCircles(profile, side, target, now)
    local circles = {}
    if not TAI.option("seadAvoidSams") then
        return circles
    end
    for _, site in ipairs(TAI.samThreats(3 - side, now)) do
        if profile.avoid[site.class] and site.unit:isExist()
            and dist2d(site, target) > SEAD_CLUSTER_RADIUS
        then
            table.insert(circles, { x = site.x, z = site.z, r = site.r })
        end
    end
    return circles
end

local function insideAny(point, circles, margin)
    for _, circle in ipairs(circles) do
        if dist2d(point, circle) < circle.r + margin then
            return true
        end
    end
    return false
end

-- Where the new legs go. `start` is the flight's position, `target` the site,
-- `circles` the other air defence to stay out of. The attack itself (initial
-- point, pop-up, the run at the site, the way out) is flown as drawn, so a
-- plan whose attack legs touch a circle is refused; only the way to the
-- initial point is bent around threats. Returns nil if there is no safe plan.
function TAI.planSead(profile, start, target, axis, circles, margin)
    circles = circles or {}
    margin = margin or 0
    local distance = dist2d(start, target)
    local ipRange = math.min(profile.ipRange, distance - 3 * NM)
    if ipRange < 12 * NM then
        return nil
    end
    local plan = { profile = profile, ip = pointAt(target, axis, ipRange), detours = {} }
    plan.ip.alt, plan.ip.altType = profile.ipAlt, profile.ipAltType
    local attack = { plan.ip }
    if profile.popRange and profile.popRange < ipRange then
        plan.pop = pointAt(target, axis, profile.popRange)
        plan.pop.alt, plan.pop.altType = profile.popAlt, "RADIO"
        table.insert(attack, plan.pop)
    end
    table.insert(attack, target)
    if profile.egressRange then
        plan.egress = pointAt(target, axis, profile.egressRange)
        plan.egress.alt, plan.egress.altType = profile.ipAlt, profile.ipAltType
        table.insert(attack, plan.egress)
    end
    for i, point in ipairs(attack) do
        if insideAny(point, circles, margin) then
            return nil
        end
        if i > 1 and not TAI.legIsClear(attack[i - 1], point, circles, margin) then
            return nil
        end
    end

    local approach = TAI.routeAround({ start, plan.ip }, circles, margin)
    if not approach then
        return nil
    end
    local path = { start }
    for i = 2, #approach - 1 do
        local detour = { x = approach[i].x, z = approach[i].z,
                         alt = profile.ipAlt, altType = profile.ipAltType }
        table.insert(plan.detours, detour)
        table.insert(path, detour)
    end
    table.insert(path, plan.ip)
    if plan.pop then
        table.insert(path, plan.pop)
    end
    table.insert(path, target)
    local length = 0
    for i = 2, #path do
        length = length + dist2d(path[i - 1], path[i])
    end
    plan.length = length
    return plan
end

-- A plan for the drawn profile that keeps clear of other air defence. If the
-- chosen approach bearing won't do, tries others around the target, and a low
-- profile that can't find any falls back to a high one.
local SEAD_BEARING_TRIES = { 0, 25, -25, 50, -50, 75, -75, 100, -100 }

function TAI.safeSeadPlan(profile, member, axis, side, now)
    local margin = TAI.option("seadAvoidMarginNm") * NM
    local candidates = { profile }
    if profile.name == "low" then
        table.insert(candidates, SEAD_PROFILES.high)
    end
    for _, candidate in ipairs(candidates) do
        local circles = seadCircles(candidate, side, member.flight.target, now)
        for _, offset in ipairs(SEAD_BEARING_TRIES) do
            local tried = axis + math.rad(offset)
            local plan = TAI.planSead(candidate, member.position, member.flight.target,
                tried, circles, margin)
            if plan then
                plan.axis = tried
                return plan
            end
        end
    end
    return nil
end

local function seadPoint(point, speed)
    return {
        type = "Turning Point",
        action = "Turning Point",
        x = point.x,
        y = point.z,
        alt = point.alt,
        alt_type = point.altType,
        speed = speed,
        speed_locked = true,
        ETA_locked = false,
    }
end

-- The index of the route point that is the attack: the one closest to the
-- target, if any is within 10 nm of it.
local function targetIndex(route, target)
    local best, bestRange
    for i, point in ipairs(route) do
        if point.x and point.y then
            local range = dist2d({ x = point.x, z = point.y }, target)
            if not bestRange or range < bestRange then
                best, bestRange = i, range
            end
        end
    end
    if best and bestRange <= 10 * NM then
        return best
    end
    return nil
end

-- The flight's own route with the way to the target replaced. Everything from
-- the target waypoint on (its tasks, the egress, the landing) is kept.
function TAI.seadRoute(route, index, plan, speed)
    local points = {}
    for _, detour in ipairs(plan.detours or {}) do
        table.insert(points, seadPoint(detour, speed))
    end
    table.insert(points, seadPoint(plan.ip, speed))
    if plan.pop then
        table.insert(points, seadPoint(plan.pop, speed))
    end
    local attack = mist.utils.deepCopy(route[index])
    attack.speed = speed
    attack.speed_locked = true
    attack.ETA_locked = false
    if plan.profile.popAlt then
        attack.alt = plan.profile.popAlt
        attack.alt_type = "RADIO"
    end
    table.insert(points, attack)
    if plan.egress then
        table.insert(points, seadPoint(plan.egress, speed))
    end
    for i = index + 1, #route do
        table.insert(points, route[i])
    end
    return points
end

local function updateSead(side, now)
    local startRange = TAI.option("seadStartRangeNm") * NM
    local pending = {}
    for index, flight in ipairs(TAI.flights) do
        local state = stateFor(index)
        if flight.side == side and isSeadFlight(flight) and flight.target
            and state.mode == "normal" and not state.seadPlanned
            and not state.reachedTarget
        then
            local group = TAI.flightGroup(flight)
            local position = group and leadPosition(group)
            if position and isAirborne(group)
                and dist2d(position, flight.target) <= startRange
            then
                pending[flight.package] = pending[flight.package] or {}
                table.insert(pending[flight.package], {
                    index = index, flight = flight, state = state,
                    group = group, position = position,
                })
            end
        end
    end

    for package, members in pairs(pending) do
        local planned = {}
        for _, member in ipairs(members) do
            member.state.seadPlanned = true
            local route = (function()
                local ok, result = pcall(mist.getGroupRoute, flightGroupName(member.flight), true)
                return ok and type(result) == "table" and result or nil
            end)()
            local index = route and targetIndex(route, member.flight.target)
            if index then
                local approach = bearing(member.flight.target, member.position)
                local profile = TAI.pickSeadProfile(package)
                local axis = TAI.pickSeadAxis(package, approach)
                local plan = TAI.safeSeadPlan(profile, member, axis, side, now)
                if plan then
                    member.route, member.index, member.plan = route, index, plan
                    table.insert(planned, member)
                else
                    log(string.format("%s: no approach clear of other air defence, "
                        .. "keeping the planned route", member.group:getName()))
                end
            end
        end

        -- Everyone arrives together: the longest leg at its profile speed
        -- sets the time, the others slow down (or hurry) to match it.
        local arrival = 0
        for _, member in ipairs(planned) do
            arrival = math.max(arrival, member.plan.length / member.plan.profile.speed)
        end
        for _, member in ipairs(planned) do
            local speed = member.plan.profile.speed
            if TAI.option("seadSyncArrival") and arrival > 0 then
                speed = math.max(150, math.min(300, member.plan.length / arrival))
            end
            local points = TAI.seadRoute(member.route, member.index, member.plan, speed)
            member.group:getController():setTask({
                id = "Mission",
                params = { route = { points = points } },
            })
            member.state.seadProfile = member.plan.profile.name
            log(string.format("%s %s %s approach, %.0f deg, %.0f m/s",
                member.group:getName(), member.flight.flightType,
                member.plan.profile.name, math.deg(member.plan.axis),
                speed))
        end
    end
end

-------------------------------------------------------------------------------
-- Missile defence
--
-- DCS gives scripts no view of an AI aircraft's RWR, and the AI's own reaction
-- to a warning is a token crank. The real signals a script does get are the
-- missile events: a shot event, the weapon's target and the weapon's position.
-- So this reacts to those, the moment an RWR would be telling the pilot:
--   * semi-active radar missile: at launch (the shooter has to keep a lock);
--   * active radar missile: when it is close enough to have gone active
--     (defenseActiveRangeNm), because there is no warning before that.
-- The pilot assumes a launch and goes cold. How well it defends is set by the
-- AI skill of the flight (exported per flight), or by defenseSkillOverride.
-------------------------------------------------------------------------------

-- Weapon.GuidanceType values (not always present in the scripting environment).
local GUIDANCE_RADAR_ACTIVE = 3
local GUIDANCE_RADAR_SEMI_ACTIVE = 4

local SKILL_RANK = { Average = 1, Good = 2, High = 3, Excellent = 4, Random = 3 }

-- rank: how good the pilot is. react: seconds between the warning and the
-- pilot doing something about it. style: "cold" turns tail to the threat,
-- "notch" beams it. drop: metres of altitude traded away. minAgl: floor.
local DEFENSE_PROFILES = {
    [1] = { react = 4, style = "cold", drop = 0, minAgl = 600, flip = false },
    [2] = { react = 2, style = "cold", drop = 1500, minAgl = 600, flip = false },
    [3] = { react = 1, style = "notch", drop = 3000, minAgl = 500, flip = false },
    [4] = { react = 0, style = "notch", drop = 6000, minAgl = 350, flip = true },
}

function TAI.defenseProfile(skill)
    local override = tonumber(TAI.option("defenseSkillOverride")) or 0
    local rank = override
    if rank < 1 or rank > 4 then
        rank = SKILL_RANK[skill or "High"] or 3
    end
    local profile = DEFENSE_PROFILES[rank]
    return profile, rank
end

local function normalise(angle)
    while angle > math.pi do angle = angle - 2 * math.pi end
    while angle < -math.pi do angle = angle + 2 * math.pi end
    return angle
end

local function groundHeight(point)
    if land and land.getHeight then
        local ok, height = pcall(land.getHeight, { x = point.x, y = point.z })
        if ok and height then
            return height
        end
    end
    return 0
end

-- Pure planning step: where the flight should go to defend. `threat` is the
-- point the missile is coming from, `side` is +1/-1 for which way to beam
-- (nil = whichever is closer to the current heading), `heading` is the current
-- heading. Returns { heading, altitude, speed }.
function TAI.planDefense(profile, own, threatPoint, heading, side)
    local toThreat = bearing(own, threatPoint)
    local out
    if profile.style == "cold" then
        out = toThreat + math.pi
    else
        if side == nil then
            local left = toThreat + math.pi / 2
            local right = toThreat - math.pi / 2
            if heading == nil
                or math.abs(normalise(left - heading)) <= math.abs(normalise(right - heading))
            then
                side = 1
            else
                side = -1
            end
        end
        out = toThreat + side * math.pi / 2
    end
    local floor = groundHeight(own) + profile.minAgl
    local altitude = math.max(floor, own.y - profile.drop)
    if altitude > own.y then
        altitude = own.y
    end
    return { heading = normalise(out), altitude = altitude, speed = 320, side = side }
end

local function defenseWaypoint(own, plan)
    local distance = 25 * NM
    return {
        type = "Turning Point",
        action = "Turning Point",
        x = own.x + math.cos(plan.heading) * distance,
        y = own.z + math.sin(plan.heading) * distance,
        alt = plan.altitude,
        alt_type = "BARO",
        speed = plan.speed,
        speed_locked = true,
        ETA_locked = false,
    }
end

local function applyDefense(state, group, own, plan)
    local controller = group:getController()
    if state.defensePushed then
        pcall(controller.popTask, controller)
    end
    pcall(controller.pushTask, controller, {
        id = "Mission",
        params = { route = { points = { defenseWaypoint(own, plan) } } },
    })
    state.defensePushed = true
end

local function defenseOptions(group)
    local controller = group:getController()
    local air = AI.Option.Air
    controller:setOption(air.id.REACTION_ON_THREAT, air.val.REACTION_ON_THREAT.EVADE_FIRE)
    if air.id.FLARE_USING and air.val.FLARE_USING then
        controller:setOption(air.id.FLARE_USING, air.val.FLARE_USING.AGAINST_FIRED_MISSILE)
    end
    if air.id.ECM_USING and air.val.ECM_USING then
        controller:setOption(air.id.ECM_USING, air.val.ECM_USING.ALWAYS_USE)
    end
end

local function threatenedFlight(unitName)
    return TAI.unitFlight and TAI.unitFlight[unitName]
end

-- A missile has been fired. Tracks it if it is a radar missile aimed at one of
-- the flights this script manages.
function TAI.onShot(event, now)
    if not TAI.flights then
        return
    end
    TAI.noteSamFire(event, now)
    if not TAI.option("enableDefense") then
        return
    end
    local weapon = event.weapon
    if not weapon then
        return
    end
    local okDesc, desc = pcall(weapon.getDesc, weapon)
    if not okDesc or not desc or desc.category ~= Weapon.Category.MISSILE then
        return
    end
    if desc.guidance ~= GUIDANCE_RADAR_ACTIVE and desc.guidance ~= GUIDANCE_RADAR_SEMI_ACTIVE then
        return
    end
    local okTarget, target = pcall(weapon.getTarget, weapon)
    if not okTarget or not target then
        return
    end
    local okName, targetName = pcall(target.getName, target)
    local index = okName and threatenedFlight(targetName)
    if not index then
        return
    end
    table.insert(TAI.threats, {
        weapon = weapon,
        shooter = event.initiator,
        targetName = targetName,
        flightIndex = index,
        semiActive = desc.guidance == GUIDANCE_RADAR_SEMI_ACTIVE,
        firedAt = now,
    })
    TAI.startDefenseLoop(now)
end

function TAI.startDefenseLoop(now)
    if TAI.defenseLoopRunning then
        return
    end
    TAI.defenseLoopRunning = true
    timer.scheduleFunction(function(_, t)
        local ok, err = pcall(TAI.defenseUpdate, t)
        if not ok then
            env.error("DCSRetribution|TacticalAI: " .. tostring(err))
        end
        if #TAI.threats > 0 or next(TAI.defending) ~= nil then
            return t + 2
        end
        TAI.defenseLoopRunning = false
        return nil
    end, nil, now + 1)
end

local function endDefense(index, state, group, reason)
    if state.defensePushed then
        local controller = group:getController()
        pcall(controller.popTask, controller)
    end
    state.defensePushed = false
    state.mode = state.modeBeforeDefense or "normal"
    state.modeBeforeDefense = nil
    state.defenseSide = nil
    TAI.defending[index] = nil
    log(string.format("%s defence over (%s)", group:getName(), reason))
end

-- Runs every couple of seconds while a missile is in the air or a flight is
-- still defending.
function TAI.defenseUpdate(now)
    local activeRange = TAI.option("defenseActiveRangeNm") * NM
    local hold = TAI.option("defenseHoldSecs")
    local live = {}
    local latest = {}
    for _, threat in ipairs(TAI.threats) do
        local flight = TAI.flights[threat.flightIndex]
        local target = Unit.getByName(threat.targetName)
        local okWeapon, exists = pcall(threat.weapon.isExist, threat.weapon)
        if flight and target and target:isExist() and okWeapon and exists then
            table.insert(live, threat)
            local weaponPoint = threat.weapon:getPoint()
            local targetPoint = target:getPoint()
            local armed = threat.semiActive
                or dist2d(weaponPoint, targetPoint) <= activeRange
            if armed then
                threat.armedAt = threat.armedAt or now
                threat.lastPoint = weaponPoint
                latest[threat.flightIndex] = threat
            end
        end
    end
    TAI.threats = live

    for index, threat in pairs(latest) do
        local flight = TAI.flights[index]
        local state = stateFor(index)
        local group = TAI.flightGroup(flight)
        local target = Unit.getByName(threat.targetName)
        if group and target and state.mode ~= "retreating" and state.mode ~= "aborted"
            and state.mode ~= "dead"
        then
            local profile = TAI.defenseProfile(flight.skill)
            state.lastThreatAt = now
            if now - threat.armedAt >= profile.react then
                local own = target:getPoint()
                -- Beam/turn away from where the missile is coming from.
                local source = threat.weapon:getPoint() or threat.lastPoint
                local weaponRange = dist2d(own, source)
                local flip = profile.flip and weaponRange < 6 * NM
                    and state.defenseSide ~= nil and not state.flipped
                local side = state.defenseSide
                if flip then
                    side = -side
                    state.flipped = true
                end
                local plan = TAI.planDefense(profile, own, source, unitHeading(target), side)
                if state.mode ~= "defending" or flip then
                    if state.mode ~= "defending" then
                        state.modeBeforeDefense = state.mode
                        state.mode = "defending"
                        state.flipped = false
                        pcall(defenseOptions, group)
                        TAI.defending[index] = true
                        log(string.format("%s defending (%s, %s)", group:getName(),
                            threat.semiActive and "SARH launch" or "ARH active",
                            profile.style))
                    end
                    state.defenseSide = plan.side
                    applyDefense(state, group, own, plan)
                end
            end
        end
    end

    for index in pairs(TAI.defending) do
        local state = stateFor(index)
        local flight = TAI.flights[index]
        local group = flight and TAI.flightGroup(flight)
        if not group then
            TAI.defending[index] = nil
        elseif not latest[index] and now - (state.lastThreatAt or 0) >= hold then
            endDefense(index, state, group, "missile gone")
        end
    end
end

local function registerShotHandler()
    if TAI.shotHandlerRegistered or not (world and world.addEventHandler) then
        return
    end
    TAI.shotHandlerRegistered = true
    world.addEventHandler({
        onEvent = function(_, event)
            if event and event.id == world.event.S_EVENT_SHOT then
                local ok, err = pcall(TAI.onShot, event, timer.getTime())
                if not ok then
                    env.error("DCSRetribution|TacticalAI: " .. tostring(err))
                end
            end
        end,
    })
end

-------------------------------------------------------------------------------
-- Main loop
-------------------------------------------------------------------------------

local function loadFlights()
    local data = dcsRetribution and dcsRetribution.TacticalAI
    if type(data) ~= "table" or type(data.flights) ~= "table" then
        return nil
    end
    local flights = {}
    for _, raw in ipairs(data.flights) do
        local flight = {
            units = raw.units or {},
            side = tonumber(raw.side),
            role = raw.role,
            flightType = raw.flightType,
            package = raw.package,
            escort = raw.escort == "true",
            skill = raw.skill,
        }
        if raw.anchorX and raw.anchorY then
            flight.anchor = { x = tonumber(raw.anchorX), z = tonumber(raw.anchorY) }
        end
        if raw.targetX and raw.targetY then
            flight.target = { x = tonumber(raw.targetX), z = tonumber(raw.targetY) }
        end
        table.insert(flights, flight)
    end
    return flights
end

function TAI.update(now)
    if not TAI.flights then
        TAI.flights = loadFlights()
        if not TAI.flights then
            return
        end
        TAI.unitFlight = {}
        for index, flight in ipairs(TAI.flights) do
            for _, name in ipairs(flight.units) do
                TAI.unitFlight[name] = index
            end
        end
        registerShotHandler()
        log(string.format("managing %d AI flights", #TAI.flights))
    end

    refreshEwrCache(now)
    local hot = false
    for _, side in ipairs({ 1, 2 }) do
        local picture = TAI.buildPicture(side, now)
        local assigned = {}
        if TAI.option("enableCommit") then
            assigned = updateCommitted(side, now)
            updateDrag(side, picture, now)
            commitNewTargets(side, picture, assigned, now)
        end
        if TAI.option("enableMerge") then
            updateMerges(side, picture, assigned, now)
        end
        if TAI.option("enableRetreat") then
            updateRetreats(side, picture)
        end
        updateStrikers(side, picture)
        if TAI.option("enableSead") then
            updateSead(side, now)
        end
        hot = hot or isHot(side, picture)
    end
    TAI.hot = hot
end

function TAI.tick(_, now)
    local ok, err = pcall(TAI.update, now)
    if not ok then
        env.error("DCSRetribution|TacticalAI: " .. tostring(err))
    end
    if TAI.hot then
        return now + math.min(TAI.option("fastIntervalSecs"), TAI.option("updateIntervalSecs"))
    end
    return now + TAI.option("updateIntervalSecs")
end

timer.scheduleFunction(TAI.tick, nil, timer.getTime() + 10)
