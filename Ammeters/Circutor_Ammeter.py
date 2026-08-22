from Ammeters.base_ammeter import AmmeterEmulatorBase
from src.utils.Utils import generate_random_float


class CircutorAmmeter(AmmeterEmulatorBase):
    @property
    def get_current_command(self) -> bytes:
        return b"MEASURE_CIRCUTOR -get_measurement"

    def measure_current(self) -> float:
        simulated = self.simulated_reference_measurement()
        if simulated is not None:
            return simulated

        num_samples = 10
        time_step = generate_random_float(0.001, 0.01)
        voltages = [generate_random_float(0.1, 1.0) for _ in range(num_samples)]
        # Simplified Rogowski-coil integration model used by the supplied emulator.
        return sum(voltage * time_step for voltage in voltages)
