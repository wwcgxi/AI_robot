import ctypes

from ctypes import *
import os

# 获取工程根目录
global root_dir
root_dir = os.getenv('su_xin_robot_home')
ctypes.CDLL("{}\\lib\\cgx\\cr_sdk.dll".format(root_dir))


import cgxiapi
import basestruct


class CGXArm:
    def __init__(self, ip, port):
        self.robot_handle = 1
        self.arm_ip = ip
        self.arm_port = port

        self.current_cs = 0  # 0:基坐标, 1:关节坐标, 2:点坐标, 3:线坐标, 4:面坐标, 5:工具坐标, 6:视角坐标

    def __del__(self):
        print("CGXArm::__del__")
        cgxiapi.cr_destroy_robot(self.robot_handle)

    def connect(self):

        # ip = "127.0.0.1"

        # ip = "192.168.6.6"

        re0 = cgxiapi.cr_create_robot(self.robot_handle, self.arm_ip, self.arm_port, "123")
        if re0[0].value == 0:
            print("找到机械臂.. 是否已连接需要写判断")
        else:
            print("未检测到机械臂")
        self.robot_handle = re0[1].value

    def get_all_path_index(self):
        result = cgxiapi.cr_path_all_index_get(self.robot_handle)
        # 读取控制柜当前存在的轨迹索引
        print("读取控制柜当前存在的轨迹索引结果：", result[0].value)
        if result[0].value != 0:  # 判断读取控制柜当前存在的轨迹索引是否成功
            exit()
        print("所有轨迹索引:", result[1][0:result[2].value], "轨迹索引数组有效长度:", result[2].value)

    def download_cr_path(self, joint_pose):
        pathDownloadData = basestruct.PathDownloadData()

        path_points_buf = create_string_buffer(sizeof(basestruct.PathPoint) * 10)

        pathDownloadData.pathData.pathPoints = POINTER(basestruct.PathPoint)(path_points_buf)

        # pathDownloadData.pathData.pathPoints[0].pose = (227.21, -124.64, 501.83, 79.12, 107.69, 38.69)
        pathDownloadData.pathData.pathPoints[0].jointpos = joint_pose
        print(pathDownloadData.pathData.pathPoints[0].pose[0])
        print(pathDownloadData.pathData.pathPoints[0].jointpos[0])
        # filePath = b"D:/trait.crpath"
        # result = cgxiapi.cr_path_file2pathData(filePath, pathDownloadData.pathData)
        # 轨迹文件转换为轨迹数据

        pathDownloadData.pathData.pathPointsNum = 1
        # 2毫秒
        pathDownloadData.pathData.moveTime = 200

        pathDownloadData.pathPara.index = 1
        pathDownloadData.pathPara.moveType = 0

        result = cgxiapi.cr_path_download(self.robot_handle, pathDownloadData)  # 下载轨迹到索引 1
        print("下载轨迹结果：", result.value)
        if result.value != 0:  # 判断下载轨迹是否成功
            return result.value

    def set_cr_path_action(self, index, status):
        result1 = cgxiapi.cr_path_action(self.robot_handle, index, status)
        return result1.value

    def get_actual_pose(self):
        pose = [0] * 6
        result = cgxiapi.cr_get_tcpActualPose(self.robot_handle, pose)
        # print("pose", pose)
        return pose

    def get_actual_joint(self):
        pos = [0, 0, 0, 0, 0, 0]
        result = cgxiapi.cr_get_jointActualPos(self.robot_handle, pos)  # 读实际关节位置print("读实际关节位置结果：",result.value)
        if result.value != 0:  # 判断读实际关节位置是否成功
            print("读取失败")
            exit()
        return tuple(pos)

    def tcp_to_joint(self, refJointPose, srcPose):
        tarJointPose = [0, 0, 0, 0, 0, 0]
        # refJointPose = self.get_actual_joint()
        result = cgxiapi.cr_kineInverse(self.robot_handle, srcPose, refJointPose, tarJointPose)  # 逆解
        if result.value != 0:  # 判断逆解是否成功
            exit()
        return tuple(tarJointPose)

    def move_joint(self, joint_pose, speed, acc):
        pointControlParaSimple = basestruct.PointControlParaSimple()
        pointControlPara = basestruct.PointControlPara()
        pointControlParaSimple.jointpos = joint_pose  # 目标点示例数据
        pointControlParaSimple.pose = (0, 0, 0, 0, 0, 0)  # moveJ 中无影响
        pointControlParaSimple.tcpOffset = (0, 0, 0, 0, 0, 0)
        pointControlParaSimple.tcpID = -1
        pointControlParaSimple.speed = (speed, speed, speed, speed, speed, speed)
        pointControlParaSimple.acc = (acc, acc, acc, acc, acc, acc)
        pointControlParaSimple.coordinatePose = (0, 0, 0, 0, 0, 0)
        pointControlParaSimple.coordinateType = basestruct.CoordinateType.jointCoordinate
        pointControlParaSimple.pointTransType = basestruct.PointTransType.pointTransStop
        pointControlParaSimple.motiontriggerMode = \
            basestruct.MotiontriggerMode.MovetriggerbyOnlyRpc
        result = cgxiapi.cr_move_pointControlPara_transfer(self.robot_handle, pointControlParaSimple,
                                                           pointControlPara)  # PointControlParaSimple 数据转换为 PointControlPara
        if result.value != 0:  # 判断 PointControlParaSimple 数据转换为 PointControlPara 是否成功
            return "PontControlParaSimple 数据转换失败"
        isBlock = 1
        result = cgxiapi.cr_move_joint(self.robot_handle, pointControlPara, isBlock)  # 轴空间运动
        return result.value

    def move_l(self, target_pose, speed, acc):
        # print(target_pose)
        pointControlPara = basestruct.PointControlPara()
        speed = speed
        acc = acc
        # joint_pose = [0, 0, 0, 0, 0, 0]
        joint_pose = self.get_actual_joint()  # 读实际关节位置
        print(joint_pose)
        pointControlPara.jointpos = tuple(joint_pose)
        pointControlPara.tcpID = -1
        pointControlPara.speed = (speed, speed, speed, speed, speed, speed)
        pointControlPara.acc = (acc, acc, acc, acc, acc, acc)
        pointControlPara.coordinatePose = (0, 0, 0, 0, 0, 0)
        pointControlPara.jerk = (0, 0, 0, 0, 0, 0)
        pointControlPara.coordinateType = basestruct.CoordinateType.baseCoordinate
        pointControlPara.pointTransType = basestruct.PointTransType.pointTransStop
        pointControlPara.pointTransRadius = 0
        pointControlPara.poseTranType = 0
        pointControlPara.motiontriggerMode = 1
        pointControlPara.pose = target_pose  # 目标点示例数据
        cgxiapi.cr_move_line(self.robot_handle, pointControlPara, 1)
        return "ok"

    def move_line(self, target_pose, speed, acc):
        print("move_line:pose:{},speed:{},acc:{}".format(target_pose, speed, acc))
        pointControlParaSimple = basestruct.PointControlParaSimple()
        pointControlPara = basestruct.PointControlPara()
        speed = speed
        acc = acc
        joint_pose = tuple(self.get_actual_joint())
        # print(joint_pose)
        pointControlParaSimple.jointpos = joint_pose
        pointControlParaSimple.pose = tuple(target_pose)
        pointControlParaSimple.tcpOffset = (0, 0, 0, 0, 0, 0)
        pointControlParaSimple.tcpID = -1
        pointControlParaSimple.speed = (speed, speed, speed, speed, speed, speed)
        pointControlParaSimple.acc = (acc, acc, acc, acc, acc, acc)
        pointControlParaSimple.coordinatePose = (0, 0, 0, 0, 0, 0)
        pointControlParaSimple.coordinateType = basestruct.CoordinateType.baseCoordinate
        pointControlParaSimple.pointTransType = basestruct.PointTransType.pointTransStop
        pointControlParaSimple.motiontriggerMode = \
            basestruct.MotiontriggerMode.MovetriggerbyOnlyRpc
        result = cgxiapi.cr_move_pointControlPara_transfer(self.robot_handle, pointControlParaSimple,
                                                           pointControlPara)  # PointControlParaSimple数据转换为PointControlPara
        if result.value != 0:  # 判断PointControlParaSimple数据转换为PointControlPara是否成功
            return "move_line error 1"
        is_block = 1
        result = cgxiapi.cr_move_line(self.robot_handle, pointControlPara, is_block)  # 直线运动
        if result.value != 0:  # 判断直线运动是否成功
            return "move_line error 2"

        return "move_line execute success"

    def set_int16(self, index, value):
        start_address = index
        offset_length = 1
        reg_data = [value]
        print("执行写int16 value: {}".format(value))
        result = cgxiapi.cr_set_int16RegValue(self.robot_handle, start_address, offset_length, reg_data)
        # 写地址 1~5 的 int16 寄存器
        print("写int16寄存器结果:{}".format(result.value))
        if result.value != 0:  # 判断写 int16 寄存器是否成功
            return "int16 寄存器写入失败"
        return result.value

    def get_int16(self, index):
        start_addr = index
        offset_len = 1
        result = cgxiapi.cr_get_int16RegValue(self.robot_handle, start_addr, offset_len)
        # 读地址1~2的int16寄存器print("读int16寄存器结果：",result[0].value)
        if result[0].value != 0:  # 判断读int16寄存器是否成功
            return "int16 寄存器读取失败"
        return result[1][0]

    def get_tcp(self, index):
        tcp_msg = basestruct.TCPMsg()
        result = cgxiapi.cr_cfg_tcp_get(self.robot_handle, index, tcp_msg)  # 读取索引号为1的TCP数据print("返回结果：",result.value)
        if result.value != 0:  # 判断读取TCP数据是否成功
            return "get_tcp_error"
        # print("tcp信息:", tcp_msg.tcpName, tcp_msg.tcpOffset[0:6])
        return {"tcp_name": tcp_msg.tcpName.decode("utf-8"), "tcp_offset": tcp_msg.tcpOffset[0:6]}

    def get_tcp_count(self):
        result = cgxiapi.cr_cfg_tcp_count(self.robot_handle)  # 读取索引号为1的TCP数据print("返回结果：",result.value)
        if result[0].value != 0:  # 判断读取TCP数据是否成功
            return "get_tcp_count error"
        # print("tcp个数为：", result[1].value)
        return result[1].value

    def get_activated_tcp(self):
        result = cgxiapi.cr_cfg_tcp_active_get(
            self.robot_handle)  # 读取当前激活的TCP索引print("返回结果：",result[0].value,"激活的TCP索引：",result[1].value)
        if result[0].value != 0:  # 判断读取当前激活的TCP索引是否成功
            return "get_activated_tcp error"
        return result[1].value

    def set_tcp(self, index):
        result = cgxiapi.cr_cfg_tcp_active_set(self.robot_handle, index)  # 激活索引号为1的TCPprint("返回结果：",result.value)
        if result.value != 0:  # 判断激活TCP是否成功
            return "set_tcp error"
        return "ok"

    def get_payload_count(self):
        result = cgxiapi.cr_cfg_payload_count(
            self.robot_handle)  # 读取负载个数print("返回结果：",result[0].value,"负载个数为：",result[1].value)
        if result[0].value != 0:  # 判断读取负载个数是否成功
            return "get_payload_count error"
        return result[1].value

    def get_activated_payload(self):
        result = cgxiapi.cr_cfg_payload_active_get(self.robot_handle)
        if result[0].value != 0:  # 判断读取当前激活的负载索引是否成功
            return "get_activated_payload error"
        # print("返回结果：", result[0].value, "激活的负载索引：", result[1].value)
        return result[1].value

    def get_payload(self, index):
        payload = basestruct.PayLoad()
        result = cgxiapi.cr_cfg_payload_get(self.robot_handle, index,
                                            payload)  # 读取索引号为1的负载数据print("返回结果：",result.value)
        if result.value != 0:  # 判断读取负载数据是否成功
            return "get_payload error"

        return {"tool_payload": payload.toolPayload, "center_gravity": payload.centerOfGravity[0:3]}

    def set_payload(self, index):
        result = cgxiapi.cr_cfg_payload_active_set(self.robot_handle, index)  # 激活索引号为3的负载print("返回结果：",result.value)
        if result.value != 0:  # 判断激活负载是否成功
            return "set_payload error"
        return "ok"

    def get_safety_limit(self):
        safety_limit_mode = basestruct.SafetyLimitsValuesType()
        result = cgxiapi.cr_cfg_safety_limit_type_get(self.robot_handle, safety_limit_mode)
        # 读取限制模式print("返回结果：",result.value)
        if result.value != 0:  # 判断读取限制模式是否成功
            return "get_safety_limit error"
        return safety_limit_mode.value

    def set_safety_limit(self, limit_level):
        result = cgxiapi.cr_cfg_safety_limit_type_set(self.robot_handle, limit_level)
        # 设置限制模式为2（限制偏多）print("返回结果：",result.value)
        if result.value != 0:  # 判断设置限制模式是否成功
            return "set_safety_limit error"
        return "ok"

    def cr_moveJog(self, step, direction, angle):
        pointControlPara = basestruct.PointControlPara()
        # print("cr_moveJog ", step)
        step = float(step)
        speed = 10
        acc = 10
        pointControlPara.jointpos = (0, 0, 0, 0, 0, 0)
        if direction == "x-":
            # pointControlPara.jointpos = (150, -30, 40, 40, 90, 10)  # 示例数据
            pointControlPara.pose = (0 - step, 0, 0, 0, 0, 0)
        elif direction == "y-":
            pointControlPara.pose = (0, 0 - step, 0, 0, 0, 0)
        elif direction == "z-":
            pointControlPara.pose = (0, 0, 0 - step, 0, 0, 0)
        elif direction == "x+":
            pointControlPara.pose = (0 + step, 0, 0, 0, 0, 0)
        elif direction == "y+":
            pointControlPara.pose = (0, 0 + step, 0, 0, 0, 0)
        elif direction == "z+":
            pointControlPara.pose = (0, 0, 0 + step, 0, 0, 0)
        elif direction == "rx-":
            pointControlPara.pose = (0, 0, 0, 0 - angle, 0, 0)
        elif direction == "rx+":
            pointControlPara.pose = (0, 0, 0, 0 + angle, 0, 0)  
        elif direction == "ry-":
            pointControlPara.pose = (0, 0, 0, 0, 0 - angle, 0)
        elif direction == "ry+":
            pointControlPara.pose = (0, 0, 0, 0, 0 + angle, 0)
        elif direction == "rz-":
            pointControlPara.pose = (0, 0, 0, 0, 0, 0 - angle)
        elif direction == "rz+":
            pointControlPara.pose = (0, 0, 0, 0, 0, 0 + angle)

        print("pointControlPara.pose = ", pointControlPara.pose[0:6])
        pointControlPara.tcpOffset = (0, 0, 0, 0, 0, 0)
        pointControlPara.tcpID = -1
        pointControlPara.speed = (speed, speed, speed, speed, speed, speed)
        pointControlPara.acc = (acc, acc, acc, acc, acc, acc)
        pointControlPara.coordinatePose = (0, 0, 0, 0, 0, 0)
        pointControlPara.jerk = (0, 0, 0, 0, 0, 0)
        if self.current_cs == 0:
            pointControlPara.coordinateType = basestruct.CoordinateType.baseCoordinate
        elif self.current_cs == 5:
            pointControlPara.coordinateType = basestruct.CoordinateType.ToolBaseCoordinate
        pointControlPara.pointTransType = basestruct.PointTransType.pointTransSmooth
        pointControlPara.pointTransRadius = 0
        pointControlPara.poseTranType = basestruct.PoseTranType.poseTranMoveToTargetPose
        pointControlPara.motiontriggerMode = basestruct.MotiontriggerMode.MovetriggerbyOnlyRpc
        result = cgxiapi.cr_moveJog(self.robot_handle, pointControlPara)  # 点动运动
        if result.value != 0:  # 判断点动运动是否成功
            return "cr_moveJog error"
        return "ok"

    def get_plane_cs(self):
        result = cgxiapi.cr_cfg_cs_plane_count(self.robot_handle)  # 读取面坐标系个数print("返回结果：",result[0].value)
        if result[0].value != 0:  # 判断读取面坐标系个数是否成功
            return "get_plane_cs error"
        # print("读取结果:", result[1].value)
        return result[1].value

    def get_current_status(self):
        result = cgxiapi.cr_get_robotMode(self.robot_handle)  # 读机械臂当前状态print("读当前机械臂状态结果：",result[0].value)
        if result[0].value != 0:  # 判断读机械臂当前状态是否成功
            return "get_current_status error"
        print("当前状态为：", result[1].value)
        # if result[1].value == 103 or result[1].value == 104 or (result[1].value == 105) or (result[1].value == 106) \
        #         or (result[1].value == 107) or result[1].value == 108 or (result[1].value == 109) \
        #         or (result[1].value == 112):
        #     return True
        # else:
        #     return False
        return True


if __name__ == '__main__':
    a = CGXArm("127.0.0.1", 2325)
    b = CGXArm("127.0.0.1", 2325)
    c = CGXArm("127.0.0.1", 2325)
    a.connect()
    b.connect()
    c.connect()

    # a.cr_moveJog(20, "z-", 2)
    status = a.get_actual_pose()
    status2 = b.get_current_status()
    status3 = c.get_current_status()
    print(status)
    print(status2)
    print(status3)

    # print(a.get_tcp(0))
