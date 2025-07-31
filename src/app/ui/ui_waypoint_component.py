import sys
from PyQt5.QtWidgets import (QApplication, QWidget, QVBoxLayout,
                             QHBoxLayout, QLabel, QTextEdit,
                             QPushButton, QGroupBox)
from PyQt5.QtCore import Qt, pyqtSignal


class UIWaypointComponent(QWidget):
    """路点信息组件，包含路点名称、路点信息和操作按钮"""
    confirm_clicked = pyqtSignal(str, str)  # 路点名称和路点信息
    # 当读取按钮被点击时发射
    read_clicked = pyqtSignal(str)  # 路点名称


    def __init__(self, waypoint_name, waypoint_id,  parent=None):
        super().__init__(parent)
        self.waypoint_name = waypoint_name
        self.waypoint_id = waypoint_id
        self.setFixedHeight(60)
        self.name_label = None
        self.info_label = None
        self.read_button = None
        self.confirm_button = None
        # 定义信号，当确认按钮被点击时发射
        # 初始化UI
        self.init_ui()

    def init_ui(self):
        """初始化界面组件"""
        # 创建主布局
        main_layout = QHBoxLayout(self)

        # 创建分组框，使组件看起来更整洁
        group_box = QGroupBox()
        group_layout = QHBoxLayout()

        # 路点名称显示
        self.name_label = QLabel(f"{self.waypoint_name}:")
        self.name_label.setMinimumWidth(80)
        # self.name_label.setMinimumHeight(30)

        self.name_label.setAlignment(Qt.AlignHCenter | Qt.AlignRight)
        group_layout.addWidget(self.name_label, alignment=Qt.AlignLeft | Qt.AlignVCenter)

        # 路点信息输入区域
        self.info_label = QLabel()
        # self.info_label.setWordWrap(True)  # 自动换行
        self.info_label.setFixedHeight(25)  # 设置最小高度，避免内容过少时太矮
        self.info_label.setMaximumWidth(350)
        self.info_label.setMinimumWidth(350)

        self.info_label.setStyleSheet("""
                    background-color: #f0f0f0;
                    border: 1px solid #ccc;
                    padding: 3px;
                """)  # 添加样式使其类似输入框外观
        self.info_label.setAlignment(Qt.AlignCenter)  # 文本顶部左对齐
        group_layout.addWidget(self.info_label, alignment=Qt.AlignLeft | Qt.AlignVCenter)

        # 按钮区域
        button_layout = QHBoxLayout()

        # 读取按钮
        self.read_button = QPushButton("读取")
        self.read_button.clicked.connect(self.on_read_clicked) # 通过按钮点击信号，执行槽函数， 并通过槽函数触发自定义的信号
        button_layout.addWidget(self.read_button, alignment=Qt.AlignLeft | Qt.AlignVCenter)

        # 确认按钮
        self.confirm_button = QPushButton("确认")
        self.confirm_button.clicked.connect(self.on_confirm_clicked)
        button_layout.addWidget(self.confirm_button, alignment=Qt.AlignLeft | Qt.AlignVCenter)

        group_layout.insertStretch(-1, 1)

        group_layout.addLayout(button_layout)
        group_box.setLayout(group_layout)
        main_layout.addWidget(group_box)

        self.setLayout(main_layout)
        self.setMinimumWidth(300)

    def flush_data(self, data):
        self.info_label.setText(f"{data}")

    def set_waypoint_name(self, name):
        """设置路点名称"""
        self.waypoint_name = name
        # self.name_label.setText(f"路点名称: {self.waypoint_name}")
        # 更新分组框标题
        # self.parent().setTitle(f"路点信息: {self.waypoint_name}")

    def get_waypoint_info(self):
        return self.info_label.text()  # QLabel 用 text() 获取内容

    def set_waypoint_info(self, info):
        self.info_label.setText(info)  # QLabel 用 setText() 设置内容

    def on_read_clicked(self):
        """读取按钮点击事件处理"""
        self.read_clicked.emit(self.waypoint_id)

    def on_confirm_clicked(self):
        """确认按钮点击事件处理"""
        self.confirm_clicked.emit(self.waypoint_id, self.get_waypoint_info()) # 触发自定义信号， 并且传入参数
