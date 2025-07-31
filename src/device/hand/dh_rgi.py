import minimalmodbus
import serial
import time
from src.device.hand.hand import Hand  # 继承设备基类


class DHRGIController(Hand):
    """RGI系列旋转电爪控制器（基于Modbus-RTU通信）"""

    def __init__(self, device_id, device_type, device_name, device_config):
        """
        初始化RGI旋转电爪控制器

        :param device_id: 设备唯一标识（字符串）
        :param device_type: 设备类型（如"rotary_gripper"，字符串）
        :param device_name: 设备名称（如"RGI-100"，字符串）
        :param device_config: 设备配置字典，需包含：
            - 'port'：串口号（如"COM4"，字符串，默认"COM4"）
            - 'slave_id'：从机地址（1-247，整数，默认1）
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
        # 配置通信参数（默认值）
        self.instrument.serial.baudrate = 115200
        self.instrument.serial.bytesize = 8
        self.instrument.serial.parity = serial.PARITY_NONE
        self.instrument.serial.stopbits = 1
        self.instrument.serial.timeout = 1.0
        self.instrument.clear_buffers_before_each_transaction = True

    # -------------------------- 基类接口实现 --------------------------
    def get_position(self):
        """
        获取电爪实时开合位置反馈

        :return: 位置值（0-1000‰，0=闭合，1000=最大张开）
        :rtype: int
        """
        return self.get_position_feedback()

    def set_position(self, position):
        """
        设置电爪开合目标位置

        :param position: 目标位置（0-1000‰，0=闭合，1000=最大张开）
        :type position: int
        :raises ValueError: 当position不在0-1000范围内时触发
        """
        if not 0 <= position <= 1000:
            raise ValueError("位置需在0-1000‰范围内")
        self.instrument.write_register(0x0103, position, functioncode=6)

    def get_speed(self):
        """
        获取当前开合速度设置值

        :return: 开合速度百分比（1-100%）
        :rtype: int
        """
        return self.get_grip_speed()

    def set_speed(self, speed):
        """
        设置电爪开合速度

        :param speed: 开合速度百分比（1-100%）
        :type speed: int
        :raises ValueError: 当speed不在1-100范围内时触发
        """
        if not 1 <= speed <= 100:
            raise ValueError("开合速度需在1-100%范围内")
        self.instrument.write_register(0x0104, speed, functioncode=6)

    def get_power(self):
        """
        获取当前夹持力设置值

        :return: 夹持力百分比（20-100%）
        :rtype: int
        """
        return self.get_grip_force()

    def set_power(self, power):
        """
        设置电爪夹持力

        :param power: 夹持力百分比（20-100%）
        :type power: int
        :raises ValueError: 当power不在20-100范围内时触发
        """
        if not 20 <= power <= 100:
            raise ValueError("夹持力需在20-100%范围内")
        self.instrument.write_register(0x0101, power, functioncode=6)

    def init(self, mode=0x01):
        """
        初始化电爪（回零位或重新标定）

        :param mode: 初始化模式（0x01=夹持+旋转回零；0x02=夹持张开回零；0xA5=重新标定），默认0x01
        :type mode: int
        :return: 初始化状态（1=成功）
        :rtype: int
        :raises TimeoutError: 初始化超时（超过5秒未完成）时触发
        :raises ValueError: 当mode为不支持的模式时触发
        """
        supported_modes = [0x01, 0x02, 0xA5]
        if mode not in supported_modes:
            raise ValueError(f"初始化模式需为{supported_modes}之一")

        self.instrument.write_register(0x0100, mode, functioncode=6)

        # 等待初始化完成（超时5秒）
        timeout = 5
        start_time = time.time()
        while time.time() - start_time < timeout:
            status = self.get_init_status()
            if status == 1:  # 初始化成功
                if mode == 0xA5:
                    self.save_parameters()  # 重新标定后保存参数
                return status
            time.sleep(0.1)
        raise TimeoutError("电爪初始化超时，请检查硬件连接")

    def open(self, speed=50, power=50):
        """
        打开电爪（运动到最大张开位置）

        :param speed: 开合速度百分比（1-100%），默认50
        :type speed: int
        :param power: 夹持力百分比（20-100%），默认50
        :type power: int
        """
        self.set_speed(speed)
        self.set_power(power)
        self.set_position(1000)  # 最大张开位置
        # 等待到位
        while self.get_grip_status()[0] == 0:  # 0=运动中
            time.sleep(0.1)

    def close(self, speed=50, power=50):
        """
        关闭电爪（运动到闭合位置）

        :param speed: 开合速度百分比（1-100%），默认50
        :type speed: int
        :param power: 夹持力百分比（20-100%），默认50
        :type power: int
        """
        self.set_speed(speed)
        self.set_power(power)
        self.set_position(0)  # 闭合位置
        # 等待到位或夹物
        while self.get_grip_status()[0] == 0:  # 0=运动中
            time.sleep(0.1)

    def ready(self):
        """
        检查电爪是否就绪（初始化完成）

        :return: 就绪状态（True=已初始化，False=未初始化）
        :rtype: bool
        """
        return self.get_init_status() == 1

    def status(self):
        """
        获取电爪综合状态（夹持+旋转）

        :return: 状态字典，包含：
            - 'grip_status'：夹持状态（码值+描述）
            - 'rot_status'：旋转状态（码值+描述）
            - 'error_status'：错误状态（码值+描述）
        :rtype: dict
        """
        grip_code, grip_desc = self.get_grip_status()
        rot_code, rot_desc = self.get_rot_status()
        error_code, error_desc = self.get_error_status()

        return {
            "grip_status": {"code": grip_code, "desc": grip_desc},
            "rot_status": {"code": rot_code, "desc": rot_desc},
            "error_status": {"code": error_code, "desc": error_desc}
        }

    def exec_cmd(self, cmd, *args, **kwargs):
        """
        执行旋转电爪特有扩展命令（如旋转角度设置、旋转速度控制等）

        :param cmd: 命令名称（如"set_absolute_angle"、"stop_rotation"等）
        :type cmd: str
        :param args: 命令所需位置参数
        :param kwargs: 命令所需关键字参数
        :return: 命令执行结果（根据具体命令而定）
        :raises ValueError: 当cmd为不支持的命令时触发
        """
        cmd_map = {
            # 旋转控制相关
            "set_absolute_angle": self.set_absolute_angle,
            "set_relative_angle": self.set_relative_angle,
            "get_rot_angle_feedback": self.get_rot_angle_feedback,
            "set_rot_speed": self.set_rot_speed,
            "get_rot_speed": self.get_rot_speed,
            "set_rot_force": self.set_rot_force,
            "get_rot_force": self.get_rot_force,
            "stop_rotation": self.stop_rotation,
            "reset_rot_angle": self.reset_rot_angle,
            "get_rot_status": self.get_rot_status,
            "get_rot_init_status": self.get_rot_init_status,

            # 配置相关
            "save_parameters": self.save_parameters,
            "set_init_direction": self.set_init_direction,
            "set_device_id": self.set_device_id,
            "set_baudrate": self.set_baudrate,
            "set_stop_bits": self.set_stop_bits,
            "set_parity": self.set_parity,
            "test_io_params": self.test_io_params,
            "set_io_mode": self.set_io_mode,
            "set_auto_init": self.set_auto_init,
            "set_rot_stall_config": self.set_rot_stall_config,
            "set_stall_detect_time": self.set_stall_detect_time,

            # 状态查询相关
            "get_position_set": self.get_position_set,
            "get_init_status": self.get_init_status,
            "get_grip_status": self.get_grip_status,
            "get_position_feedback": self.get_position_feedback,
            "get_error_status": self.get_error_status,
            "monitor_stall_and_handle": self.monitor_stall_and_handle
        }
        if cmd not in cmd_map:
            raise ValueError(f"不支持的命令: {cmd}")
        return cmd_map[cmd](*args, **kwargs)

    # -------------------------- 扩展功能方法（旋转电爪特有） --------------------------
    def get_grip_force(self):
        """
        读取当前夹持力设置值

        :return: 夹持力百分比（20-100%）
        :rtype: int
        """
        return self.instrument.read_register(0x0101, functioncode=3)

    def get_position_set(self):
        """
        读取当前开合位置设置值（非实时反馈）

        :return: 位置设置值（0-1000‰）
        :rtype: int
        """
        return self.instrument.read_register(0x0103, functioncode=3)

    def get_grip_speed(self):
        """
        读取当前开合速度设置值

        :return: 开合速度百分比（1-100%）
        :rtype: int
        """
        return self.instrument.read_register(0x0104, functioncode=3)

    def set_absolute_angle(self, angle):
        """
        设置旋转绝对角度（支持大范围角度）

        :param angle: 绝对角度值（通过低位+高位组合实现大范围）
        :type angle: int
        :raises ValueError: 当高位溢出个数不在±160范围内时触发
        """
        # 拆分低位（-32768~32767）和高位（溢出计数）
        low_bits = angle % 32768
        high_bits = angle // 32768

        if high_bits < -160 or high_bits > 160:
            raise ValueError("高位溢出个数需在±160范围内")

        self.instrument.write_register(0x0105, low_bits, functioncode=6, signed=True)
        self.instrument.write_register(0x0106, high_bits, functioncode=6, signed=True)

    def set_rot_speed(self, speed):
        """
        设置旋转速度

        :param speed: 旋转速度百分比（1-100%）
        :type speed: int
        :raises ValueError: 当speed不在1-100范围内时触发
        """
        if not 1 <= speed <= 100:
            raise ValueError("旋转速度需在1-100%范围内")
        self.instrument.write_register(0x0107, speed, functioncode=6)

    def get_rot_speed(self):
        """
        读取当前旋转速度设置值

        :return: 旋转速度百分比（1-100%）
        :rtype: int
        """
        return self.instrument.read_register(0x0107, functioncode=3)

    def set_rot_force(self, force):
        """
        设置旋转力

        :param force: 旋转力百分比（20-100%）
        :type force: int
        :raises ValueError: 当force不在20-100范围内时触发
        """
        if not 20 <= force <= 100:
            raise ValueError("旋转力需在20-100%范围内")
        self.instrument.write_register(0x0108, force, functioncode=6)

    def get_rot_force(self):
        """
        读取当前旋转力设置值

        :return: 旋转力百分比（20-100%）
        :rtype: int
        """
        return self.instrument.read_register(0x0108, functioncode=3)

    def set_relative_angle(self, angle):
        """
        设置旋转相对角度

        :param angle: 相对角度值（-32768~32767）
        :type angle: int
        :raises ValueError: 当angle不在±32768范围内时触发
        """
        if not -32768 <= angle <= 32767:
            raise ValueError("相对角度需在±32768范围内")
        self.instrument.write_register(0x0109, angle, functioncode=6, signed=True)

    def get_init_status(self):
        """
        读取初始化状态

        :return: 状态码（0=未初始化；1=初始化成功）
        :rtype: int
        """
        return self.instrument.read_register(0x0200, functioncode=3)

    def get_grip_status(self):
        """
        读取夹持状态

        :return: 状态元组（状态码，状态描述）
            - 状态码：0=运动中；1=到达位置；2=夹住物体；3=物体掉落
            - 状态描述：对应状态码的字符串说明
        :rtype: tuple[int, str]
        """
        status = self.instrument.read_register(0x0201, functioncode=3)
        status_map = {
            0: "运动中",
            1: "到达位置",
            2: "夹住物体",
            3: "物体掉落"
        }
        return status, status_map.get(status, "未知状态")

    def get_position_feedback(self):
        """
        读取实时开合位置反馈

        :return: 位置值（0-1000‰）
        :rtype: int
        """
        return self.instrument.read_register(0x0202, functioncode=3)

    def get_error_status(self):
        """
        读取错误状态

        :return: 错误元组（错误码，错误描述）
            - 错误码：0=无错误；4=过热；8=过载；11=过速；16=初始化失败
            - 错误描述：对应错误码的字符串说明
        :rtype: tuple[int, str]
        """
        error_code = self.instrument.read_register(0x0205, functioncode=3)
        error_map = {
            0: "无错误",
            4: "过热",
            8: "过载",
            11: "过速",
            16: "初始化失败"
        }
        return error_code, error_map.get(error_code, f"未知错误 (代码:{error_code})")

    def get_rot_angle_feedback(self):
        """
        读取旋转角度实时反馈

        :return: 实时角度值（低位+高位×32768）
        :rtype: int
        """
        low = self.instrument.read_register(0x0208, functioncode=3, signed=True)
        high = self.instrument.read_register(0x0209, functioncode=3, signed=True)
        return low + high * 32768

    def get_rot_init_status(self):
        """
        读取旋转初始化状态

        :return: 状态码（0=未初始化；1=成功；2=初始化中）
        :rtype: int
        """
        return self.instrument.read_register(0x020A, functioncode=3)

    def get_rot_status(self):
        """
        读取旋转状态

        :return: 状态元组（状态码，状态描述）
            - 状态码：0=运动中；1=到达位置；2=堵转；3=堵转停转
            - 状态描述：对应状态码的字符串说明
        :rtype: tuple[int, str]
        """
        status = self.instrument.read_register(0x020B, functioncode=3)
        status_map = {
            0: "运动中",
            1: "到达位置",
            2: "堵转",
            3: "堵转停转"
        }
        return status, status_map.get(status, "未知状态")

    def save_parameters(self):
        """
        保存当前参数到Flash（修改配置后需执行）
        """
        self.instrument.write_register(0x0300, 0x01, functioncode=6)
        time.sleep(2)  # 确保写入完成

    def set_init_direction(self, direction):
        """
        设置初始化方向

        :param direction: 方向（0=打开，默认；1=关闭）
        :type direction: int
        :raises ValueError: 当direction不是0或1时触发
        """
        if direction not in [0, 1]:
            raise ValueError("初始化方向需为0（打开）或1（关闭）")
        self.instrument.write_register(0x0301, direction, functioncode=6)

    def set_device_id(self, dev_id):
        """
        设置设备Modbus从机ID

        :param dev_id: 从机ID（1-247）
        :type dev_id: int
        :raises ValueError: 当dev_id不在1-247范围内时触发
        """
        if not 1 <= dev_id <= 247:
            raise ValueError("设备ID需在1-247范围内")
        self.instrument.write_register(0x0302, dev_id, functioncode=6)

    def set_baudrate(self, baud_code):
        """
        设置通信波特率

        :param baud_code: 波特率代码（0=115200；1=57600；2=38400；3=19200；4=9600；5=4800）
        :type baud_code: int
        :raises ValueError: 当baud_code不在0-5范围内时触发
        """
        if not 0 <= baud_code <= 5:
            raise ValueError("波特率代码需在0-5范围内")
        self.instrument.write_register(0x0303, baud_code, functioncode=6)

    def set_stop_bits(self, stop_bits):
        """
        设置通信停止位

        :param stop_bits: 停止位（0=1位，默认；1=2位）
        :type stop_bits: int
        :raises ValueError: 当stop_bits不是0或1时触发
        """
        if stop_bits not in [0, 1]:
            raise ValueError("停止位需为0（1位）或1（2位）")
        self.instrument.write_register(0x0304, stop_bits, functioncode=6)

    def set_parity(self, parity):
        """
        设置通信校验位

        :param parity: 校验位（0=无校验，默认；1=奇校验；2=偶校验）
        :type parity: int
        :raises ValueError: 当parity不在0-2范围内时触发
        """
        if not 0 <= parity <= 2:
            raise ValueError("校验位需在0-2范围内")
        self.instrument.write_register(0x0305, parity, functioncode=6)

    def test_io_params(self, group):
        """
        测试预设IO参数组

        :param group: 组号（1-4）
        :type group: int
        :raises ValueError: 当group不在1-4范围内时触发
        """
        if not 1 <= group <= 4:
            raise ValueError("IO参数组号需在1-4范围内")
        self.instrument.write_register(0x0400, group, functioncode=6)

    def set_io_mode(self, enable):
        """
        切换IO模式（开启/关闭）

        :param enable: 模式开关（0=关闭，默认；1=开启）
        :type enable: int
        :raises ValueError: 当enable不是0或1时触发
        """
        if enable not in [0, 1]:
            raise ValueError("IO模式需为0（关闭）或1（开启）")
        self.instrument.write_register(0x0402, enable, functioncode=6)

    def stop_rotation(self):
        """
        停止旋转（规划性停止，0.5秒内完成）
        """
        self.instrument.write_register(0x0502, 0x01, functioncode=6)
        time.sleep(0.5)  # 确保完全停止

    def set_auto_init(self, enable):
        """
        设置上电自动初始化功能

        :param enable: 自动初始化开关（0=关闭，默认；1=开启）
        :type enable: int
        :raises ValueError: 当enable不是0或1时触发
        """
        if enable not in [0, 1]:
            raise ValueError("自动初始化需为0（关闭）或1（开启）")
        self.instrument.write_register(0x0504, enable, functioncode=6)

    def set_rot_stall_config(self, enable):
        """
        设置旋转堵转停转配置

        :param enable: 配置开关（0=不停转，默认；1=堵转停转）
        :type enable: int
        :raises ValueError: 当enable不是0或1时触发
        """
        if enable not in [0, 1]:
            raise ValueError("堵转停转配置需为0（不停转）或1（堵转停转）")
        self.instrument.write_register(0x0505, enable, functioncode=6)

    def reset_rot_angle(self, mode=0x01):
        """
        复位旋转角度

        :param mode: 复位模式（0x01=复位到±360°内；0xA5=复位到0°并运动到初始位置），默认0x01
        :type mode: int
        :raises ValueError: 当mode不是0x01或0xA5时触发
        """
        if mode not in [0x01, 0xA5]:
            raise ValueError("复位模式需为0x01或0xA5")
        self.instrument.write_register(0x0506, mode, functioncode=6)

    def set_stall_detect_time(self, ms):
        """
        设置堵转检测时间

        :param ms: 检测时间（0-255，单位10ms，默认100=1秒）
        :type ms: int
        :raises ValueError: 当ms不在0-255范围内时触发
        """
        if not 0 <= ms <= 255:
            raise ValueError("堵转检测时间需在0-255范围内")
        self.instrument.write_register(0x0508, ms, functioncode=6)

    def close_serial(self):
        """
        关闭串口连接（区别于电爪闭合动作）
        """
        if self.instrument.serial.is_open:
            self.instrument.serial.close()

    def monitor_stall_and_handle(self, rotation_timeout=30):
        """
        实时监控旋转状态，检测到堵转立即停止并张开夹爪

        :param rotation_timeout: 最大旋转超时时间（秒），默认30
        :type rotation_timeout: int
        """
        start_time = time.time()
        print("开始实时监控旋转状态...")

        while True:
            # 读取旋转状态
            try:
                rot_status, rot_status_desc = self.get_rot_status()
                print(f"当前旋转状态：{rot_status_desc}（状态码：{rot_status}）")
            except Exception as e:
                print(f"读取旋转状态失败: {e}")
                time.sleep(0.5)
                continue

            # 检测到堵转（状态2=堵转 或 3=堵转停转）
            if rot_status in [2, 3]:
                print(f"检测到{rot_status_desc}，执行紧急处理...")

                # 停止旋转
                self.stop_rotation()
                time.sleep(0.1)

                # 完全张开夹爪
                self.set_speed(50)
                self.set_position(1000)

                # 等待张开完成
                print("等待夹爪完全张开...")
                while True:
                    try:
                        grip_status, grip_desc = self.get_grip_status()
                        print(f"夹持状态: {grip_desc}")
                        if grip_status == 1:  # 到达位置
                            print("夹爪已完全张开，堵转处理完成")
                            break
                    except Exception as e:
                        print(f"读取夹持状态失败: {e}")
                    time.sleep(0.1)
                return

            # 旋转正常完成（状态1=到达位置）
            if rot_status == 1:
                print("旋转正常完成")
                break

            # 超时保护
            if time.time() - start_time > rotation_timeout:
                print(f"旋转超时（超过{rotation_timeout}秒），强制停止")
                self.stop_rotation()
                break

            time.sleep(0.1)


# -------------------------- 使用示例 --------------------------
if __name__ == "__main__":
    # 设备配置参数
    device_config = {
        'port': 'COM7',  # 实际串口号
        'slave_id': 1  # 从机地址
    }

    # 初始化设备
    rgi = DHRGIController(
        device_id="rgi_001",
        device_type="rotary_gripper",
        device_name="RGI-Series",
        device_config=device_config
    )

    try:
        print("启动旋转电爪控制...")

        # 配置堵转处理参数
        rgi.exec_cmd("set_rot_stall_config", 1)  # 开启堵转停转
        rgi.exec_cmd("set_stall_detect_time", 0)  # 500ms检测时间
        rgi.exec_cmd("save_parameters")  # 保存配置

        # 设置基础参数
        rgi.exec_cmd("set_rot_speed", 1)
        rgi.set_speed(1)  # 开合速度
        rgi.exec_cmd("set_rot_force", 100)
        rgi.set_power(100)  # 夹持力

        # 初始化电爪
        print("执行初始化...")
        init_status = rgi.init(mode=0x01)  # 夹持+旋转回零
        if not rgi.ready():
            print("初始化失败，程序退出")
            exit()
        print("初始化成功")

        # 完全张开夹爪
        print("\n完全张开夹爪...")
        rgi.open()
        print(f"位置反馈: {rgi.get_position()}‰")
        print(f"夹持状态: {rgi.exec_cmd('get_grip_status')[1]}")
        time.sleep(2)

        # 夹紧物体
        print("\n夹紧物体...")
        rgi.close()
        print(f"夹持状态: {rgi.exec_cmd('get_grip_status')[1]}")
        time.sleep(2)

        # 旋转操作+堵转监控
        print("\n开始旋转操作...")
        rgi.exec_cmd("set_rot_speed", 30)
        rgi.exec_cmd("set_rot_force", 50)
        rgi.exec_cmd("set_relative_angle", -1800)  # 反向旋转
        rgi.exec_cmd("monitor_stall_and_handle", rotation_timeout=50)

    except Exception as e:
        print(f"发生错误: {str(e)}")
    finally:
        rgi.close_serial()
        print("\n程序结束，串口已关闭")