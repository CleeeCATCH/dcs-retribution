from typing import Any, Dict, Optional, Type

from dcs.planes import F_16C_50

from pydcs_extensions.pylon_injector import inject_pylon, eject_pylon
from pydcs_extensions.weapon_injector import inject_weapons


class WeaponsF16V:
    """Stores added to the stock F-16C_50 by the "F-16V" mod by Pobit.

    The mod installs into the core game (CoreMods/aircraft/F-16C bl.50 AI) and
    patches the stock F-16C_50 rather than adding a new airframe, so pydcs knows
    the aircraft but not these CLSIDs. They are declared in the mod's
    F16V_Weapons folder (GBU39.lua, GBU53.lua, SDB_Loadout.lua, CFT_Loadouts.lua,
    AUX_Loadouts.lua and AAQ13_Loadouts.lua) and wired to the pylons by
    F16V_Weapons/loadouts.lua.

    Newer versions of the mod bundle all of this into F16V_Weapons/register.lua.
    Each weapon pack is a separate module of the mod, and DCS marks its stores
    obsolete if the player does not have that module.

    Left out: the PIDS+ variants of stock stores, the EWNS and dorsal spine pods,
    and the loadouts that need the mod's "beast loadouts" option.

    Weights derived from a stock store use the pydcs weight. A BRU-57 is taken as
    112 kg, the mod's own fallback value.

    The mod gives its SDBs a mass of 130 kg and the BRU-61/A rack 145 kg. The CFT
    pair is 408.2 kg dry plus 3060 lb of fuel.
    """

    BRU_61_A_with_1_x_GBU_39_B_SDB = {
        "clsid": "{F16V_BRU61_1*GBU39}",
        "name": "BRU-61/A with 1 x GBU-39/B SDB",
        "weight": 275,
    }
    BRU_61_A_with_2_x_GBU_39_B_SDB = {
        "clsid": "{F16V_BRU61_2*GBU39}",
        "name": "BRU-61/A with 2 x GBU-39/B SDB",
        "weight": 405,
    }
    BRU_61_A_with_3_x_GBU_39_B_SDB = {
        "clsid": "{F16V_BRU61_3*GBU39}",
        "name": "BRU-61/A with 3 x GBU-39/B SDB",
        "weight": 535,
    }
    BRU_61_A_with_4_x_GBU_39_B_SDB = {
        "clsid": "{F16V_BRU61_4*GBU39}",
        "name": "BRU-61/A with 4 x GBU-39/B SDB",
        "weight": 665,
    }
    BRU_61_A_with_1_x_GBU_53_B_SDB_II = {
        "clsid": "{F16V_BRU61_1*GBU53}",
        "name": "BRU-61/A with 1 x GBU-53/B SDB II",
        "weight": 275,
    }
    BRU_61_A_with_2_x_GBU_53_B_SDB_II = {
        "clsid": "{F16V_BRU61_2*GBU53}",
        "name": "BRU-61/A with 2 x GBU-53/B SDB II",
        "weight": 405,
    }
    BRU_61_A_with_3_x_GBU_53_B_SDB_II = {
        "clsid": "{F16V_BRU61_3*GBU53}",
        "name": "BRU-61/A with 3 x GBU-53/B SDB II",
        "weight": 535,
    }
    BRU_61_A_with_4_x_GBU_53_B_SDB_II = {
        "clsid": "{F16V_BRU61_4*GBU53}",
        "name": "BRU-61/A with 4 x GBU-53/B SDB II",
        "weight": 665,
    }
    F_16V_CFT__3060_lb_FUEL = {
        "clsid": "{F16V_cft_03}",
        "name": "CFT - 3060 lb FUEL",
        "weight": 408.2 + 3060 * 0.45359237,
    }
    F_16V_AUX = {
        "clsid": "{F16V_aux_02}",
        "name": "AUX",
        "weight": 0,
    }
    AN_AAQ_13 = {
        "clsid": "{F16V_aaq13_pod}",
        "name": "AN/AAQ-13",
        "weight": 204.6,
    }

    AIM_120C_7_AMRAAM = {
        "clsid": "{POBIT_F16V_AIM120C7}",
        "name": "AIM-120C-7 AMRAAM",
        "weight": 161.48,
    }
    AIM_120D_AMRAAM = {
        "clsid": "{POBIT_F16V_AIM120D}",
        "name": "AIM-120D AMRAAM",
        "weight": 161.48,
    }
    AIM_2000_IRIS_T = {
        "clsid": "{POBIT_F16V_AIM2000}",
        "name": "AIM-2000 IRIS-T",
        "weight": 112.5,
    }
    AGM_88F_HARM = {
        "clsid": "{POBIT_F16V_AGM88F}",
        "name": "AGM-88F HARM",
        "weight": 406.4,
    }
    AGM_88E_HARM = {
        "clsid": "{POBIT_F16V_AGM88E}",
        "name": "AGM-88E HARM",
        "weight": 406.4,
    }
    AGM_88J_HARM = {
        "clsid": "{POBIT_F16V_SIAW}",
        "name": "AGM-88J HARM",
        "weight": 361,
    }
    AGM_154C_JSOW = {
        "clsid": "{POBIT_F16V_AGM154C}",
        "name": "AGM-154C JSOW",
        "weight": 484,
    }
    BRU_57_with_2_x_AGM_154C_JSOW = {
        "clsid": "{POBIT_F16V_BRU57_2_AGM154C}",
        "name": "BRU-57 with 2 x AGM-154C JSOW",
        "weight": 112 + 2 * 484,
    }
    AGM_158B_JASSM_ER = {
        "clsid": "{POBIT_F16V_AGM158}",
        "name": "AGM-158B JASSM-ER",
        "weight": 675,
    }
    AGM_84H_SLAM_ER = {
        "clsid": "{POBIT_F16V_AGM84H}",
        "name": "AGM-84H SLAM-ER",
        "weight": 675,
    }
    AGM_84K_SLAM_ER = {
        "clsid": "{POBIT_F16V_AGM84K}",
        "name": "AGM-84K SLAM-ER",
        "weight": 675,
    }
    GBU_54_LJDAM = {
        "clsid": "{POBIT_F16V_GBU54}",
        "name": "GBU-54 LJDAM",
        "weight": 241,
    }
    BRU_57_with_2_x_GBU_54_LJDAM = {
        "clsid": "{POBIT_F16V_BRU57_2_GBU54}",
        "name": "BRU-57 with 2 x GBU-54 LJDAM",
        "weight": 112 + 2 * 241,
    }
    LJDAM_ER = {
        "clsid": "{POBIT_F16V_LJDAM_ER}",
        "name": "LJDAM-ER",
        "weight": 241,
    }
    BRU_57_with_2_x_LJDAM_ER = {
        "clsid": "{POBIT_F16V_BRU57_2_LJDAM_ER}",
        "name": "BRU-57 with 2 x LJDAM-ER",
        "weight": 112 + 2 * 241,
    }
    TER_9A_with_1_x_LAU_131_APKWS_M151 = {
        "clsid": "{POBIT_F16V_APKWS_M151}",
        "name": "TER-9/A with 1 x LAU-131 APKWS M151",
        "weight": 1 * 134.5 + 47.6,
    }
    TER_9A_with_2_x_LAU_131_APKWS_M151_2L = {
        "clsid": "{POBIT_F16V_APKWS_M151_BRU42_2L}",
        "name": "TER-9/A with 2 x LAU-131 APKWS M151 2L",
        "weight": 2 * 134.5 + 47.6,
    }
    TER_9A_with_2_x_LAU_131_APKWS_M151_2R = {
        "clsid": "{POBIT_F16V_APKWS_M151_BRU42_2R}",
        "name": "TER-9/A with 2 x LAU-131 APKWS M151 2R",
        "weight": 2 * 134.5 + 47.6,
    }
    TER_9A_with_3_x_LAU_131_APKWS_M151_3 = {
        "clsid": "{POBIT_F16V_APKWS_M151_BRU42_3}",
        "name": "TER-9/A with 3 x LAU-131 APKWS M151",
        "weight": 3 * 134.5 + 47.6,
    }
    TER_9A_with_1_x_LAU_131_APKWS_M282 = {
        "clsid": "{POBIT_F16V_APKWS_M282}",
        "name": "TER-9/A with 1 x LAU-131 APKWS M282",
        "weight": 1 * 148.5 + 47.6,
    }
    TER_9A_with_2_x_LAU_131_APKWS_M282_2L = {
        "clsid": "{POBIT_F16V_APKWS_M282_BRU42_2L}",
        "name": "TER-9/A with 2 x LAU-131 APKWS M282 2L",
        "weight": 2 * 148.5 + 47.6,
    }
    TER_9A_with_2_x_LAU_131_APKWS_M282_2R = {
        "clsid": "{POBIT_F16V_APKWS_M282_BRU42_2R}",
        "name": "TER-9/A with 2 x LAU-131 APKWS M282 2R",
        "weight": 2 * 148.5 + 47.6,
    }
    TER_9A_with_3_x_LAU_131_APKWS_M282_3 = {
        "clsid": "{POBIT_F16V_APKWS_M282_BRU42_3}",
        "name": "TER-9/A with 3 x LAU-131 APKWS M282",
        "weight": 3 * 148.5 + 47.6,
    }
    AN_AWW_13 = {
        "clsid": "{POBIT_F16V_AWW13}",
        "name": "AN/AWW-13 Data Link Pod",
        "weight": 200,
    }
    F_16V_AUX_Type_2 = {
        "clsid": "{POBIT_F16V_AUX_TYPE2}",
        "name": "AUX Type 2",
        "weight": 0,
    }
    F_16V_AUX_Type_3 = {
        "clsid": "{POBIT_F16V_AUX_TYPE3}",
        "name": "AUX Type 3",
        "weight": 0,
    }


inject_weapons(WeaponsF16V)


class F16VPylon3:
    BRU_61_A_with_1_x_GBU_39_B_SDB = (3, WeaponsF16V.BRU_61_A_with_1_x_GBU_39_B_SDB)
    BRU_61_A_with_2_x_GBU_39_B_SDB = (3, WeaponsF16V.BRU_61_A_with_2_x_GBU_39_B_SDB)
    BRU_61_A_with_3_x_GBU_39_B_SDB = (3, WeaponsF16V.BRU_61_A_with_3_x_GBU_39_B_SDB)
    BRU_61_A_with_4_x_GBU_39_B_SDB = (3, WeaponsF16V.BRU_61_A_with_4_x_GBU_39_B_SDB)
    BRU_61_A_with_1_x_GBU_53_B_SDB_II = (
        3,
        WeaponsF16V.BRU_61_A_with_1_x_GBU_53_B_SDB_II,
    )
    BRU_61_A_with_2_x_GBU_53_B_SDB_II = (
        3,
        WeaponsF16V.BRU_61_A_with_2_x_GBU_53_B_SDB_II,
    )
    BRU_61_A_with_3_x_GBU_53_B_SDB_II = (
        3,
        WeaponsF16V.BRU_61_A_with_3_x_GBU_53_B_SDB_II,
    )
    BRU_61_A_with_4_x_GBU_53_B_SDB_II = (
        3,
        WeaponsF16V.BRU_61_A_with_4_x_GBU_53_B_SDB_II,
    )
    AIM_120C_7_AMRAAM = (3, WeaponsF16V.AIM_120C_7_AMRAAM)
    AIM_120D_AMRAAM = (3, WeaponsF16V.AIM_120D_AMRAAM)
    AIM_2000_IRIS_T = (3, WeaponsF16V.AIM_2000_IRIS_T)
    AGM_88F_HARM = (3, WeaponsF16V.AGM_88F_HARM)
    AGM_88E_HARM = (3, WeaponsF16V.AGM_88E_HARM)
    AGM_88J_HARM = (3, WeaponsF16V.AGM_88J_HARM)
    AGM_154C_JSOW = (3, WeaponsF16V.AGM_154C_JSOW)
    BRU_57_with_2_x_AGM_154C_JSOW = (3, WeaponsF16V.BRU_57_with_2_x_AGM_154C_JSOW)
    AGM_158B_JASSM_ER = (3, WeaponsF16V.AGM_158B_JASSM_ER)
    AGM_84H_SLAM_ER = (3, WeaponsF16V.AGM_84H_SLAM_ER)
    AGM_84K_SLAM_ER = (3, WeaponsF16V.AGM_84K_SLAM_ER)
    GBU_54_LJDAM = (3, WeaponsF16V.GBU_54_LJDAM)
    BRU_57_with_2_x_GBU_54_LJDAM = (3, WeaponsF16V.BRU_57_with_2_x_GBU_54_LJDAM)
    LJDAM_ER = (3, WeaponsF16V.LJDAM_ER)
    BRU_57_with_2_x_LJDAM_ER = (3, WeaponsF16V.BRU_57_with_2_x_LJDAM_ER)
    TER_9A_with_1_x_LAU_131_APKWS_M151 = (
        3,
        WeaponsF16V.TER_9A_with_1_x_LAU_131_APKWS_M151,
    )
    TER_9A_with_2_x_LAU_131_APKWS_M151_2L = (
        3,
        WeaponsF16V.TER_9A_with_2_x_LAU_131_APKWS_M151_2L,
    )
    TER_9A_with_3_x_LAU_131_APKWS_M151_3 = (
        3,
        WeaponsF16V.TER_9A_with_3_x_LAU_131_APKWS_M151_3,
    )
    TER_9A_with_1_x_LAU_131_APKWS_M282 = (
        3,
        WeaponsF16V.TER_9A_with_1_x_LAU_131_APKWS_M282,
    )
    TER_9A_with_2_x_LAU_131_APKWS_M282_2L = (
        3,
        WeaponsF16V.TER_9A_with_2_x_LAU_131_APKWS_M282_2L,
    )
    TER_9A_with_3_x_LAU_131_APKWS_M282_3 = (
        3,
        WeaponsF16V.TER_9A_with_3_x_LAU_131_APKWS_M282_3,
    )


class F16VPylon7:
    BRU_61_A_with_1_x_GBU_39_B_SDB = (7, WeaponsF16V.BRU_61_A_with_1_x_GBU_39_B_SDB)
    BRU_61_A_with_2_x_GBU_39_B_SDB = (7, WeaponsF16V.BRU_61_A_with_2_x_GBU_39_B_SDB)
    BRU_61_A_with_3_x_GBU_39_B_SDB = (7, WeaponsF16V.BRU_61_A_with_3_x_GBU_39_B_SDB)
    BRU_61_A_with_4_x_GBU_39_B_SDB = (7, WeaponsF16V.BRU_61_A_with_4_x_GBU_39_B_SDB)
    BRU_61_A_with_1_x_GBU_53_B_SDB_II = (
        7,
        WeaponsF16V.BRU_61_A_with_1_x_GBU_53_B_SDB_II,
    )
    BRU_61_A_with_2_x_GBU_53_B_SDB_II = (
        7,
        WeaponsF16V.BRU_61_A_with_2_x_GBU_53_B_SDB_II,
    )
    BRU_61_A_with_3_x_GBU_53_B_SDB_II = (
        7,
        WeaponsF16V.BRU_61_A_with_3_x_GBU_53_B_SDB_II,
    )
    BRU_61_A_with_4_x_GBU_53_B_SDB_II = (
        7,
        WeaponsF16V.BRU_61_A_with_4_x_GBU_53_B_SDB_II,
    )
    AIM_120C_7_AMRAAM = (7, WeaponsF16V.AIM_120C_7_AMRAAM)
    AIM_120D_AMRAAM = (7, WeaponsF16V.AIM_120D_AMRAAM)
    AIM_2000_IRIS_T = (7, WeaponsF16V.AIM_2000_IRIS_T)
    AGM_88F_HARM = (7, WeaponsF16V.AGM_88F_HARM)
    AGM_88E_HARM = (7, WeaponsF16V.AGM_88E_HARM)
    AGM_88J_HARM = (7, WeaponsF16V.AGM_88J_HARM)
    AGM_154C_JSOW = (7, WeaponsF16V.AGM_154C_JSOW)
    BRU_57_with_2_x_AGM_154C_JSOW = (7, WeaponsF16V.BRU_57_with_2_x_AGM_154C_JSOW)
    AGM_158B_JASSM_ER = (7, WeaponsF16V.AGM_158B_JASSM_ER)
    AGM_84H_SLAM_ER = (7, WeaponsF16V.AGM_84H_SLAM_ER)
    AGM_84K_SLAM_ER = (7, WeaponsF16V.AGM_84K_SLAM_ER)
    GBU_54_LJDAM = (7, WeaponsF16V.GBU_54_LJDAM)
    BRU_57_with_2_x_GBU_54_LJDAM = (7, WeaponsF16V.BRU_57_with_2_x_GBU_54_LJDAM)
    LJDAM_ER = (7, WeaponsF16V.LJDAM_ER)
    BRU_57_with_2_x_LJDAM_ER = (7, WeaponsF16V.BRU_57_with_2_x_LJDAM_ER)
    TER_9A_with_1_x_LAU_131_APKWS_M151 = (
        7,
        WeaponsF16V.TER_9A_with_1_x_LAU_131_APKWS_M151,
    )
    TER_9A_with_2_x_LAU_131_APKWS_M151_2R = (
        7,
        WeaponsF16V.TER_9A_with_2_x_LAU_131_APKWS_M151_2R,
    )
    TER_9A_with_3_x_LAU_131_APKWS_M151_3 = (
        7,
        WeaponsF16V.TER_9A_with_3_x_LAU_131_APKWS_M151_3,
    )
    TER_9A_with_1_x_LAU_131_APKWS_M282 = (
        7,
        WeaponsF16V.TER_9A_with_1_x_LAU_131_APKWS_M282,
    )
    TER_9A_with_2_x_LAU_131_APKWS_M282_2R = (
        7,
        WeaponsF16V.TER_9A_with_2_x_LAU_131_APKWS_M282_2R,
    )
    TER_9A_with_3_x_LAU_131_APKWS_M282_3 = (
        7,
        WeaponsF16V.TER_9A_with_3_x_LAU_131_APKWS_M282_3,
    )


class F16VPylon1:
    AIM_120C_7_AMRAAM = (1, WeaponsF16V.AIM_120C_7_AMRAAM)
    AIM_120D_AMRAAM = (1, WeaponsF16V.AIM_120D_AMRAAM)
    AIM_2000_IRIS_T = (1, WeaponsF16V.AIM_2000_IRIS_T)


class F16VPylon2:
    AIM_120C_7_AMRAAM = (2, WeaponsF16V.AIM_120C_7_AMRAAM)
    AIM_120D_AMRAAM = (2, WeaponsF16V.AIM_120D_AMRAAM)
    AIM_2000_IRIS_T = (2, WeaponsF16V.AIM_2000_IRIS_T)


class F16VPylon4:
    AGM_88F_HARM = (4, WeaponsF16V.AGM_88F_HARM)
    AGM_88E_HARM = (4, WeaponsF16V.AGM_88E_HARM)
    AGM_88J_HARM = (4, WeaponsF16V.AGM_88J_HARM)
    AGM_84H_SLAM_ER = (4, WeaponsF16V.AGM_84H_SLAM_ER)
    AGM_84K_SLAM_ER = (4, WeaponsF16V.AGM_84K_SLAM_ER)
    GBU_54_LJDAM = (4, WeaponsF16V.GBU_54_LJDAM)
    LJDAM_ER = (4, WeaponsF16V.LJDAM_ER)
    TER_9A_with_1_x_LAU_131_APKWS_M151 = (
        4,
        WeaponsF16V.TER_9A_with_1_x_LAU_131_APKWS_M151,
    )
    TER_9A_with_2_x_LAU_131_APKWS_M151_2L = (
        4,
        WeaponsF16V.TER_9A_with_2_x_LAU_131_APKWS_M151_2L,
    )
    TER_9A_with_3_x_LAU_131_APKWS_M151_3 = (
        4,
        WeaponsF16V.TER_9A_with_3_x_LAU_131_APKWS_M151_3,
    )
    TER_9A_with_1_x_LAU_131_APKWS_M282 = (
        4,
        WeaponsF16V.TER_9A_with_1_x_LAU_131_APKWS_M282,
    )
    TER_9A_with_2_x_LAU_131_APKWS_M282_2L = (
        4,
        WeaponsF16V.TER_9A_with_2_x_LAU_131_APKWS_M282_2L,
    )
    TER_9A_with_3_x_LAU_131_APKWS_M282_3 = (
        4,
        WeaponsF16V.TER_9A_with_3_x_LAU_131_APKWS_M282_3,
    )


class F16VPylon5:
    AN_AWW_13 = (5, WeaponsF16V.AN_AWW_13)


class F16VPylon6:
    AGM_88F_HARM = (6, WeaponsF16V.AGM_88F_HARM)
    AGM_88E_HARM = (6, WeaponsF16V.AGM_88E_HARM)
    AGM_88J_HARM = (6, WeaponsF16V.AGM_88J_HARM)
    AGM_84H_SLAM_ER = (6, WeaponsF16V.AGM_84H_SLAM_ER)
    AGM_84K_SLAM_ER = (6, WeaponsF16V.AGM_84K_SLAM_ER)
    GBU_54_LJDAM = (6, WeaponsF16V.GBU_54_LJDAM)
    LJDAM_ER = (6, WeaponsF16V.LJDAM_ER)
    TER_9A_with_1_x_LAU_131_APKWS_M151 = (
        6,
        WeaponsF16V.TER_9A_with_1_x_LAU_131_APKWS_M151,
    )
    TER_9A_with_2_x_LAU_131_APKWS_M151_2R = (
        6,
        WeaponsF16V.TER_9A_with_2_x_LAU_131_APKWS_M151_2R,
    )
    TER_9A_with_3_x_LAU_131_APKWS_M151_3 = (
        6,
        WeaponsF16V.TER_9A_with_3_x_LAU_131_APKWS_M151_3,
    )
    TER_9A_with_1_x_LAU_131_APKWS_M282 = (
        6,
        WeaponsF16V.TER_9A_with_1_x_LAU_131_APKWS_M282,
    )
    TER_9A_with_2_x_LAU_131_APKWS_M282_2R = (
        6,
        WeaponsF16V.TER_9A_with_2_x_LAU_131_APKWS_M282_2R,
    )
    TER_9A_with_3_x_LAU_131_APKWS_M282_3 = (
        6,
        WeaponsF16V.TER_9A_with_3_x_LAU_131_APKWS_M282_3,
    )


class F16VPylon8:
    AIM_120C_7_AMRAAM = (8, WeaponsF16V.AIM_120C_7_AMRAAM)
    AIM_120D_AMRAAM = (8, WeaponsF16V.AIM_120D_AMRAAM)
    AIM_2000_IRIS_T = (8, WeaponsF16V.AIM_2000_IRIS_T)


class F16VPylon9:
    AIM_120C_7_AMRAAM = (9, WeaponsF16V.AIM_120C_7_AMRAAM)
    AIM_120D_AMRAAM = (9, WeaponsF16V.AIM_120D_AMRAAM)
    AIM_2000_IRIS_T = (9, WeaponsF16V.AIM_2000_IRIS_T)


class F16VPylon10:
    AN_AAQ_13 = (10, WeaponsF16V.AN_AAQ_13)


# Stations 13 (CFT) and 14 (AUX) do not exist on the stock F-16C_50. The mod
# only adds them when nothing else has claimed those station numbers, which the
# IDF Mods Project F-16I does, so the same check is made in inject_F16V().
# Unlike the classes above these are attached to the aircraft as they are, so
# they must be named PylonN: Retribution finds an aircraft's pylons by name.
class Pylon13:
    F_16V_CFT__3060_lb_FUEL = (13, WeaponsF16V.F_16V_CFT__3060_lb_FUEL)


class Pylon14:
    F_16V_AUX = (14, WeaponsF16V.F_16V_AUX)
    F_16V_AUX_Type_2 = (14, WeaponsF16V.F_16V_AUX_Type_2)
    F_16V_AUX_Type_3 = (14, WeaponsF16V.F_16V_AUX_Type_3)


_INJECTED_PYLONS: Dict[int, Type[Any]] = {
    1: F16VPylon1,
    2: F16VPylon2,
    3: F16VPylon3,
    4: F16VPylon4,
    5: F16VPylon5,
    6: F16VPylon6,
    7: F16VPylon7,
    8: F16VPylon8,
    9: F16VPylon9,
    10: F16VPylon10,
}

_ADDED_PYLONS: Dict[int, Type[Any]] = {
    13: Pylon13,
    14: Pylon14,
}


def inject_F16V() -> None:
    for number, pylon in _INJECTED_PYLONS.items():
        inject_pylon(getattr(F_16C_50, f"Pylon{number}"), pylon)

    for number, pylon in _ADDED_PYLONS.items():
        existing: Optional[Type[Any]] = getattr(F_16C_50, f"Pylon{number}", None)
        if existing is None or existing is pylon:
            setattr(F_16C_50, f"Pylon{number}", pylon)
            F_16C_50.pylons = F_16C_50.pylons | {number}


def eject_F16V() -> None:
    for number, pylon in _INJECTED_PYLONS.items():
        eject_pylon(getattr(F_16C_50, f"Pylon{number}"), pylon)

    for number, pylon in _ADDED_PYLONS.items():
        if getattr(F_16C_50, f"Pylon{number}", None) is pylon:
            delattr(F_16C_50, f"Pylon{number}")
            F_16C_50.pylons = F_16C_50.pylons - {number}
