import minimalmodbus
import serial
import time


class RGIControlFull:
    """RGI系列旋转电爪完整命令封装"""

    def __init__(self, port='COM4', slave_id=1):
        """初始化通信参数"""
        self.instrument = minimalmodbus.Instrument(port, slave_id, mode='rtu')
        self.instrument.serial.baudrate = 115200
        self.instrument.serial.bytesize = 8
        self.instrument.serial.parity = serial.PARITY_NONE
        self.instrument.serial.stopbits = 1
        self.instrument.serial.timeout = 1.0
        self.instrument.clear_buffers_before_each_transaction = True

    # -------------------------- 2.3.3.1 初始化夹爪 --------------------------
    def init_gripper(self, mode):
        """
        初始化夹爪
        :param mode: 初始化模式（RGI100系列：0x01=夹持+旋转回零；0x02=夹持张开回零；0xA5=重新标定等）
        :return: 初始化状态（1=成功，0=未初始化，2=初始化中）
        """
        # 写入初始化命令
        self.instrument.write_register(0x0100, mode, functioncode=6)

        # 等待初始化完成
        timeout = 5  # 最大等待5秒
        start_time = time.time()

        while time.time() - start_time < timeout:
            status = self.instrument.read_register(0x0200, functioncode=3)
            if status == 1:  # 初始化成功
                # 如果是0xA5初始化，需要保存
                if mode == 0xA5:
                    self.save_parameters()
                return status
            time.sleep(0.1)

        # 超时处理
        raise TimeoutError("夹爪初始化超时，请检查硬件连接")

    # -------------------------- 2.3.3.2 力值 --------------------------
    def set_grip_force(self, force):
        """
        设置夹持力
        :param force: 力值百分比（20-100）
        """
        assert 20 <= force <= 100, "力值需在20-100%"
        self.instrument.write_register(0x0101, force, functioncode=6)

    def get_grip_force(self):
        """读取当前夹持力设置"""
        return self.instrument.read_register(0x0101, functioncode=3)

    # -------------------------- 2.3.3.3 位置 --------------------------
    def set_position(self, position):
        """
        设置开合位置
        :param position: 位置千分比（0-1000）
        """
        assert 0 <= position <= 1000, "位置需在0-1000‰"
        self.instrument.write_register(0x0103, position, functioncode=6)

    def get_position_set(self):
        """读取当前位置设置"""
        return self.instrument.read_register(0x0103, functioncode=3)

    # -------------------------- 2.3.3.4 速度 --------------------------
    def set_grip_speed(self, speed):
        """
        设置开合速度
        :param speed: 速度百分比（1-100）
        """
        assert 1 <= speed <= 100, "速度需在1-100%"
        self.instrument.write_register(0x0104, speed, functioncode=6)

    def get_grip_speed(self):
        """读取当前开合速度设置"""
        return self.instrument.read_register(0x0104, functioncode=3)

    # -------------------------- 2.3.3.5 绝对角度低位&高位 --------------------------
    def set_absolute_angle(self, angle):
        """
        设置绝对旋转角度（完整实现，支持大角度范围）
        :param angle: 角度值（需结合高位处理大范围角度）
        """
        # 处理低位（-32768~32767）
        low_bits = angle % 32768
        # 处理高位（溢出计数）
        high_bits = angle // 32768

        # 检查高位范围（手册2.3.3.5）
        if high_bits < -160 or high_bits > 160:
            raise ValueError("高位溢出个数需在±160范围内")

        # 写入寄存器
        self.instrument.write_register(0x0105, low_bits, functioncode=6, signed=True)
        self.instrument.write_register(0x0106, high_bits, functioncode=6, signed=True)

    # -------------------------- 2.3.3.6 旋转速度 --------------------------
    def set_rot_speed(self, speed):
        """
        设置旋转速度
        :param speed: 速度百分比（1-100）
        """
        assert 1 <= speed <= 100, "旋转速度需在1-100%"
        self.instrument.write_register(0x0107, speed, functioncode=6)

    def get_rot_speed(self):
        """读取当前旋转速度设置"""
        return self.instrument.read_register(0x0107, functioncode=3)

    # -------------------------- 2.3.3.7 旋转力 --------------------------
    def set_rot_force(self, force):
        """
        设置旋转力
        :param force: 旋转力百分比（20-100）
        """
        assert 20 <= force <= 100, "旋转力需在20-100%"
        self.instrument.write_register(0x0108, force, functioncode=6)

    def get_rot_force(self):
        """读取当前旋转力设置"""
        return self.instrument.read_register(0x0108, functioncode=3)

    # -------------------------- 2.3.3.8 相对旋转角度 --------------------------
    def set_relative_angle(self, angle):
        """
        设置相对旋转角度（关键修复：使用signed=True支持负数）
        :param angle: 相对角度值（-32768~32767）
        """
        assert -32768 <= angle <= 32767, "相对角度需在±32768"
        self.instrument.write_register(0x0109, angle, functioncode=6, signed=True)

    # -------------------------- 2.3.3.9 初始化状态反馈 --------------------------
    def get_init_status(self):
        """
        读取初始化状态
        :return: 0=未初始化；1=初始化成功
        """
        return self.instrument.read_register(0x0200, functioncode=3)

    # -------------------------- 2.3.3.10 夹持状态反馈 --------------------------
    def get_grip_status(self):
        """
        读取夹持状态
        :return: 状态码和描述
        """
        status = self.instrument.read_register(0x0201, functioncode=3)
        status_map = {0: "运动中", 1: "到达位置", 2: "夹住物体", 3: "物体掉落"}
        return status, status_map.get(status, "未知状态")

    # -------------------------- 2.3.3.11 位置反馈 --------------------------
    def get_position_feedback(self):
        """读取实时位置反馈"""
        return self.instrument.read_register(0x0202, functioncode=3)

    # -------------------------- 2.3.3.12 错误/警告/信息/反馈 --------------------------
    def get_error_status(self):
        """
        读取错误状态
        :return: 错误码和描述
        """
        error_code = self.instrument.read_register(0x0205, functioncode=3)
        error_map = {0: "无错误", 4: "过热", 8: "过载", 11: "过速", 16: "初始化失败"}
        return error_code, error_map.get(error_code, f"未知错误 (代码:{error_code})")

    # -------------------------- 2.3.3.13 旋转角度实时反馈 --------------------------
    def get_rot_angle_feedback(self):
        """
        读取旋转角度反馈（完整实现）
        :return: 实时角度（低位+高位×32768）
        """
        low = self.instrument.read_register(0x0208, functioncode=3, signed=True)
        high = self.instrument.read_register(0x0209, functioncode=3, signed=True)
        return low + high * 32768

    # -------------------------- 2.3.3.14 旋转初始化状态反馈 --------------------------
    def get_rot_init_status(self):
        """
        读取旋转初始化状态
        :return: 0=未初始化；1=成功；2=初始化中
        """
        return self.instrument.read_register(0x020A, functioncode=3)

    # -------------------------- 2.3.3.15 旋转状态反馈 --------------------------
    def get_rot_status(self):
        """
        读取旋转状态（完整实现）
        :return: 状态码和描述
        """
        status = self.instrument.read_register(0x020B, functioncode=3)
        status_map = {0: "运动中", 1: "到达位置", 2: "堵转", 3: "堵转停转"}
        return status, status_map.get(status, "未知状态")

    # -------------------------- 2.3.3.16 写入保存 --------------------------
    def save_parameters(self):
        """保存参数到Flash"""
        self.instrument.write_register(0x0300, 0x01, functioncode=6)
        time.sleep(2)  # 确保写入完成

    # -------------------------- 2.3.3.17 初始化方向 --------------------------
    def set_init_direction(self, direction):
        """
        设置初始化方向
        :param direction: 0=打开（默认）；1=关闭
        """
        assert direction in [0, 1], "方向需为0或1"
        self.instrument.write_register(0x0301, direction, functioncode=6)

    # -------------------------- 2.3.3.18 设备ID --------------------------
    def set_device_id(self, dev_id):
        """
        设置设备ID
        :param dev_id: 1-247（默认1）
        """
        assert 1 <= dev_id <= 247, "ID需在1-247"
        self.instrument.write_register(0x0302, dev_id, functioncode=6)

    # -------------------------- 2.3.3.19 波特率 --------------------------
    def set_baudrate(self, baud_code):
        """
        设置波特率
        :param baud_code: 0=115200；1=57600；2=38400；3=19200；4=9600；5=4800
        """
        assert 0 <= baud_code <= 5, "波特率代码需0-5"
        self.instrument.write_register(0x0303, baud_code, functioncode=6)

    # -------------------------- 2.3.3.20 停止位 --------------------------
    def set_stop_bits(self, stop_bits):
        """
        设置停止位
        :param stop_bits: 0=1位（默认）；1=2位
        """
        assert stop_bits in [0, 1], "停止位需为0或1"
        self.instrument.write_register(0x0304, stop_bits, functioncode=6)

    # -------------------------- 2.3.3.21 校验位 --------------------------
    def set_parity(self, parity):
        """
        设置校验位
        :param parity: 0=无校验（默认）；1=奇校验；2=偶校验
        """
        assert parity in [0, 1, 2], "校验位需为0-2"
        self.instrument.write_register(0x0305, parity, functioncode=6)

    # -------------------------- 2.3.3.22 IO参数测试 --------------------------
    def test_io_params(self, group):
        """
        测试IO参数组
        :param group: 1-4（四组预设IO参数）
        """
        assert 1 <= group <= 4, "组号需1-4"
        self.instrument.write_register(0x0400, group, functioncode=6)

    # -------------------------- 2.3.3.23 IO模式开关 --------------------------
    def set_io_mode(self, enable):
        """
        开启/关闭IO模式
        :param enable: 0=关闭（默认）；1=开启
        """
        assert enable in [0, 1], "模式需为0或1"
        self.instrument.write_register(0x0402, enable, functioncode=6)

    # -------------------------- 2.3.3.25 旋转停止 --------------------------
    def stop_rotation(self):
        """停止旋转（规划性停止，0.5秒内完成）"""
        self.instrument.write_register(0x0502, 0x01, functioncode=6)
        time.sleep(0.5)  # 确保完全停止

    # -------------------------- 2.3.3.26 自动初始化 --------------------------
    def set_auto_init(self, enable):
        """
        设置上电自动初始化
        :param enable: 0=关闭（默认）；1=开启
        """
        assert enable in [0, 1], "自动初始化需为0或1"
        self.instrument.write_register(0x0504, enable, functioncode=6)

    # -------------------------- 2.3.3.27 旋转堵转停转配置 --------------------------
    def set_rot_stall_config(self, enable):
        """
        设置旋转堵转停转
        :param enable: 0=不停转（默认）；1=堵转停转
        """
        assert enable in [0, 1], "配置需为0或1"
        self.instrument.write_register(0x0505, enable, functioncode=6)

    # -------------------------- 2.3.3.28 复位旋转角度 --------------------------
    def reset_rot_angle(self, mode=0x01):
        """
        复位旋转角度
        :param mode: 0x01=复位到±360°内；0xA5=复位到0°并运动到初始位置
        """
        assert mode in [0x01, 0xA5], "模式需为0x01或0xA5"
        self.instrument.write_register(0x0506, mode, functioncode=6)

    # -------------------------- 2.3.3.29 堵转检测时间 --------------------------
    def set_stall_detect_time(self, ms):
        """
        设置堵转检测时间
        :param ms: 0-255（单位10ms，默认100=1秒）
        """
        assert 0 <= ms <= 255, "检测时间需0-255"
        self.instrument.write_register(0x0508, ms, functioncode=6)

    def close(self):
        """关闭串口连接"""
        if self.instrument.serial.is_open:
            self.instrument.serial.close()

    # -------------------------- 功能函数 堵转检测 --------------------------
    def monitor_stall_and_handle(self, rotation_timeout=30):
        """
        实时监控旋转状态，检测到堵转立即停止并张开夹爪（完整实现）
        :param rotation_timeout: 最大旋转超时时间（秒），防止无限等待
        """
        start_time = time.time()
        print("开始实时监控旋转状态...")

        while True:
            # 1. 实时读取旋转状态
            try:
                rot_status, rot_status_desc = self.get_rot_status()
                print(f"当前旋转状态：{rot_status_desc}（状态码：{rot_status}）")
            except Exception as e:
                print(f"读取旋转状态失败: {e}")
                time.sleep(0.5)
                continue

            # 2. 检测到堵转（状态2=堵转 或 3=堵转停转，手册2.3.3.15）
            if rot_status in [2, 3]:
                print(f"检测到{rot_status_desc}，执行紧急处理...")

                # 2.1 停止旋转
                self.stop_rotation()
                time.sleep(0.1)  # 确保0.5秒内停止（手册说明）

                # 2.2 完全张开夹爪
                self.set_grip_speed(50)  # 设定张开速度（1-100%）
                self.set_position(1000)  # 最大张开位置

                # 2.3 等待张开完成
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
                return  # 退出监控

            # 3. 旋转正常完成（状态1=到达位置，手册2.3.3.15）
            if rot_status == 1:
                print("旋转正常完成")
                break

            # 4. 超时保护（防止无限等待）
            if time.time() - start_time > rotation_timeout:
                print(f"旋转超时（超过{rotation_timeout}秒），强制停止")
                self.stop_rotation()
                break

            # 5. 检测间隔（避免频繁查询）
            time.sleep(0.1)


if __name__ == "__main__":
    # 初始化控制器（替换为实际串口）
    gripper = RGIControlFull(port='COM7')

    try:
        # 配置堵转处理参数
        gripper.set_rot_stall_config(1)  # 开启堵转停转
        gripper.set_stall_detect_time(0)  # 500ms检测时间
        gripper.save_parameters()  # 保存配置

        # 设置速度和力值
        gripper.set_rot_speed(1)
        gripper.set_grip_speed(1)
        gripper.set_rot_force(100)
        gripper.set_grip_force(100)

        # 1. 手动初始化夹爪
        print("执行初始化...")
        init_status = gripper.init_gripper(mode=0x01)  # 夹持+旋转回零
        if init_status != 1:
            print("初始化失败，程序退出")
            exit()
        print("初始化成功")

        # 2. 完全张开夹爪
        print("\n完全张开夹爪...")
        gripper.set_position(1000)  # 最大行程
        while True:
            grip_status, grip_desc = gripper.get_grip_status()
            print(f"夹持状态: {grip_desc}")
            if grip_status == 1:  # 到达位置
                print("夹爪已完全张开")
                break
            time.sleep(0.1)

        # 3. 夹紧物体
        print("\n夹紧物体...")
        gripper.set_position(0)  # 闭合
        while True:
            grip_status, grip_desc = gripper.get_grip_status()
            print(f"夹持状态: {grip_desc}")
            if grip_status in [1, 2]:  # 到达位置或夹住物体
                print("物体已夹紧")
                break
            time.sleep(0.1)

        # 4. 旋转操作+实时堵转监控
        print("\n开始旋转操作...")
        gripper.set_rot_speed(30)
        gripper.set_rot_force(50)
        gripper.set_relative_angle(-1800)  # 反向旋转
        gripper.monitor_stall_and_handle(rotation_timeout=50)

    except Exception as e:
        print(f"程序运行出错: {e}")
    finally:
        gripper.close()
        print("\n程序结束")