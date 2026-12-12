local unitPayloads = {
	["name"] = "MiG-31K",
	["payloads"] = {
		[1] = {
			["name"] = "Retribution Strike",
			["pylons"] = {
				[1] = {
					["CLSID"] = "{MiG-31K_Kinzhal}",
					["num"] = 1,
				},
			},
			["tasks"] = {
				[1] = 33,
				[2] = 34,
			},
		},
		[2] = {
			["name"] = "Kinzhal (AI only)",
			["pylons"] = {
				[1] = {
					["CLSID"] = "{MiG-31K_Kinzhal_AI}",
					["num"] = 1,
				},
			},
			["tasks"] = {
				[1] = 33,
				[2] = 34,
			},
		},
	},
	["tasks"] = {},
	["unitType"] = "MiG-31K",
}
return unitPayloads
