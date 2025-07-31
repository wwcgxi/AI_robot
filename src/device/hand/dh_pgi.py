import time
from src.device.hand.hand import Hand

import ctypes

from ctypes import *
import os

# 获取工程根目录
global root_dir
root_dir = os.getenv('cgx_robot_home')
ctypes.CDLL("{}\\lib\\cgx\\cr_sdk.dll".format(root_dir))


class DHPgi(Hand):
    def __init__(self, device_id, device_type, device_name, device_config):
        super().__init__(device_id, device_type, device_name, device_config)

    def get_position(self):
        pass

    def get_speed(self):
        pass

    def get_power(self):
        pass

    def set_position(self, position):
        pass

    def set_speed(self, speed):
        pass

    def set_power(self, power):
        pass


    def init(self):
        pass

    def open(self):
        pass

    def close(self):
        pass

    def ready(self):
        pass

    def status(self):
        pass

    def exec_cmd(self):
        pass

