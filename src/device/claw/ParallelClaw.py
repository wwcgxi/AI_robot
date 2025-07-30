import minimalmodbus
import serial
import time


class PGI140Controller:
    """PGI-140平行电爪完整命令封装（基于手册2.3.3命令详解）"""

    def __init__(self, port='COM4', slave_id=1):
        """初始化Modbus-RTU通信参数"""
        self.instrument = minimalmodbus.Instrument(
            port=port,
            slaveaddress=slave_id,
            mode='rtu'
        )
        # 通信参数（手册2.2默认配置）
        self.instrument.serial.baudrate = 115200
        self.instrument.serial.bytesize = 8
        self.instrument.serial.parity = serial.PARITY_NONE
        self.instrument.serial.stopbits = 1
        self.instrument.serial.timeout = 1.0
        self.instrument.clear_buffers_before_each_transaction = True

    # -------------------------- 2.3.3.1 初始化夹爪 --------------------------
    def init_gripper(self, mode):
        """
        初始化夹爪（重新标定或回零位）
        :param mode: 1=回零位；0xA5=重新标定（一合一开动作）
        :return: 初始化状态（1=成功）
        """
        if mode not in [1, 0xA5]:
            raise ValueError("初始化模式必须为1或0xA5")

        self.instrument.write_register(0x0100, mode, functioncode=6)

        # 等待初始化完成（手册说明0.5-3秒）
        timeout = 5
        start_time = time.time()
        while time.time() - start_time < timeout:
            status = self.instrument.read_register(0x0200, functioncode=3)
            if status == 1:
                if mode == 0xA5:
                    self.save_parameters()  # 重新标定后需保存
                return status
            time.sleep(0.1)
        raise TimeoutError("初始化超时")

    # -------------------------- 2.3.3.2 力值设置 --------------------------
    def set_force(self, force):
        """
        设置夹持力（20-100%）
        :param force: 力值百分比（对应40-140N）
        """
        if not 20 <= force <= 100:
            raise ValueError("力值必须在20-100%范围内")
        self.instrument.write_register(0x0101, force, functioncode=6)

    def get_force(self):
        """读取当前力值设置"""
        return self.instrument.read_register(0x0101, functioncode=3)

    # -------------------------- 2.3.3.3 位置设置 --------------------------
    def set_position(self, position):
        """
        设置开合位置（0-1000‰）
        :param position: 0=闭合，1000=最大张开（对应0-80mm行程）
        """
        if not 0 <= position <= 1000:
            raise ValueError("位置必须在0-1000‰范围内")
        self.instrument.write_register(0x0103, position, functioncode=6)

    def get_position_set(self):
        """读取当前位置设置值"""
        return self.instrument.read_register(0x0103, functioncode=3)

    def get_position_feedback(self):
        """读取实时位置反馈（0-1000‰）"""
        return self.instrument.read_register(0x0202, functioncode=3)

    # -------------------------- 2.3.3.5 速度设置 --------------------------
    def set_speed(self, speed):
        """
        设置运行速度（1-100%）
        :param speed: 速度百分比
        """
        if not 1 <= speed <= 100:
            raise ValueError("速度必须在1-100%范围内")
        self.instrument.write_register(0x0104, speed, functioncode=6)

    def get_speed(self):
        """读取当前速度设置"""
        return self.instrument.read_register(0x0104, functioncode=3)

    # -------------------------- 2.3.3.6 初始化状态反馈 --------------------------
    def get_init_status(self):
        """
        读取初始化状态
        :return: 0=未初始化；1=成功；2=初始化中
        """
        return self.instrument.read_register(0x0200, functioncode=3)

    # -------------------------- 2.3.3.7 夹持状态反馈 --------------------------
    def get_grip_status(self):
        """
        读取夹持状态
        :return: 状态码及描述（0=运动中；1=到位；2=夹住物体；3=物体掉落）
        """
        status = self.instrument.read_register(0x0201, functioncode=3)
        status_map = {
            0: "运动中",
            1: "到达位置（未夹物）",
            2: "夹住物体",
            3: "物体掉落"
        }
        return status, status_map.get(status, "未知状态")

    # -------------------------- 2.3.3.9 写入保存 --------------------------
    def save_parameters(self):
        """保存参数到Flash（修改后需执行）"""
        self.instrument.write_register(0x0300, 1, functioncode=6)
        time.sleep(2)  # 手册说明写入需1-2秒

    # -------------------------- 2.3.3.10 初始化方向 --------------------------
    def set_init_direction(self, direction):
        """
        设置初始化方向
        :param direction: 0=打开（默认）；1=关闭
        """
        if direction not in [0, 1]:
            raise ValueError("方向必须为0（打开）或1（关闭）")
        self.instrument.write_register(0x0301, direction, functioncode=6)

    # -------------------------- 2.3.3.11 设备ID设置 --------------------------
    def set_device_id(self, dev_id):
        """
        设置设备ID
        :param dev_id: 1-255（默认1）
        """
        if not 1 <= dev_id <= 255:
            raise ValueError("设备ID必须在1-255范围内")
        self.instrument.write_register(0x0302, dev_id, functioncode=6)
        self.save_parameters()
        self.instrument.slaveaddress = dev_id  # 更新当前连接ID

    # -------------------------- 2.3.3.12 波特率设置 --------------------------
    def set_baudrate(self, baud_code):
        """
        设置波特率
        :param baud_code: 0=115200（默认）；1=57600；2=38400；3=19200；4=9600；5=4800
        """
        if baud_code not in [0, 1, 2, 3, 4, 5]:
            raise ValueError("波特率代码必须为0-5")
        self.instrument.write_register(0x0303, baud_code, functioncode=6)
        self.save_parameters()

    # -------------------------- 2.3.3.13 停止位设置 --------------------------
    def set_stop_bits(self, stop_bits):
        """
        设置停止位
        :param stop_bits: 0=1位（默认）；1=2位
        """
        if stop_bits not in [0, 1]:
            raise ValueError("停止位必须为0（1位）或1（2位）")
        self.instrument.write_register(0x0304, stop_bits, functioncode=6)
        self.save_parameters()

    # -------------------------- 2.3.3.14 校验位设置 --------------------------
    def set_parity(self, parity):
        """
        设置校验位
        :param parity: 0=无校验（默认）；1=奇校验；2=偶校验
        """
        if parity not in [0, 1, 2]:
            raise ValueError("校验位必须为0-2")
        self.instrument.write_register(0x0305, parity, functioncode=6)
        self.save_parameters()

    # -------------------------- 2.3.3.15 IO参数测试 --------------------------
    def test_io_group(self, group):
        """
        测试预设IO参数组
        :param group: 1-4（四组预设参数）
        """
        if not 1 <= group <= 4:
            raise ValueError("组号必须为1-4")
        self.instrument.write_register(0x0400, group, functioncode=6)

    # -------------------------- 2.3.3.16 IO模式开关 --------------------------
    def set_io_mode(self, enable):
        """
        切换IO模式
        :param enable: 0=关闭（默认）；1=开启
        """
        if enable not in [0, 1]:
            raise ValueError("IO模式必须为0（关闭）或1（开启）")
        self.instrument.write_register(0x0402, enable, functioncode=6)
        self.save_parameters()

    # -------------------------- 2.3.3.17 IO高低电平选择 --------------------------
    def set_io_level(self, io_type, level):
        """
        设置IO输入/输出电平类型
        :param io_type: 'input'=输入；'output'=输出
        :param level: 0=0V有效（NPN，默认）；1=24V有效（PNP）
        """
        addr = 0x0404 if io_type == 'input' else 0x0403
        if level not in [0, 1]:
            raise ValueError("电平必须为0（0V）或1（24V）")
        self.instrument.write_register(addr, level, functioncode=6)
        self.save_parameters()

    # -------------------------- 2.3.3.18 自动初始化 --------------------------
    def set_auto_init(self, enable):
        """
        设置上电自动初始化
        :param enable: 0=关闭（默认）；1=开启
        """
        if enable not in [0, 1]:
            raise ValueError("自动初始化必须为0或1")
        self.instrument.write_register(0x0504, enable, functioncode=6)
        self.save_parameters()

    # -------------------------- 夹爪开合控制函数 --------------------------
    def open_gripper(self, force=50, speed=50):
        """打开夹爪（位置1000）"""
        self.set_force(force)
        self.set_speed(speed)
        self.set_position(1000)
        # 等待到位
        while self.get_grip_status()[0] == 0:
            time.sleep(0.1)

    def close_gripper(self, force=50, speed=50):
        """关闭夹爪（位置0）"""
        self.set_force(force)
        self.set_speed(speed)
        self.set_position(0)
        # 等待到位或夹物
        while self.get_grip_status()[0] == 0:
            time.sleep(0.1)

    def close(self):
        """关闭串口连接"""
        if self.instrument.serial.is_open:
            self.instrument.serial.close()


# -------------------------- 使用示例 --------------------------
if __name__ == "__main__":
    # 初始化控制器（根据实际端口修改）
    gripper = PGI140Controller(port='COM8', slave_id=1)

    gripper.set_auto_init(1)

    gripper.set_position(300)

    try:
        print("连接夹爪...")

        # 1. 初始化夹爪
        if gripper.get_init_status() == 0:
            print("初始化夹爪...")
            gripper.init_gripper(mode=1)  # 回零位初始化
            print(f"初始化状态: {gripper.get_init_status()} (1=成功)")

        # 2. 打开夹爪
        print("\n打开夹爪...")
        gripper.open_gripper(force=60, speed=100)
        status, desc = gripper.get_grip_status()
        print(f"打开状态: {desc}，位置: {gripper.get_position_feedback()}‰")
        time.sleep(2)

        # 3. 关闭夹爪
        print("\n关闭夹爪...")
        gripper.close_gripper(force=60, speed=100)
        status, desc = gripper.get_grip_status()
        print(f"关闭状态: {desc}，位置: {gripper.get_position_feedback()}‰")
        time.sleep(2)

        # 4. 读取当前参数
        print("\n当前参数:")
        print(f"力值: {gripper.get_force()}%")
        print(f"速度: {gripper.get_speed()}%")

    except Exception as e:
        print(f"错误: {e}")
    finally:
        gripper.close()
        print("\n程序结束")