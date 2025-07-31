import sys
import ast
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout,
    QHBoxLayout, QTabWidget, QLabel, QComboBox,
    QPushButton, QGroupBox
)
from src.app.ui.ui_waypoint_component import UIWaypointComponent
from src.app.bean.waypoint_bean import WayPointManager
from functools import partial
from src.device.arm.cgx_arm import CGXArm



class WayPointManagementUI(QMainWindow):
    def __init__(self):
        super().__init__()
        self.tab_widget = None
        self.left_waypoints: list[UIWaypointComponent] = []
        self.right_waypoints: list[UIWaypointComponent] = []
        self.waypoint_manager = WayPointManager()
        self.waypoint_manager.load_from_dict()
        self.left_arm = CGXArm("127.0.0.1", 2325)
        self.right_arm = CGXArm("127.0.0.1", 2325)
        self.left_arm.connect()
        self.right_arm.connect()




        # 初始化ui
        self.init_ui()
        self.setup_connections()


    def init_ui(self):
        """初始化UI界面"""
        self.setWindowTitle("江苏信息_长广溪机械臂路点配置")
        self.resize(760, 580)

        # 主布局
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)

        # 创建选项卡
        self.tab_widget = self.create_tab_widget()
        main_layout.addWidget(self.tab_widget)

        # 底部按钮
        main_layout.addLayout(self.create_bottom_buttons())

    def create_tab_widget(self):
        """创建选项卡组件"""
        tab_widget = QTabWidget()
        tab_widget.addTab(self.create_right_arm_content(), "右臂路点设置")
        tab_widget.addTab(self.create_left_arm_content(), "左臂路点设置")

        return tab_widget

    def create_left_arm_content(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)

        # I/O设置组
        group = QGroupBox()
        group_layout = QVBoxLayout(group)

        self.left_waypoints.append(UIWaypointComponent("左臂起始点", "left_home"))
        self.left_waypoints.append(UIWaypointComponent("取瓶盖点", "get_bottle_cap"))
        self.left_waypoints.append(UIWaypointComponent("放瓶子点", "put_bottle"))
        self.left_waypoints.append(UIWaypointComponent("取标签点", "get_tag"))
        self.left_waypoints.append(UIWaypointComponent("放标签点", "put_tag"))

        for waypoint in self.left_waypoints:
            group_layout.addWidget(waypoint)
            waypoint.flush_data(getattr(self.waypoint_manager.left_arm_waypoint, waypoint.waypoint_id))

            waypoint.confirm_clicked.connect(self.handle_confirm)

            waypoint.read_clicked.connect(
                lambda
                    wid=waypoint.waypoint_id, wp=waypoint:  # 因为lambda表达式默认只会捕获最后一个变量 所以需要通过这种方式来显示捕获每一个参数， 避免闭包陷阱
                wp.set_waypoint_info(self.handle_read(wid))
            )


        layout.addWidget(group)
        return widget

    def create_right_arm_content(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)

        # I/O设置组
        group = QGroupBox()
        group_layout = QVBoxLayout(group)

        self.right_waypoints.append(UIWaypointComponent("右臂起始点", "right_home"))
        self.right_waypoints.append(UIWaypointComponent("取物料点", "get_bottle"))
        self.right_waypoints.append(UIWaypointComponent("抓瓶子点", "get_item"))
        self.right_waypoints.append(UIWaypointComponent("放物料点", "put_item"))

        for waypoint in self.right_waypoints:
            group_layout.addWidget(waypoint)
            waypoint.flush_data(getattr(self.waypoint_manager.right_arm_waypoint, waypoint.waypoint_id))
            waypoint.confirm_clicked.connect(self.handle_confirm)

            waypoint.read_clicked.connect(
                lambda
                    wid=waypoint.waypoint_id, wp=waypoint: # 因为lambda表达式默认只会捕获最后一个变量 所以需要通过这种方式来显示捕获每一个参数， 避免闭包陷阱
                wp.set_waypoint_info(self.handle_read(wid))
            )

        layout.addWidget(group)
        return widget


    def create_bottom_buttons(self):
        """创建底部按钮布局"""
        button_layout = QHBoxLayout()
        self.btn_exit = QPushButton("退出")
        self.btn_next = QPushButton("保存")
        button_layout.addWidget(self.btn_exit)
        button_layout.addStretch(1)  # 添加伸缩空间
        button_layout.addWidget(self.btn_next)
        return button_layout

    def setup_connections(self):
        """设置信号连接"""
        self.btn_exit.clicked.connect(self.close)
        self.btn_next.clicked.connect(self.save_config)

    def save_config(self):
        # 保存操作， 点击保存按钮后触发
        print("保存路点信息")
        self.waypoint_manager.save_to_json()

    # 连接信号和槽函数
    def handle_confirm(self, waypoint_id, info):
        # 确认路点
        print(f"确认路点: {waypoint_id}, 信息: {info}")
        for waypoint in self.left_waypoints:
            if waypoint.waypoint_id == waypoint_id:
                # waypoint.set_waypoint_info(f"waypoint_id 123")
                setattr(self.waypoint_manager.left_arm_waypoint, waypoint_id, ast.literal_eval(info))
                break

        for waypoint in self.right_waypoints:
            if waypoint.waypoint_id == waypoint_id:
                setattr(self.waypoint_manager.right_arm_waypoint, waypoint_id, ast.literal_eval(info))
                break

    def handle_read(self, waypoint_id):
        data = None
        for waypoint in self.left_waypoints:
            if waypoint.waypoint_id == waypoint_id:
                # waypoint.set_waypoint_info(f"waypoint_id 123")
                data =  self.left_arm.get_actual_pose()
                break

        for waypoint in self.right_waypoints:
            if waypoint.waypoint_id == waypoint_id:
                data =  self.left_arm.get_actual_pose()
                break

        if data and isinstance(data, (list, tuple)):
            # 遍历数组元素，逐个保留两位小数
            data = [round(num, 2) for num in data]

        print(data)

        return f"{data}"



if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = WayPointManagementUI()
    window.show()
    sys.exit(app.exec_())