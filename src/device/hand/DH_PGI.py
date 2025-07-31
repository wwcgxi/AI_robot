import minimalmodbus
import serial
import time
from src.device.hand.hand import Hand  # 继承设备基类


class DHPGIController(Hand):
    """DHPGI平行电爪控制器（基于Modbus-RTU通信）"""

    def __init__(self, device_id, device_type, device_name, device_config):
        """
        初始化PGI-140电爪控制器

        :param device_id: 设备唯一标识（字符串）
        :param device_type: 设备类型（如"parallel_gripper"，字符串）
        :param device_name: 设备名称（如"PGI-140"，字符串）
        :param device_config: 设备配置字典，需包含：
            - 'port'：串口号（如"COM4"，字符串，默认"COM4"）
            - 'slave_id'：从机地址（1-255，整数，默认1）
        """
        super().__init__(device_id, device_type, device_name, device_config)

        # 解析配置参数（带默认值）
        self.port = device_config.get('port', 'COM4')
        self.slave_id = device_config.get('slave_id', 1)

        # 初始化Modbus-RTU通信
        self.instrument = minimalmodbus.Instrument(
            port=self.port,
            slaveaddress=self.slave_id,
            mode='rtu'
        )
        # 配置通信参数
        self.instrument.serial.baudrate = 115200
        self.instrument.serial.bytesize = 8
        self.instrument.serial.parity = serial.PARITY_NONE
        self.instrument.serial.stopbits = 1
        self.instrument.serial.timeout = 1.0
        self.instrument.clear_buffers_before_each_transaction = True

    # -------------------------- 基类接口实现 --------------------------
    def get_position(self):
        """
        获取电爪实时位置反馈

        :return: 位置值（0-1000‰，0=闭合，1000=最大张开，对应0-80mm行程）
        :rtype: int
        """
        return self.instrument.read_register(0x0202, functioncode=3)

    def set_position(self, position):
        """
        设置电爪目标位置

        :param position: 目标位置（0-1000‰，0=闭合，1000=最大张开）
        :type position: int
        :raises ValueError: 当position不在0-1000范围内时触发
        """
        if not 0 <= position <= 1000:
            raise ValueError("位置必须在0-1000‰范围内")
        self.instrument.write_register(0x0103, position, functioncode=6)

    def get_speed(self):
        """
        获取当前速度设置值

        :return: 速度百分比（1-100%）
        :rtype: int
        """
        return self.instrument.read_register(0x0104, functioncode=3)

    def set_speed(self, speed):
        """
        设置电爪运行速度

        :param speed: 速度百分比（1-100%）
        :type speed: int
        :raises ValueError: 当speed不在1-100范围内时触发
        """
        if not 1 <= speed <= 100:
            raise ValueError("速度必须在1-100%范围内")
        self.instrument.write_register(0x0104, speed, functioncode=6)

    def get_power(self):
        """
        获取当前夹持力设置值

        :return: 力值百分比（20-100%，对应40-140N）
        :rtype: int
        """
        return self.instrument.read_register(0x0101, functioncode=3)

    def set_power(self, power):
        """
        设置电爪夹持力

        :param power: 力值百分比（20-100%）
        :type power: int
        :raises ValueError: 当power不在20-100范围内时触发
        """
        if not 20 <= power <= 100:
            raise ValueError("力值必须在20-100%范围内")
        self.instrument.write_register(0x0101, power, functioncode=6)

    def init(self, mode=1):
        """
        初始化电爪（回零位或重新标定）

        :param mode: 初始化模式（1=回零位，0xA5=重新标定），默认1
        :type mode: int
        :return: 初始化状态（1=成功）
        :rtype: int
        :raises ValueError: 当mode不是1或0xA5时触发
        :raises TimeoutError: 初始化超时（超过5秒未完成）时触发
        """
        if mode not in [1, 0xA5]:
            raise ValueError("初始化模式必须为1或0xA5")

        self.instrument.write_register(0x0100, mode, functioncode=6)

        # 等待初始化完成（超时5秒）
        timeout = 5
        start_time = time.time()
        while time.time() - start_time < timeout:
            status = self.instrument.read_register(0x0200, functioncode=3)
            if status == 1:
                if mode == 0xA5:
                    self.save_parameters()  # 重新标定后保存参数
                return status
            time.sleep(0.1)
        raise TimeoutError("初始化超时")

    def open(self, force=50, speed=50):
        """
        打开电爪（运动到最大张开位置）

        :param force: 夹持力百分比（20-100%），默认50
        :type force: int
        :param speed: 运行速度百分比（1-100%），默认50
        :type speed: int
        """
        self.set_power(force)
        self.set_speed(speed)
        self.set_position(1000)
        # 等待到位（状态不为"运动中"）
        while self.get_grip_status()[0] == 0:
            time.sleep(0.1)

    def close(self, force=50, speed=50):
        """
        关闭电爪（运动到闭合位置）

        :param force: 夹持力百分比（20-100%），默认50
        :type force: int
        :param speed: 运行速度百分比（1-100%），默认50
        :type speed: int
        """
        self.set_power(force)
        self.set_speed(speed)
        self.set_position(0)
        # 等待到位或夹物（状态不为"运动中"）
        while self.get_grip_status()[0] == 0:
            time.sleep(0.1)

    def ready(self):
        """
        检查电爪是否就绪（初始化完成）

        :return: 就绪状态（True=已初始化，False=未初始化）
        :rtype: bool
        """
        return self.instrument.read_register(0x0200, functioncode=3) == 1

    def status(self):
        """
        获取电爪当前运行状态

        :return: 状态字典，包含状态码和描述
            - 'status_code'：状态码（0=运动中，1=到位未夹物，2=夹住物体，3=物体掉落）
            - 'description'：状态描述字符串
        :rtype: dict
        """
        status_code = self.instrument.read_register(0x0201, functioncode=3)
        status_map = {
            0: "运动中",
            1: "到达位置（未夹物）",
            2: "夹住物体",
            3: "物体掉落"
        }
        return {
            "status_code": status_code,
            "description": status_map.get(status_code, "未知状态")
        }

    def exec_cmd(self, cmd, *args, **kwargs):
        """
        执行自定义扩展命令

        :param cmd: 命令名称（如"test_io_group"、"set_baudrate"等）
        :type cmd: str
        :param args: 命令所需的位置参数
        :param kwargs: 命令所需的关键字参数
        :return: 命令执行结果（根据具体命令而定）
        :raises ValueError: 当cmd为不支持的命令时触发
        """
        cmd_map = {
            "test_io_group": self.test_io_group,
            "set_io_mode": self.set_io_mode,
            "save_parameters": self.save_parameters,
            "set_init_direction": self.set_init_direction,
            "set_device_id": self.set_device_id,
            "set_baudrate": self.set_baudrate,
            "set_stop_bits": self.set_stop_bits,
            "set_parity": self.set_parity,
            "set_io_level": self.set_io_level,
            "set_auto_init": self.set_auto_init,
            "get_position_set": self.get_position_set,
            "get_init_status": self.get_init_status,
            "get_grip_status": self.get_grip_status,
        }
        if cmd not in cmd_map:
            raise ValueError(f"不支持的命令: {cmd}")
        return cmd_map[cmd](*args, **kwargs)

    # -------------------------- 扩展功能方法 --------------------------
    def get_position_set(self):
        """
        获取当前目标位置设置值（非实时反馈）

        :return: 位置设置值（0-1000‰）
        :rtype: int
        """
        return self.instrument.read_register(0x0103, functioncode=3)

    def get_init_status(self):
        """
        获取初始化状态详情

        :return: 初始化状态码（0=未初始化，1=成功，2=初始化中）
        :rtype: int
        """
        return self.instrument.read_register(0x0200, functioncode=3)

    def get_grip_status(self):
        """
        获取夹持状态详情（状态码及描述）

        :return: 状态元组（状态码，状态描述）
            - 状态码：0=运动中，1=到位未夹物，2=夹住物体，3=物体掉落
            - 状态描述：对应状态码的字符串说明
        :rtype: tuple[int, str]
        """
        status = self.instrument.read_register(0x0201, functioncode=3)
        status_map = {
            0: "运动中",
            1: "到达位置（未夹物）",
            2: "夹住物体",
            3: "物体掉落"
        }
        return status, status_map.get(status, "未知状态")

    def save_parameters(self):
        """
        保存当前参数到Flash（修改配置后需执行）
        """
        self.instrument.write_register(0x0300, 1, functioncode=6)
        time.sleep(2)  # 等待写入完成（手册要求1-2秒）

    def set_init_direction(self, direction):
        """
        设置初始化方向

        :param direction: 方向（0=打开，1=关闭）
        :type direction: int
        :raises ValueError: 当direction不是0或1时触发
        """
        if direction not in [0, 1]:
            raise ValueError("方向必须为0（打开）或1（关闭）")
        self.instrument.write_register(0x0301, direction, functioncode=6)

    def set_device_id(self, dev_id):
        """
        设置设备Modbus从机ID

        :param dev_id: 从机ID（1-255）
        :type dev_id: int
        :raises ValueError: 当dev_id不在1-255范围内时触发
        """
        if not 1 <= dev_id <= 255:
            raise ValueError("设备ID必须在1-255范围内")
        self.instrument.write_register(0x0302, dev_id, functioncode=6)
        self.save_parameters()
        self.instrument.slaveaddress = dev_id  # 更新当前连接ID

    def set_baudrate(self, baud_code):
        """
        设置通信波特率

        :param baud_code: 波特率代码（0=115200，1=57600，2=38400，3=19200，4=9600，5=4800）
        :type baud_code: int
        :raises ValueError: 当baud_code不在0-5范围内时触发
        """
        if baud_code not in [0, 1, 2, 3, 4, 5]:
            raise ValueError("波特率代码必须为0-5")
        self.instrument.write_register(0x0303, baud_code, functioncode=6)
        self.save_parameters()

    def set_stop_bits(self, stop_bits):
        """
        设置通信停止位

        :param stop_bits: 停止位（0=1位，1=2位）
        :type stop_bits: int
        :raises ValueError: 当stop_bits不是0或1时触发
        """
        if stop_bits not in [0, 1]:
            raise ValueError("停止位必须为0（1位）或1（2位）")
        self.instrument.write_register(0x0304, stop_bits, functioncode=6)
        self.save_parameters()

    def set_parity(self, parity):
        """
        设置通信校验位

        :param parity: 校验位（0=无校验，1=奇校验，2=偶校验）
        :type parity: int
        :raises ValueError: 当parity不在0-2范围内时触发
        """
        if parity not in [0, 1, 2]:
            raise ValueError("校验位必须为0-2")
        self.instrument.write_register(0x0305, parity, functioncode=6)
        self.save_parameters()

    def test_io_group(self, group):
        """
        测试预设IO参数组

        :param group: 组号（1-4）
        :type group: int
        :raises ValueError: 当group不在1-4范围内时触发
        """
        if not 1 <= group <= 4:
            raise ValueError("组号必须为1-4")
        self.instrument.write_register(0x0400, group, functioncode=6)

    def set_io_mode(self, enable):
        """
        切换IO模式（开启/关闭）

        :param enable: 模式开关（0=关闭，1=开启）
        :type enable: int
        :raises ValueError: 当enable不是0或1时触发
        """
        if enable not in [0, 1]:
            raise ValueError("IO模式必须为0（关闭）或1（开启）")
        self.instrument.write_register(0x0402, enable, functioncode=6)
        self.save_parameters()

    def set_io_level(self, io_type, level):
        """
        设置IO输入/输出电平类型

        :param io_type: IO类型（'input'=输入，'output'=输出）
        :type io_type: str
        :param level: 电平（0=0V有效/NPN，1=24V有效/PNP）
        :type level: int
        :raises ValueError: 当level不是0或1时触发
        """
        addr = 0x0404 if io_type == 'input' else 0x0403
        if level not in [0, 1]:
            raise ValueError("电平必须为0（0V）或1（24V）")
        self.instrument.write_register(addr, level, functioncode=6)
        self.save_parameters()

    def set_auto_init(self, enable):
        """
        设置上电自动初始化功能

        :param enable: 自动初始化开关（0=关闭，1=开启）
        :type enable: int
        :raises ValueError: 当enable不是0或1时触发
        """
        if enable not in [0, 1]:
            raise ValueError("自动初始化必须为0或1")
        self.instrument.write_register(0x0504, enable, functioncode=6)
        self.save_parameters()

    def close_serial(self):
        """
        关闭串口连接（区别于电爪闭合动作）
        """
        if self.instrument.serial.is_open:
            self.instrument.serial.close()


# -------------------------- 使用示例 --------------------------
if __name__ == "__main__":
    # 设备配置参数
    device_config = {
        'port': 'COM8',  # 实际串口号
        'slave_id': 1  # 从机地址
    }

    # 初始化设备
    pgi = DHPGIController(
        device_id="pgi_001",
        device_type="parallel_gripper",
        device_name="PGI-140",
        device_config=device_config
    )

    try:
        print("启动电爪控制...")

        # 检查初始化状态
        if not pgi.ready():
            print("执行初始化...")
            pgi.init(mode=1)
            print(f"初始化结果: {'成功' if pgi.ready() else '失败'}")

        # 打开电爪
        print("\n打开电爪...")
        pgi.open(force=60, speed=80)
        print(f"位置反馈: {pgi.get_position()}‰")
        print(f"状态: {pgi.status()['description']}")
        time.sleep(2)

        # 关闭电爪
        print("\n关闭电爪...")
        pgi.close(force=60, speed=80)
        print(f"位置反馈: {pgi.get_position()}‰")
        print(f"状态: {pgi.status()['description']}")
        time.sleep(2)

        # 读取参数
        print("\n设备参数:")
        print(f"当前力值: {pgi.get_power()}%")
        print(f"当前速度: {pgi.get_speed()}%")

    except Exception as e:
        print(f"发生错误: {str(e)}")
    finally:
        pgi.close_serial()
        print("\n程序结束，串口已关闭")