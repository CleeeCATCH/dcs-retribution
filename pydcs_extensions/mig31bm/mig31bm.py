from typing import Set

from dcs import task
from dcs.planes import PlaneType
from dcs.weapons_data import Weapons

from game.modsupport import planemod
from pydcs_extensions.su30.su30 import WeaponsSu30
from pydcs_extensions.weapon_injector import inject_weapons


class WeaponsMiG31K:
    Kh_47M2_Kinzhal = {
        "clsid": "{MiG-31K_Kinzhal}",
        "name": "Kh-47M2 Kinzhal",
        "weight": 3800,
    }
    Kh_47M2_Kinzhal_AI = {
        "clsid": "{MiG-31K_Kinzhal_AI}",
        "name": "Kh-47M2 Kinzhal AI Only",
        "weight": 6800,
    }


inject_weapons(WeaponsMiG31K)


@planemod
class MiG_31BM(PlaneType):
    id = "MiG-31BM"
    flyable = True
    height = 5.15
    width = 13.64
    length = 22.69
    fuel_max = 16350
    max_speed = 3120.012
    chaff = 120
    flare = 80
    charge_total = 200
    chaff_charge_size = 1
    flare_charge_size = 1
    category = "Interceptor"  # {78EFB7A2-FD52-4b57-A6A6-3BF0E1D6555F}

    livery_name = "MIG-31BM"  # from type

    class Pylon1:
        R_73__AA_11_Archer____Infra_Red = (1, Weapons.R_73__AA_11_Archer____Infra_Red)
        R_77__AA_12_Adder____Active_Rdr = (1, Weapons.R_77__AA_12_Adder____Active_Rdr)
        R_73L__AA_11_Archer_L____Infra_Red = (
            1,
            WeaponsSu30.R_73L__AA_11_Archer_L____Infra_Red,
        )
        R_77__AA_12_Adder_Early____Active_Rdr = (
            1,
            WeaponsSu30.R_77__AA_12_Adder_Early____Active_Rdr,
        )

    class Pylon2:
        R_73__AA_11_Archer____Infra_Red = (2, Weapons.R_73__AA_11_Archer____Infra_Red)
        R_77__AA_12_Adder____Active_Rdr = (2, Weapons.R_77__AA_12_Adder____Active_Rdr)
        R_27ET__AA_10_Alamo_D____IR_Extended_Range = (
            2,
            Weapons.R_27ET__AA_10_Alamo_D____IR_Extended_Range,
        )
        R_27ER__AA_10_Alamo_C____Semi_Act_Extended_Range = (
            2,
            Weapons.R_27ER__AA_10_Alamo_C____Semi_Act_Extended_Range,
        )
        R_73L__AA_11_Archer_L____Infra_Red = (
            2,
            WeaponsSu30.R_73L__AA_11_Archer_L____Infra_Red,
        )
        R_77__AA_12_Adder_Early____Active_Rdr = (
            2,
            WeaponsSu30.R_77__AA_12_Adder_Early____Active_Rdr,
        )
        R_37M__AA_13_Axehead____Active_Rdr = (
            2,
            WeaponsSu30.R_37M__AA_13_Axehead____Active_Rdr,
        )
        R_33__AA_9_Amos____Semi_Act_Rdr = (2, Weapons.R_33__AA_9_Amos____Semi_Act_Rdr)
        R_40RD__AA_6_Acrid____Semi_Act_Rdr = (
            2,
            Weapons.R_40RD__AA_6_Acrid____Semi_Act_Rdr,
        )
        R_40TD__AA_6_Acrid____Infra_Red = (2, Weapons.R_40TD__AA_6_Acrid____Infra_Red)
        APU_60_2M_with_2_x_R_60M__AA_8_Aphid_B____IR_AAM__ = (
            2,
            Weapons.APU_60_2M_with_2_x_R_60M__AA_8_Aphid_B____IR_AAM__,
        )
        R_27ET1__AA_10_Alamo_D____IR_Extended_Range = (
            2,
            WeaponsSu30.R_27ET1__AA_10_Alamo_D____IR_Extended_Range,
        )
        R_27ER1__AA_10_Alamo_C____Semi_Act_Extended_Range = (
            2,
            WeaponsSu30.R_27ER1__AA_10_Alamo_C____Semi_Act_Extended_Range,
        )
        Fuel_tank_3000L = (2, Weapons.Fuel_tank_3000L)
        Fuel_tank_2000L = (2, Weapons.Fuel_tank_2000L)
        Kh_31P__AS_17_Krypton____600kg = (2, WeaponsSu30.Kh_31P__AS_17_Krypton____600kg)

    class Pylon3:
        R_37M__AA_13_Axehead____Active_Rdr = (
            3,
            WeaponsSu30.R_37M__AA_13_Axehead____Active_Rdr,
        )
        R_33__AA_9_Amos____Semi_Act_Rdr = (3, Weapons.R_33__AA_9_Amos____Semi_Act_Rdr)

    class Pylon4:
        R_37M__AA_13_Axehead____Active_Rdr = (
            4,
            WeaponsSu30.R_37M__AA_13_Axehead____Active_Rdr,
        )
        R_33__AA_9_Amos____Semi_Act_Rdr = (4, Weapons.R_33__AA_9_Amos____Semi_Act_Rdr)

    class Pylon5:
        R_37M__AA_13_Axehead____Active_Rdr = (
            5,
            WeaponsSu30.R_37M__AA_13_Axehead____Active_Rdr,
        )
        R_33__AA_9_Amos____Semi_Act_Rdr = (5, Weapons.R_33__AA_9_Amos____Semi_Act_Rdr)

    class Pylon6:
        R_37M__AA_13_Axehead____Active_Rdr = (
            6,
            WeaponsSu30.R_37M__AA_13_Axehead____Active_Rdr,
        )
        R_33__AA_9_Amos____Semi_Act_Rdr = (6, Weapons.R_33__AA_9_Amos____Semi_Act_Rdr)

    class Pylon7:
        R_73__AA_11_Archer____Infra_Red = (7, Weapons.R_73__AA_11_Archer____Infra_Red)
        R_77__AA_12_Adder____Active_Rdr = (7, Weapons.R_77__AA_12_Adder____Active_Rdr)
        R_27ET__AA_10_Alamo_D____IR_Extended_Range = (
            7,
            Weapons.R_27ET__AA_10_Alamo_D____IR_Extended_Range,
        )
        R_27ER__AA_10_Alamo_C____Semi_Act_Extended_Range = (
            7,
            Weapons.R_27ER__AA_10_Alamo_C____Semi_Act_Extended_Range,
        )
        R_73L__AA_11_Archer_L____Infra_Red = (
            7,
            WeaponsSu30.R_73L__AA_11_Archer_L____Infra_Red,
        )
        R_77__AA_12_Adder_Early____Active_Rdr = (
            7,
            WeaponsSu30.R_77__AA_12_Adder_Early____Active_Rdr,
        )
        R_37M__AA_13_Axehead____Active_Rdr = (
            7,
            WeaponsSu30.R_37M__AA_13_Axehead____Active_Rdr,
        )
        R_33__AA_9_Amos____Semi_Act_Rdr = (7, Weapons.R_33__AA_9_Amos____Semi_Act_Rdr)
        R_40RD__AA_6_Acrid____Semi_Act_Rdr = (
            7,
            Weapons.R_40RD__AA_6_Acrid____Semi_Act_Rdr,
        )
        R_40TD__AA_6_Acrid____Infra_Red = (7, Weapons.R_40TD__AA_6_Acrid____Infra_Red)
        APU_60_2M_with_2_x_R_60M__AA_8_Aphid_B____IR_AAM___ = (
            7,
            Weapons.APU_60_2M_with_2_x_R_60M__AA_8_Aphid_B____IR_AAM___,
        )
        R_27ET1__AA_10_Alamo_D____IR_Extended_Range = (
            7,
            WeaponsSu30.R_27ET1__AA_10_Alamo_D____IR_Extended_Range,
        )
        R_27ER1__AA_10_Alamo_C____Semi_Act_Extended_Range = (
            7,
            WeaponsSu30.R_27ER1__AA_10_Alamo_C____Semi_Act_Extended_Range,
        )
        Fuel_tank_3000L = (7, Weapons.Fuel_tank_3000L)
        Fuel_tank_2000L = (7, Weapons.Fuel_tank_2000L)
        Kh_31P__AS_17_Krypton____600kg = (7, WeaponsSu30.Kh_31P__AS_17_Krypton____600kg)

    class Pylon8:
        R_73__AA_11_Archer____Infra_Red = (8, Weapons.R_73__AA_11_Archer____Infra_Red)
        R_77__AA_12_Adder____Active_Rdr = (8, Weapons.R_77__AA_12_Adder____Active_Rdr)
        R_73L__AA_11_Archer_L____Infra_Red = (
            8,
            WeaponsSu30.R_73L__AA_11_Archer_L____Infra_Red,
        )
        R_77__AA_12_Adder_Early____Active_Rdr = (
            8,
            WeaponsSu30.R_77__AA_12_Adder_Early____Active_Rdr,
        )

    pylons: Set[int] = {1, 2, 3, 4, 5, 6, 7, 8}

    tasks = [
        task.CAP,
        task.Intercept,
        task.Escort,
        task.FighterSweep,
        task.Reconnaissance,
        task.GroundAttack,
        task.AntishipStrike,
        task.SEAD,
    ]
    task_default = task.CAP


@planemod
class MiG_31K(PlaneType):
    id = "MiG-31K"
    flyable = True
    height = 5.15
    width = 13.64
    length = 22.69
    fuel_max = 16350
    max_speed = 3120.012
    chaff = 120
    flare = 80
    charge_total = 200
    chaff_charge_size = 1
    flare_charge_size = 1
    category = "Interceptor"  # {78EFB7A2-FD52-4b57-A6A6-3BF0E1D6555F}

    livery_name = "MIG-31K"

    class Pylon1:
        Kh_47M2_Kinzhal = (1, WeaponsMiG31K.Kh_47M2_Kinzhal)
        Kh_47M2_Kinzhal_AI = (1, WeaponsMiG31K.Kh_47M2_Kinzhal_AI)

    class Pylon2:
        L_081_Fantasmagoria_ELINT_pod = (2, Weapons.L_081_Fantasmagoria_ELINT_pod)

    pylons: Set[int] = {1, 2}
    tasks = [
        task.Reconnaissance,
        task.GroundAttack,
        task.AntishipStrike,
        task.SEAD,
        task.PinpointStrike,
        task.RunwayAttack,
    ]
    task_default = task.GroundAttack
