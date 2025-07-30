import abc
from src.device.device import Device


class Hand(Device, abc.ABC):
    def __init__(self, device_id, device_type, device_name, device_config):
        super().__init__(device_id, device_name, device_type, device_config)

    @abc.abstractmethod
    def get_position(self):
        pass

    @abc.abstractmethod
    def get_speed(self):
        pass

    @abc.abstractmethod
    def get_power(self):
        pass

    @abc.abstractmethod
    def set_position(self, position):
        pass

    @abc.abstractmethod
    def set_speed(self, speed):
        pass

    @abc.abstractmethod
    def set_power(self, power):
        pass

