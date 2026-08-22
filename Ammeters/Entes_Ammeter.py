from Ammeters.base_ammeter import AmmeterEmulatorBase
from src.utils.Utils import generate_random_float


class EntesAmmeter(AmmeterEmulatorBase):
    @property
    def get_current_command(self) -> bytes:
        return b"MEASURE_ENTES -get_data"

    def measure_current(self) -> float:
        simulated = self.simulated_reference_measurement()
        if simulated is not None:
            return simulated

        magnetic_field = generate_random_float(0.01, 0.1)
        calibration_factor = generate_random_float(500, 2000)
        return magnetic_field * calibration_factor
